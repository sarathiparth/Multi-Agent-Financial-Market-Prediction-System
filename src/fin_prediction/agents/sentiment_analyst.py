"""Sentiment Analysis Agent — financial news sentiment signal generator.

Fetches recent financial news articles for a ticker via NewsAPI, classifies
each article locally with the HuggingFace ProsusAI/finbert model, aggregates
directional votes and average confidence, and returns a structured AgentReport.

The agent is registered at import time so the orchestration fan-out node can
discover it without graph modifications.
"""

import asyncio
import os
import re
from collections import Counter
from collections import namedtuple
from typing import Any, Literal

import structlog
from transformers import pipeline

from fin_prediction.config.settings import ModelRoutingSettings
from fin_prediction.data.news.client import FinnhubClient
from fin_prediction.data.news.models import Article
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import register_agent
from fin_prediction.orchestration.router import ModelConfig, ModelRouter

logger = structlog.get_logger("fin_prediction")

Signal = Literal["bullish", "bearish", "neutral"]

LLM_FALLBACK_THRESHOLD: float = 0.4

ScoredArticle = namedtuple("ScoredArticle", ["article", "direction", "confidence"])


# ---------------------------------------------------------------------------
# Safe fallback report
# ---------------------------------------------------------------------------


def _safe_report(ticker: str, reason: str, disabled: bool = False) -> AgentReport:
    """Return a safe neutral report with the given reasoning text."""
    return AgentReport(
        agent_id="sentiment_analyst",
        direction="neutral",
        confidence=0.0,
        reasoning=reason,
        disabled=disabled,
    )


# ---------------------------------------------------------------------------
# FinBERT pipeline singleton
# ---------------------------------------------------------------------------

_finbert: Any | None = None
_router: ModelRouter | None = None

LABEL_TO_DIRECTION = {
    "positive": "bullish",
    "negative": "bearish",
    "neutral": "neutral",
}


def _get_finbert() -> Any:
    """Lazily initialize and cache the FinBERT text-classification pipeline.

    Uses the HuggingFace `ProsusAI/finbert` model on CPU with input truncation
    enabled. The pipeline is downloaded on first use and reused thereafter.
    """
    global _finbert
    if _finbert is None:
        _finbert = pipeline(
            "text-classification",
            model="ProsusAI/finbert",
            tokenizer="ProsusAI/finbert",
            device=-1,
            truncation=True,
        )
    return _finbert


def _get_router() -> ModelRouter | None:
    """Lazily initialize and cache a ModelRouter when model routing is enabled.

    Construction is guarded so the agent keeps working even if no LLM is
    configured or the router fails to initialize.
    """
    global _router
    if _router is not None:
        return _router
    try:
        from fin_prediction.config.settings import Settings

        settings = Settings.load().model_routing
        if not settings.enabled:
            return None
        _router = ModelRouter(
            ModelConfig(
                fast_model=settings.fast_model,
                reasoning_model=settings.reasoning_model,
            )
        )
        return _router
    except Exception:
        logger.exception("get_router_failed")
        return None


# ---------------------------------------------------------------------------
# Article classification
# ---------------------------------------------------------------------------


def _parse_llm_sentiment(content: str) -> tuple[str, float] | None:
    """Parse an LLM response into a (label, confidence) tuple.

    Looks for one of positive/negative/neutral (case-insensitive) and the
    first decimal number in the response. Returns None if parsing fails.
    Finds the earliest occurring label in the text so negated phrasing
    like "not positive, actually negative" correctly resolves to "negative".
    """
    text = content.strip().lower()
    # Find the first occurrence of any valid label
    matches = [
        (candidate, m.start())
        for candidate in LABEL_TO_DIRECTION
        if (m := re.search(rf"\b{re.escape(candidate)}\b", text))
    ]
    if not matches:
        return None
    label = min(matches, key=lambda x: x[1])[0]
    match = re.search(r"\b(\d+\.\d+|\.\d+|\d+)\b", text)
    if not match:
        return None
    try:
        score = float(match.group())
    except ValueError:
        return None
    return label, max(0.0, min(1.0, score))


def _llm_fallback(text: str, router: ModelRouter) -> tuple[str, float] | None:
    """Re-evaluate low-confidence article text with the configured fast LLM.

    Returns a (label, confidence) tuple on success, or None on any failure
    so the caller can keep the original FinBERT result.
    """
    if router is None:
        return None
    llm = router.get_fast_model()
    prompt = (
        "Classify the sentiment of the financial news text below as exactly one of: "
        "positive, negative, or neutral. Respond with only the label and a confidence score "
        "between 0.0 and 1.0, for example: 'positive (0.85)'.\n\n"
        "---BEGIN TEXT---\n"
        f"{text[:512]}\n"
        "---END TEXT---"
    )
    try:
        response = llm.invoke(prompt)
        content = getattr(response, "content", str(response))
        return _parse_llm_sentiment(content)
    except Exception:
        logger.exception("llm_fallback_failed")
        return None


