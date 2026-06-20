# Phase 4: Sentiment Analysis Agent - Research

**Researched:** 2026-06-14
**Domain:** Financial news sentiment analysis (NewsAPI + FinBERT local inference + LLM fallback)
**Confidence:** HIGH

## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** NewsAPI (newsapi.org) — free tier (100 requests/day, 1 month back history)
- **D-02:** 10 most relevant articles per ticker per prediction cycle
- **D-03:** Search window: last 24 hours only
- **D-04:** Filter to financial news sources (Bloomberg, CNBC, Reuters, Financial Times, etc.)
- **D-05:** API key stored as `NEWSAPI_KEY` environment variable (not in config files)
- **D-06:** 5-10 tickers at ~1-2 calls each stays under 100/day free tier comfortably. Cache/upgrade deferred.
- **D-07:** Local inference via HuggingFace `transformers` pipeline — download once, run offline
- **D-08:** Model: `ProsusAI/finbert` — 3 labels (positive/negative/neutral), well-tested on financial news
- **D-09:** Per-article classification (not batch) — each article scored individually
- **D-10:** Model auto-downloads on first run (HuggingFace cache)
- **D-11:** Aggregate confidence = simple average of all article sentiment scores
- **D-12:** FinBERT is the primary classifier. LLM acts as fallback only.
- **D-13:** LLM fallback triggered when FinBERT confidence < 0.4 (per article)
- **D-14:** Fallback uses the configured `fast_model` from ModelRoutingSettings (currently `ollama:llama3`)
- **D-15:** LLM fallback is optional — disabled if no ModelRouter configured or fast_model unavailable
- **D-16:** In-memory only — articles fetched fresh each cycle, discarded after AgentReport produced
- **D-17:** No TimescaleDB persistence for articles or per-article scores. Audit trail preserved via PredictionBlackboard snapshot (Phase 2 persistence).
- **D-18:** Agent registers via `register_agent("sentiment_analyst", fn)` at import time (Phase 2 D-15)
- **D-19:** Agent entry point: `sentiment_analyst(ticker: str) -> AgentReport` (Phase 2 D-08)
- **D-20:** Async/sync bridge via `asyncio.run()` — same pattern as Phase 3 technical analyst
- **D-21:** HTTP fetching via `httpx` (already in dependencies) — async HTTP client for NewsAPI calls

### the agent's Discretion
- Exact NewsAPI endpoint construction (everything endpoint vs top-headlines with source filter)
- FinBERT inference implementation details (pipeline object lifecycle, model cache location)
- LLM fallback prompt template for sentiment re-evaluation
- AgentReport.reasoning text format (how top headlines, scores, and source URLs are structured)
- Error handling for API failures, missing articles, FinBERT load failures
- NewsAPI source list (which financial sources to include)

### Deferred Ideas (OUT OF SCOPE)
- None — discussion stayed within phase scope.

## Summary

Phase 4 adds a sentiment analyst agent that fetches recent financial news for a ticker, classifies each article with the FinBERT model running locally via HuggingFace `transformers`, and returns a structured `AgentReport` that the ensemble engine will consume in Phase 5. The design is intentionally simple and MVP-aligned: a single external API (NewsAPI free tier), one locally cached classification model (`ProsusAI/finbert`), and an optional LLM fallback that re-evaluates articles only when FinBERT's confidence is low.

The agent follows the same registration and async/sync bridge patterns established by the technical analyst in Phase 3. A module-level FinBERT pipeline singleton is lazily loaded on first use, cached in the HuggingFace default cache directory, and reused across prediction cycles. News articles are fetched with `httpx` against NewsAPI's `/v2/everything` endpoint, filtered to the last 24 hours and a curated list of financial sources, and limited to 10 articles per ticker. The final `AgentReport` maps aggregate sentiment to `bullish`/`bearish`/`neutral`, reports an average confidence, lists top headlines, and embeds source URLs so every numerical claim and quotation is retrievable.

