"""Sentiment Analysis Agent — financial news sentiment signal generator.

Fetches recent financial news articles for a ticker via NewsAPI, classifies
each article with a deterministic stub classifier (FinBERT integration is
planned for Plan 04-03), aggregates directional votes and confidence, and
returns a structured AgentReport.

The agent is registered at import time so the orchestration fan-out node can
discover it without graph modifications.
"""

import asyncio
import os
from collections import Counter
from typing import Literal

import structlog

from fin_prediction.data.news.client import NewsApiClient
from fin_prediction.data.news.models import Article
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import register_agent

logger = structlog.get_logger("fin_prediction")

Signal = Literal["bullish", "bearish", "neutral"]


# ---------------------------------------------------------------------------
# Safe fallback report
# ---------------------------------------------------------------------------


def _safe_report(ticker: str, reason: str) -> AgentReport:
    """Return a safe neutral report with the given reasoning text."""
    return AgentReport(
        agent_id="sentiment_analyst",
        direction="neutral",
        confidence=0.0,
        reasoning=reason,
    )


# ---------------------------------------------------------------------------
# Article classification (deterministic stub for Plan 04-02)
# ---------------------------------------------------------------------------


def _classify_article(text: str) -> tuple[str, float]:
    """Deterministic sentiment classification stub.

    Returns a fixed bullish signal so the skeleton agent can be exercised
    end-to-end. Plan 04-03 will replace this with FinBERT inference.
    """
    return "bullish", 0.6


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def _aggregate(articles: list[tuple[Article, str, float]]) -> tuple[str, float, str]:
    """Aggregate per-article direction/confidence into a single signal.

    Direction is chosen by plurality vote; ties resolve to "neutral".
    Confidence is the simple average of per-article confidence scores.
    """
    if not articles:
        return "neutral", 0.0, "No articles available for sentiment aggregation."

    counts = Counter(direction for _, direction, _ in articles)
    bullish = counts.get("bullish", 0)
    bearish = counts.get("bearish", 0)
    neutral = counts.get("neutral", 0)

    if bullish > bearish and bullish > neutral:
        direction = "bullish"
    elif bearish > bullish and bearish > neutral:
        direction = "bearish"
    else:
        direction = "neutral"

    avg_confidence = sum(score for _, _, score in articles) / len(articles)

    lines = [
        f"Sentiment analysis for the queried ticker: {len(articles)} articles, "
        f"aggregate direction {direction} (confidence {avg_confidence:.2f}).",
        "Top headlines:",
    ]
    for article, art_direction, score in articles[:5]:
        lines.append(
            f"- [{art_direction}] {article.title} (score {score:.2f}) "
            f"[Source: {article.url}]"
        )

    reasoning = "\n".join(lines)
    return direction, avg_confidence, reasoning


# ---------------------------------------------------------------------------
# Core analysis
# ---------------------------------------------------------------------------


async def _analyze(ticker: str) -> AgentReport:
    """Async core: fetch news, classify articles, aggregate, return report."""
    log = logger.bind(agent_id="sentiment_analyst", ticker=ticker)
    log.info("sentiment_analysis_start")

    try:
        api_key = os.environ["NEWSAPI_KEY"]
        client = NewsApiClient(api_key=api_key)

        try:
            articles = await client.fetch_articles(ticker)
        finally:
            await client.close()

        scored: list[tuple[Article, str, float]] = []
        for article in articles:
            direction, confidence = _classify_article(article.classification_text)
            scored.append((article, direction, confidence))

        direction, confidence, reasoning = _aggregate(scored)

        report = AgentReport(
            agent_id="sentiment_analyst",
            direction=direction,  # type: ignore[arg-type]
            confidence=confidence,
            reasoning=reasoning[:10000],
        )
        log.info("sentiment_analysis_complete", direction=direction, confidence=confidence)
        return report

    except Exception:
        log.error("sentiment_analysis_failed")
        return _safe_report(
            ticker, f"Sentiment analysis failed for {ticker}; returning neutral."
        )


# ---------------------------------------------------------------------------
# Synchronous entry point
# ---------------------------------------------------------------------------


def sentiment_analyst(ticker: str) -> AgentReport:
    """Synchronous entry point used by the orchestration graph.

    Bridges the sync LangGraph node execution to the async analysis core.
    """
    return asyncio.run(_analyze(ticker))


# ---------------------------------------------------------------------------
# Auto-register at import time
# ---------------------------------------------------------------------------

register_agent("sentiment_analyst", sentiment_analyst)