def _classify_article(
    article: Article, router: ModelRouter | None = None
) -> tuple[str, float]:
    """Classify a single article using FinBERT, with optional LLM fallback.

    Maps FinBERT labels to directional signals:
      positive -> bullish
      negative -> bearish
      neutral  -> neutral

    If FinBERT confidence is below LLM_FALLBACK_THRESHOLD and a ModelRouter
    is available, the article is re-evaluated by the configured fast_model.
    Any LLM failure preserves the original FinBERT result.
    """
    result = _get_finbert()(article.classification_text)[0]
    direction = LABEL_TO_DIRECTION[result["label"].lower()]
    confidence = result["score"]

    if confidence < LLM_FALLBACK_THRESHOLD:
        if router is None:
            router = _get_router()
        if router is not None:
            fallback = _llm_fallback(article.classification_text, router)
            if fallback is not None:
                label, score = fallback
                direction = LABEL_TO_DIRECTION[label]
                confidence = score

    return direction, confidence


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def _build_reasoning(
    ticker: str,
    scored_articles: list[ScoredArticle],
    direction: str,
    confidence: float,
) -> str:
    """Build source-attributed reasoning text for the sentiment report.

    Includes the article count, aggregate direction, average confidence, and
    up to the top 5 headlines sorted by confidence descending. Every headline
    is paired with its retrievable NewsAPI source URL.
    """
    lines = [
        f"Sentiment analysis for {ticker}: {len(scored_articles)} articles, "
        f"aggregate direction {direction} (confidence {confidence:.2f})."
    ]
    top_articles = sorted(
        scored_articles, key=lambda scored: scored.confidence, reverse=True
    )[:5]
    for scored in top_articles:
        article = scored.article
        lines.append(
            f"- [{scored.direction}] {article.title} "
            f"(score {scored.confidence:.2f}) [Source: {article.url}]"
        )
    return "\n".join(lines)[:10000]


def _aggregate(
    ticker: str, scored_articles: list[ScoredArticle]
) -> tuple[str, float, str]:
    """Aggregate per-article direction/confidence into a single signal.

    Direction is chosen by confidence-weighted vote; ties resolve to "neutral".
    Confidence is the simple average of per-article confidence scores.
    """
    if not scored_articles:
        return "neutral", 0.0, "No articles available for sentiment aggregation."

    direction_weights = {"bullish": 0.0, "bearish": 0.0, "neutral": 0.0}
    for scored in scored_articles:
        direction_weights[scored.direction] = direction_weights.get(scored.direction, 0.0) + scored.confidence

    bullish = direction_weights.get("bullish", 0.0)
    bearish = direction_weights.get("bearish", 0.0)
    neutral = direction_weights.get("neutral", 0.0)

    if bullish > bearish and bullish > neutral:
        direction = "bullish"
    elif bearish > bullish and bearish > neutral:
        direction = "bearish"
    else:
        direction = "neutral"

    avg_confidence = sum(scored.confidence for scored in scored_articles) / len(
        scored_articles
    )
    reasoning = _build_reasoning(
        ticker=ticker,
        scored_articles=scored_articles,
        direction=direction,
        confidence=avg_confidence,
    )
    return direction, avg_confidence, reasoning


# ---------------------------------------------------------------------------
# Core analysis
# ---------------------------------------------------------------------------


async def _analyze(ticker: str, as_of_date=None) -> AgentReport:
    """Async core: fetch news, classify articles, aggregate, return report."""
    log = logger.bind(agent_id="sentiment_analyst", ticker=ticker)
    log.info("sentiment_analysis_start")

    try:
        api_key = os.environ.get("FINNHUB_API_KEY")
        if not api_key:
            return _safe_report(
                ticker,
                "FINNHUB_API_KEY not set; skipping sentiment analysis.",
                disabled=True,
            )

        client = FinnhubClient(api_key=api_key)

        try:
            articles = await client.fetch_articles(ticker, as_of_date=as_of_date)
        finally:
            await client.close()

        scored: list[ScoredArticle] = []
        for article in articles:
            direction, confidence = _classify_article(article)
            scored.append(ScoredArticle(article, direction, confidence))

        direction, confidence, reasoning = _aggregate(ticker, scored)

        report = AgentReport(
            agent_id="sentiment_analyst",
            direction=direction,  # type: ignore[arg-type]
            confidence=confidence,
            reasoning=reasoning,
        )
        log.info("sentiment_analysis_complete", direction=direction, confidence=confidence)
        return report

    except Exception:
        log.exception("sentiment_analysis_failed", ticker=ticker)
        return _safe_report(
            ticker,
            f"Sentiment analysis failed for {ticker}; returning neutral.",
            disabled=True,
        )


# ---------------------------------------------------------------------------
# Synchronous entry point
# ---------------------------------------------------------------------------


def sentiment_analyst(ticker: str, as_of_date=None) -> AgentReport:
    """Synchronous entry point used by the orchestration graph.

    Bridges the sync LangGraph node execution to the async analysis core.
    A dedicated thread is used when a loop is already running so we never
    schedule a coroutine on the same loop we are blocking (which would
    deadlock and emit "never awaited" RuntimeWarnings).
    """
    coro = _analyze(ticker, as_of_date=as_of_date)
    try:
        return asyncio.run(coro)
    except RuntimeError:
        # Already inside a running event loop; execute the coroutine in a
        # fresh thread with its own event loop to keep this call synchronous.
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()


# ---------------------------------------------------------------------------
# Auto-register at import time
# ---------------------------------------------------------------------------

register_agent("sentiment_analyst", sentiment_analyst)