**Primary recommendation:** Implement `src/fin_prediction/agents/sentiment_analyst.py` as a self-registering agent with an async core (`_analyze`) and sync wrapper (`sentiment_analyst`), a lazily-initialized FinBERT pipeline singleton, a small NewsAPI client module, and an optional LLM fallback using the existing `ModelRouter.get_fast_model()`. Add `transformers` and `torch` to `pyproject.toml`, store the NewsAPI key in `NEWSAPI_KEY`, and verify with mocked API responses and a stubbed pipeline.

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| SENT-01 | Sentiment Analysis Agent ingests financial news articles relevant to a given ticker from at least one news API | NewsAPI `/v2/everything` endpoint with ticker query, 24-hour window, and financial source filter [CITED: newsapi.org/docs/endpoints/everything]. |
| SENT-02 | Sentiment Analysis Agent classifies article sentiment using FinBERT as the primary model | Local `transformers.pipeline("text-classification", model="ProsusAI/finbert")` returns `positive`/`negative`/`neutral` labels with softmax scores [CITED: huggingface.co/ProsusAI/finbert]. |
| SENT-03 | Sentiment Analysis Agent outputs a structured report with aggregate sentiment score, top headlines, article count, and confidence level | Map per-article labels to directional votes, average FinBERT confidence as `AgentReport.confidence`, and embed headlines/count in `AgentReport.reasoning` [VERIFIED: codebase inspection of `AgentReport` schema]. |
| SENT-04 | Sentiment Analysis Agent cites a retrievable source for every numerical claim or quotation in its output | Every scored article carries its `url`; reasoning includes source URLs alongside headlines and scores [CITED: newsapi.org/docs/endpoints/everything response object]. |

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| News article fetching | API / Backend | — | NewsAPI is an external HTTP service; the agent backend makes the call. |
| FinBERT local inference | API / Backend | — | Model runs in the Python process on CPU; no external inference service. |
| LLM fallback | API / Backend | — | Reuses existing `ModelRouter` / `get_fast_model()` from Phase 2. |
| Aggregate sentiment scoring | API / Backend | — | Business logic inside the agent; no client-side computation. |
| Source attribution | API / Backend | — | URLs from NewsAPI are carried through the agent into `AgentReport.reasoning`. |
| Agent orchestration | API / Backend | — | `register_agent()` and LangGraph fan-out are already backend concerns. |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `transformers` | 5.11.0+ (latest 5.12.0) [VERIFIED: pip index versions] | HuggingFace model loading and `pipeline` inference for FinBERT | De-facto standard for running pre-trained transformer models locally; `pipeline` abstracts tokenization, model forward pass, and softmax [CITED: huggingface.co/docs/transformers/main_classes/pipelines]. |
| `torch` | 2.12.0 [VERIFIED: pip index versions] | PyTorch backend for FinBERT inference | Required backend for `transformers` PyTorch models. CPU-only is sufficient for MVP. |
| `httpx` | 0.28.1 (already in dev deps) [VERIFIED: codebase inspection] | Async HTTP client for NewsAPI calls | Already used by the project; supports async requests and convenient mocking in tests. |
| `ProsusAI/finbert` | latest `main` | Financial sentiment classification model | 3-class financial sentiment model (positive/negative/neutral) fine-tuned on Financial PhraseBank [CITED: huggingface.co/ProsusAI/finbert]. |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `huggingface_hub` | bundled with `transformers` | Model download and cache management | Used indirectly by `pipeline()`; configurable via `HF_HOME` / `HF_HUB_CACHE` env vars [CITED: huggingface.co/docs/transformers/installation]. |
| `langchain-core` | already in deps | LLM fallback via `ModelRouter` | Only when FinBERT confidence < 0.4 and `ModelRouter` is configured. |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| NewsAPI `/v2/everything` with `sources` filter | NewsAPI `/v2/top-headlines` with `category=business` | Top-headlines restricts to "breaking" news and does not support arbitrary `q` search combined with country/category in the free tier as flexibly as `everything`. `everything` is the right endpoint for article discovery [CITED: newsapi.org/docs/endpoints/everything]. |
| FinBERT (`ProsusAI/finbert`) | `yiyanghkust/finbert-tone` or `ipuneetrathore/bert-base-cased-finetuned-financial-news-sentiment-v2` | `ProsusAI/finbert` is the original, most-cited financial BERT with explicit 3-label softmax; context chose it explicitly (D-08). |
| Local inference | HuggingFace Inference API / AWS SageMaker | Adds latency, cost, and network dependency. Local inference matches D-07 and D-10. |
| Per-article classification (D-09) | Batch classification | Batch can be faster but complicates per-article fallback decisions and source attribution. Per-article is simpler and fits D-09/D-13. |

**Installation:**
```bash
pip install transformers torch
```
Or update `pyproject.toml` under `[tool.poetry.dependencies]`:
```toml
transformers = "^5.11"
torch = "^2.12"
```

**Version verification:**
```bash
pip index versions transformers  # latest 5.12.0, installed 5.11.0
pip index versions torch         # latest 2.12.0, installed 2.12.0
```

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| `transformers` | PyPI | 2026-06-12 (5.11.0) | unknown to seam | github.com/huggingface/transformers | [SUS] | Flagged — official HuggingFace package; already installed. Planner should add `checkpoint:human-verify` before pinning in pyproject.toml. |
| `torch` | PyPI | 2026-05-13 (2.12.0) | unknown to seam | pytorch.org | [SUS] | Flagged — official PyTorch package; already installed. Planner should add `checkpoint:human-verify` before pinning in pyproject.toml. |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** `transformers`, `torch`

*Rationale:* The legitimacy seam flagged both packages because download counts were unavailable and `transformers` 5.11.0 is very recent. Both are canonical, official packages from HuggingFace and PyTorch respectively, and are already installed in the target environment (`transformers` 5.11.0, `torch` 2.12.0). The flags are procedural; a human checkpoint before adding them to `pyproject.toml` is sufficient.

## Architecture Patterns

### System Architecture Diagram

```
PredictionBlackboard (ticker)
        |
        v
[LangGraph fan-out: run_agent node]
        |
        v
+-----------------------------------+
| sentiment_analyst(ticker)         |
|   asyncio.run(_analyze(ticker))   |
+-----------------------------------+
        |
        v
+-----------------------------------+
| _analyze(ticker)                  |
| 1. Validate ticker                |
| 2. Fetch news via httpx/NewsAPI   |
| 3. For each article:              |
|    a. FinBERT classify            |
|    b. If confidence < 0.4:        |
|       LLM fallback (ModelRouter)  |
| 4. Aggregate scores               |
| 5. Build AgentReport              |
+-----------------------------------+
        |
        v
AgentReport(agent_id="sentiment_analyst",
            direction, confidence, reasoning)
        |
        v
PredictionBlackboard.agent_reports (operator.add)
```

### Recommended Project Structure

```
src/fin_prediction/
├── agents/
│   ├── __init__.py                  # add sentiment_analyst import
│   ├── technical_analyst.py         # existing reference
│   └── sentiment_analyst.py         # NEW: agent core + registration
├── data/
│   └── news/
│       ├── __init__.py
│       ├── client.py                # NEW: NewsAPI async client
│       └── models.py                # NEW: Pydantic article model
└── orchestration/
    └── router.py                    # existing ModelRouter
```

### Pattern 1: Lazy FinBERT Pipeline Singleton
**What:** Load the FinBERT `transformers` pipeline once on first classification and reuse it.
**When to use:** Every prediction cycle to avoid repeated model downloads and CPU loading latency.
**Example:**
```python
# Source: huggingface.co/ProsusAI/finbert
from transformers import pipeline

_finbert: Any | None = None

def _get_finbert() -> Any:
    global _finbert
    if _finbert is None:
        _finbert = pipeline(
            "text-classification",
            model="ProsusAI/finbert",
            tokenizer="ProsusAI/finbert",
            device=-1,  # CPU
        )
    return _finbert
```

### Pattern 2: Async NewsAPI Client with httpx
**What:** A small async client that calls NewsAPI `/v2/everything` and returns validated article data.
**When to use:** Inside `_analyze` to fetch the 10 most relevant articles for a ticker.
**Example:**
```python
# Source: newsapi.org/docs/endpoints/everything
import httpx
from datetime import datetime, timedelta, timezone

async def fetch_news(
    api_key: str,
    ticker: str,
    client: httpx.AsyncClient,
    page_size: int = 10,
) -> list[dict]:
    to_date = datetime.now(timezone.utc)
    from_date = to_date - timedelta(hours=24)
    params = {
        "q": f"{ticker} OR {ticker} stock",
        "from": from_date.strftime("%Y-%m-%dT%H:%M:%S"),
        "to": to_date.strftime("%Y-%m-%dT%H:%M:%S"),
        "language": "en",
        "sortBy": "relevancy",
        "pageSize": page_size,
        "apiKey": api_key,
    }
    r = await client.get("https://newsapi.org/v2/everything", params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("status") != "ok":
        raise RuntimeError(data.get("message", "NewsAPI error"))
    return data.get("articles", [])
```

### Pattern 3: Sentiment-to-Direction Mapping
**What:** Map FinBERT labels to `bullish`/`bearish`/`neutral` and treat the softmax score of the predicted label as confidence.
**When to use:** After each per-article classification.
**Example:**
```python
LABEL_TO_DIRECTION = {
    "positive": "bullish",
    "negative": "bearish",
    "neutral": "neutral",
}

def _classify_article(text: str) -> tuple[str, float]:
    result = _get_finbert()(text[:512])[0]  # pipeline returns list of dicts
    direction = LABEL_TO_DIRECTION[result["label"].lower()]
    confidence = result["score"]
    return direction, confidence
```

### Pattern 4: Aggregate Scoring
**What:** Count directional votes and average per-article confidence for the aggregate confidence (D-11).
**When to use:** After all articles are classified.
**Example:**
```python
from collections import Counter

bullish = sum(1 for d in directions if d == "bullish")
bearish = sum(1 for d in directions if d == "bearish")
neutral = sum(1 for d in directions if d == "neutral")

if bullish > bearish and bullish > neutral:
    direction = "bullish"
elif bearish > bullish and bearish > neutral:
    direction = "bearish"
else:
    direction = "neutral"

confidence = sum(scores) / len(scores) if scores else 0.0
```

### Pattern 5: LLM Fallback for Low-Confidence Articles
**What:** If FinBERT confidence < 0.4, ask the configured fast LLM to classify the article.
**When to use:** Only when `ModelRouter` is available and the model call succeeds; otherwise keep FinBERT label.
**Example:**
```python
# Source: existing src/fin_prediction/orchestration/router.py
from fin_prediction.orchestration.router import ModelRouter

LLM_FALLBACK_THRESHOLD = 0.4

def _llm_fallback(text: str, router: ModelRouter | None) -> tuple[str, float] | None:
    if router is None:
        return None
    llm = router.get_fast_model()
    prompt = (
        "Classify the financial sentiment of this news headline/summary as one of: "
        "positive, negative, or neutral. Return only the label and a confidence score 0.0-1.0 "
        "in JSON format.\n\n" + text[:512]
    )
    try:
        response = llm.invoke(prompt)
        # parse label and score from response.content
        return parsed_label, parsed_score
    except Exception:
        return None
```

### Anti-Patterns to Avoid
- **Calling the LLM first:** FinBERT is the primary classifier per D-12; LLM is only a fallback.
- **Storing articles in the database:** D-16/D-17 forbid article persistence; keep articles in memory.
- **Hard-coding the NewsAPI key:** D-05 requires `NEWSAPI_KEY` env var.
- **Synchronous NewsAPI calls inside an async core:** Use `httpx.AsyncClient` and await the response.
- **Loading FinBERT inside `sentiment_analyst()` every call:** Use a module-level lazy singleton to avoid repeated downloads and cold-start latency.
- **Ignoring NewsAPI rate limits:** Free tier is 100 requests/day; one request per ticker per cycle is the budget [CITED: newsapi.org/pricing].

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HTTP client for NewsAPI | `urllib` sync calls | `httpx.AsyncClient` | Already in dev dependencies; async, testable, handles params/timeout/errors. |
| JSON news response parsing | Custom dict parsing | Pydantic model (`Article`) | Validates shape, handles missing fields, surfaces schema errors early. |
| Financial sentiment model | Train a custom BERT | `ProsusAI/finbert` | Domain-adapted and fine-tuned on Financial PhraseBank; reproducing this requires corpus, labels, and GPU time. |
| Model download/cache | Manual `requests` + file management | HuggingFace `transformers` pipeline | Handles caching, revisions, tokenizer pairing, and offline mode automatically [CITED: huggingface.co/docs/transformers/installation]. |
| LLM fallback routing | Direct `ollama` subprocess calls | Existing `ModelRouter.get_fast_model()` | Project already has configurable routing via `ModelRoutingSettings`; keeps fallback consistent with ORCH-05. |
| Aggregate confidence | Complex weighted ensemble | Simple average of per-article FinBERT scores | Explicitly required by D-11; sufficient for MVP and avoids premature optimization. |

**Key insight:** The risk in this phase is not the algorithm but the integration—external API rate limits, model download size, source attribution, and graceful fallback. Use the standard libraries for the hard parts and keep the custom code focused on orchestration and scoring.

## Common Pitfalls

### Pitfall 1: FinBERT First-Run Download Timeout
**What goes wrong:** The initial model download is ~438 MB for `pytorch_model.bin` (repo ~1.31 GB with TF/Flax variants) [CITED: huggingface.co/ProsusAI/finbert/tree/main]. On slow or metered connections the first prediction cycle may timeout or fail.
**Why it happens:** `pipeline(..., model="ProsusAI/finbert")` downloads model weights from HuggingFace on first use unless already cached.
**How to avoid:**
- Set `HF_HUB_CACHE` or `HF_HOME` to a stable location.
- Pre-download the model during environment setup or CI with `huggingface-cli download ProsusAI/finbert`.
- In tests, stub `_get_finbert()` to avoid network/model loading entirely.
**Warning signs:** Tests hang for >2 minutes on first run; log shows repeated `huggingface_hub` download progress.

### Pitfall 2: NewsAPI Free-Tier Exhaustion
**What goes wrong:** Running repeated prediction cycles in development exhausts the 100 requests/day free quota [CITED: newsapi.org/pricing].
**Why it happens:** Each ticker cycle makes one `everything` request. Repeated manual runs or tests with real API calls consume the quota quickly.
**How to avoid:**
- Default `pageSize=10` and one request per ticker.
- Cache/upgrade deferred per D-06; document that users with more tickers need Business/Advanced plan.
- Mock NewsAPI responses in unit/integration tests.
**Warning signs:** HTTP 429 or `rateLimited`/`apiKeyExhausted` error codes [CITED: newsapi.org/docs/errors].

### Pitfall 3: NewsAPI Article Content Truncation
**What goes wrong:** NewsAPI returns only a truncated `content` field (up to ~200 chars) and a `description`; full text is not available [CITED: newsapi.org/docs/endpoints/everything].
**Why it happens:** NewsAPI is an index, not a full-text provider.
**How to avoid:** Classify on `title + " " + description` (typically enough for FinBERT) and use the `url` for source attribution. Do not rely on `content` for classification.
**Warning signs:** Many articles classify as neutral because the truncated content lacks sentiment-bearing words.

### Pitfall 4: Asyncio Nested Event Loop
**What goes wrong:** Calling `sentiment_analyst(ticker)` (which uses `asyncio.run(_analyze)`) from an already-async context (e.g., a test marked `@pytest.mark.asyncio`) raises `RuntimeError: asyncio.run() cannot be called from a running event loop`.
**Why it happens:** Same pattern as technical analyst; LangGraph calls agents synchronously, but tests may call `_analyze` directly.
**How to avoid:**
- Expose `_analyze(ticker)` as the async core for direct async testing.
- Keep `sentiment_analyst(ticker) -> AgentReport` as the sync wrapper that calls `asyncio.run(_analyze(ticker))`.
**Warning signs:** Async tests fail with nested event loop errors.

### Pitfall 5: Source Attribution Gaps
**What goes wrong:** The `AgentReport.reasoning` mentions a headline or score but the user cannot retrieve the source URL.
**Why it happens:** Source URLs are dropped during aggregation or reasoning construction.
**How to avoid:** Pass a structured list of scored articles into `_build_reasoning` and include `[Source: {url}]` next to every headline, score, and quote.
**Warning signs:** UAT cannot map a reported headline back to a real article.

### Pitfall 6: LLM Fallback Without ModelRouter
**What goes wrong:** The agent crashes or hangs trying to use an LLM when `ModelRouter` is not configured.
**Why it happens:** D-15 says fallback is optional; the agent must tolerate missing router/unavailable model.
**How to avoid:** Accept an optional `ModelRouter` argument, default to `None`, and catch all LLM exceptions. If fallback fails, keep the original FinBERT result.
**Warning signs:** `AttributeError: 'NoneType' object has no attribute 'get_fast_model'` or Ollama connection errors.

## Code Examples

### FinBERT Pipeline Instantiation and Inference
```python
# Source: huggingface.co/ProsusAI/finbert
from transformers import pipeline

pipe = pipeline(
    "text-classification",
    model="ProsusAI/finbert",
    tokenizer="ProsusAI/finbert",
    device=-1,  # CPU; use 0 for CUDA
)

# Single article
result = pipe("Apple reports record quarterly revenue")[0]
# result == {'label': 'positive', 'score': 0.99...}
```

### NewsAPI Request with httpx
```python
# Source: newsapi.org/docs/endpoints/everything
import httpx
from datetime import datetime, timedelta, timezone

async def fetch_articles(client: httpx.AsyncClient, api_key: str, ticker: str) -> list[dict]:
    now = datetime.now(timezone.utc)
    params = {
        "q": f'"{ticker}"',
        "from": (now - timedelta(hours=24)).isoformat(),
        "to": now.isoformat(),
        "language": "en",
        "sortBy": "relevancy",
        "pageSize": 10,
        "apiKey": api_key,
    }
    response = await client.get("https://newsapi.org/v2/everything", params=params)
    response.raise_for_status()
    data = response.json()
    if data.get("status") != "ok":
        raise RuntimeError(f"NewsAPI error: {data.get('message')}")
    return data.get("articles", [])
```

### Mapping FinBERT Labels to AgentReport Direction
```python
LABEL_MAP = {"positive": "bullish", "negative": "bearish", "neutral": "neutral"}

def article_sentiment(text: str) -> tuple[str, float]:
    result = _get_finbert()(text[:512])[0]
    return LABEL_MAP[result["label"].lower()], result["score"]
```

### Building Reasoning with Source URLs
```python
def _build_reasoning(
    ticker: str,
    articles: list[ScoredArticle],
    direction: str,
    confidence: float,
) -> str:
    lines = [
        f"Sentiment analysis for {ticker}: {len(articles)} articles, "
        f"aggregate direction {direction} (confidence {confidence:.2f})."
    ]
    for art in sorted(articles, key=lambda a: a.confidence, reverse=True)[:5]:
        lines.append(
            f"- [{art.direction}] {art.headline} (score {art.confidence:.2f}) "
            f"[Source: {art.url}]"
        )
    return "\n".join(lines)[:10000]
```

### Async Core with Safe Report
```python
async def _analyze(ticker: str) -> AgentReport:
    try:
        articles = await _fetch_and_classify(ticker)
        if not articles:
            return _safe_report(ticker, "No relevant news articles found in the last 24 hours.")
        direction, confidence, reasoning = _aggregate(articles)
        return AgentReport(
            agent_id="sentiment_analyst",
            direction=direction,  # type: ignore[arg-type]
            confidence=confidence,
            reasoning=reasoning,
        )
    except Exception:
        logger.error("sentiment_analysis_failed", ticker=ticker)
        return _safe_report(ticker, f"Sentiment analysis failed for {ticker}; returning neutral.")


def sentiment_analyst(ticker: str) -> AgentReport:
    return asyncio.run(_analyze(ticker))
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| VADER / lexicon-based financial sentiment | Domain-adapted BERT (FinBERT) | 2019 (paper arXiv:1908.10063) | Much higher accuracy on financial text; handles context and negation. |
| Remote LLM for every classification | Local transformer model + optional LLM fallback | This phase (D-07/D-12) | Reduces cost/latency and satisfies "FinBERT as primary model" requirement. |
| Article persistence in DB | In-memory only per cycle | This phase (D-16/D-17) | Simplifies storage; audit trail comes from blackboard snapshot. |

**Deprecated/outdated:**
- Training a custom sentiment classifier from scratch for this MVP: unnecessary given availability of `ProsusAI/finbert`.
- Using NewsAPI `/v2/top-headlines` for arbitrary ticker search: less flexible than `/v2/everything` for article discovery.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | NewsAPI free tier permits the planned usage (100 req/day, 1-month history, 24-hour delay) for development/testing. | Standard Stack / Common Pitfalls | If the project is deemed "production" by NewsAPI terms, the free tier is not permitted and a paid plan is required [CITED: newsapi.org/pricing]. |
| A2 | `ProsusAI/finbert` labels are lowercase `positive`, `negative`, `neutral`. | Code Examples | If the pipeline returns different casing, the label mapping will break; casing should be normalized with `.lower()`. |
| A3 | Target machines have enough disk space (~1.5 GB) and memory (~2 GB) for the FinBERT model cache and CPU inference. | Common Pitfalls | On constrained machines, model download or loading may fail; consider pre-downloading or using a smaller model. |
| A4 | `HF_HUB_CACHE` / `HF_HOME` defaults are acceptable, or users can set them externally. | Common Pitfalls | If the cache location must be project-specific, add env-var handling in settings. |
| A5 | The existing `ModelRouter` initialization pattern (fail-fast at construction) is acceptable for optional fallback. | Architecture Patterns | If ModelRouter construction is expensive or fails without Ollama, fallback must be wrapped defensively. |

## Open Questions

1. **NewsAPI source filtering exact list**
   - What we know: D-04 asks to filter to financial sources; `sources` parameter accepts comma-separated source IDs (max 20) [CITED: newsapi.org/docs/endpoints/everything].
   - What's unclear: Which exact source IDs (e.g., `bloomberg`, `reuters`, `cnbc`) are available and reliable on the free tier.
   - Recommendation: Query `/v2/sources?category=business&language=en` with the API key once obtained, then hard-code a curated list. Keep the list short to avoid `sourcesTooMany` errors.

2. **FinBERT label casing and tokenizer truncation**
   - What we know: Pipeline returns `label` string and `score`. The model card implies labels `positive`/`negative`/`neutral` [CITED: huggingface.co/ProsusAI/finbert].
   - What's unclear: Whether `pipeline` automatically truncates inputs > 512 tokens or raises.
   - Recommendation: Pass `truncation=True` explicitly to the pipeline or truncate text to 512 chars before inference.

3. **LLM fallback output parsing**
   - What we know: D-13 triggers fallback when FinBERT confidence < 0.4; D-14 uses `fast_model`.
   - What's unclear: Which output format the configured fast model reliably returns.
   - Recommendation: Start with a simple prompt asking for `"positive|negative|neutral"` on a single line; parse robustly and fall back to FinBERT label on any parsing failure.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python | Runtime | ✓ | 3.14.0 | — |
| `httpx` | NewsAPI client | ✓ | 0.28.1 | — |
| `transformers` | FinBERT pipeline | ✓ | 5.11.0 (latest 5.12.0) | — |
| `torch` | FinBERT backend | ✓ | 2.12.0 | — |
| Ollama | LLM fallback (`ollama:llama3`) | ✓ | 0.30.8 | Disable fallback if model unavailable |
| `NEWSAPI_KEY` env var | NewsAPI authentication | ✗ | — | No fallback — required for live calls |
| TimescaleDB / testcontainers | Existing tests | ✓ (via Docker Compose fallback) | — | — |

**Missing dependencies with no fallback:**
- `NEWSAPI_KEY` environment variable — required for any live NewsAPI call. The planner must add a setup task documenting how to obtain and export the key.

**Missing dependencies with fallback:**
- None.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x with pytest-asyncio 0.25.x (already configured) [VERIFIED: pyproject.toml] |
| Config file | `pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `pytest tests/test_sentiment_analyst.py -x --timeout=120` |
| Full suite command | `pytest tests/ -x --timeout=120` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SENT-01 | Fetch news articles for a ticker from NewsAPI | unit (mocked) | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_fetch_news -x` | ❌ Wave 0 |
| SENT-01 | Handle NewsAPI errors gracefully | unit | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_news_api_error -x` | ❌ Wave 0 |
| SENT-02 | Classify article text with FinBERT labels | unit (stubbed pipeline) | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_finbert_classifies -x` | ❌ Wave 0 |
| SENT-02 | Primary classifier is FinBERT (no LLM imports) | structural | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_no_llm_calls -x` | ❌ Wave 0 |
| SENT-03 | Output aggregate score, headline count, confidence | unit | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_aggregate_report -x` | ❌ Wave 0 |
| SENT-03 | Agent registers as `sentiment_analyst` and returns `AgentReport` | integration | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_agent_registered -x` | ❌ Wave 0 |
| SENT-04 | Reasoning contains source URLs for every headline/score | unit | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_reasoning_includes_sources -x` | ❌ Wave 0 |
| — | LLM fallback triggers when FinBERT confidence < 0.4 | unit | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_llm_fallback -x` | ❌ Wave 0 |
| — | Full prediction cycle includes sentiment analyst report | integration | `pytest tests/test_sentiment_analyst.py::TestSentimentCycle::test_full_cycle -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_sentiment_analyst.py -x --timeout=120`
- **Per wave merge:** `pytest tests/ -x --timeout=120`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_sentiment_analyst.py` — covers SENT-01 through SENT-04
- [ ] `tests/conftest.py` — may need a `monkeypatched_newsapi` fixture or similar; existing DB fixtures are sufficient
- [ ] `pyproject.toml` — add `transformers` and `torch` dependencies
- [ ] Environment documentation — how to set `NEWSAPI_KEY` and pre-download FinBERT

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | NewsAPI key is a shared secret, not user authentication. |
| V3 Session Management | no | No user sessions. |
| V4 Access Control | no | No role-based access within this phase. |
| V5 Input Validation | yes | Validate ticker format; validate NewsAPI response shape via Pydantic; truncate article text before model input; constrain `AgentReport.reasoning` length. |
| V6 Cryptography | no | No custom crypto; NewsAPI key is an opaque bearer token. |
| V7 Error Handling | yes | Do not log `NEWSAPI_KEY`; catch API/model errors and return safe neutral report rather than aborting the cycle. |
| V8 Data Protection | yes | API key stored only in environment variable per D-05; never committed to config files. |

### Known Threat Patterns for This Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| NewsAPI key leaked in logs/repo | Information Disclosure | Read from `NEWSAPI_KEY` env var only; never serialize or log the key. |
| Prompt injection via article text | Tampering | Treat article text as untrusted; use it only as input to the fixed FinBERT classifier or a constrained fallback prompt; do not expose raw model outputs as instructions. |
| Denial of wallet via repeated cycles | Denial of Service | Rate-limit to one NewsAPI call per ticker per cycle; free tier caps at 100/day [CITED: newsapi.org/pricing]. |
| Model supply-chain tampering | Tampering | Pin `transformers` and use HuggingFace cache verification; prefer official `ProsusAI/finbert` repo. |
| Excessive reasoning length | Denial of Service | Enforce `AgentReport.reasoning` `max_length=10000` already in schema. |

## Sources

### Primary (HIGH confidence)
- NewsAPI `/v2/everything` endpoint reference — parameters, response shape, source filtering [CITED: https://newsapi.org/docs/endpoints/everything]
- NewsAPI pricing and rate limits [CITED: https://newsapi.org/pricing]
- NewsAPI error codes [CITED: https://newsapi.org/docs/errors]
- HuggingFace `ProsusAI/finbert` model card — labels, usage, model size [CITED: https://huggingface.co/ProsusAI/finbert]
- HuggingFace Transformers pipeline documentation [CITED: https://huggingface.co/docs/transformers/main_classes/pipelines]
- HuggingFace Transformers installation and cache management [CITED: https://huggingface.co/docs/transformers/installation]
- Codebase inspection of `src/fin_prediction/agents/technical_analyst.py`, `src/fin_prediction/orchestration/blackboard.py`, `src/fin_prediction/orchestration/registry.py`, `src/fin_prediction/orchestration/router.py`, `src/fin_prediction/config/settings.py` [VERIFIED: codebase inspection]
- Environment check: Python 3.14.0, transformers 5.11.0, torch 2.12.0, httpx 0.28.1, Ollama 0.30.8 [VERIFIED: shell checks]

### Secondary (MEDIUM confidence)
- Prosus AI FinBERT blog post — background, failure modes, deployment notes [CITED: https://medium.com/prosus-ai-tech-blog/finbert-financial-sentiment-analysis-with-bert-b277a3607101]

### Tertiary (LOW confidence)
- None.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — verified installed versions, official docs, and model card.
- Architecture: HIGH — directly derived from locked CONTEXT.md decisions and existing Phase 2/3 code patterns.
- Pitfalls: MEDIUM-HIGH — some risk estimates (download size, memory) are based on model-card file sizes and standard FinBERT usage; actual first-run timing depends on network and CPU.

**Research date:** 2026-06-14
**Valid until:** 2026-07-14 (30 days; NewsAPI/FinBERT are stable, but `transformers` 5.x is fast-moving)
