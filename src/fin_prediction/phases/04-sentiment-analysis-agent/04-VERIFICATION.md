---
phase: 04-sentiment-analysis-agent
verified: 2026-06-15T12:14:34Z
status: human_needed
score: 18/18 must-haves verified
overrides_applied: 0
human_verification:
  - test: "Live end-to-end sentiment analysis"
    expected: "With NEWSAPI_KEY exported and internet access, calling sentiment_analyst('AAPL') returns a non-empty AgentReport containing article count, aggregate direction, confidence, and a [Source: <url>] attribution for every headline. The first call should trigger/clear the FinBERT model cache and still complete."
    why_human: "Requires a real NewsAPI API key and external network access to NewsAPI and HuggingFace; cannot be exercised automatically without credentials or incurring rate limits."
---

# Phase 4: Sentiment Analysis Agent Verification Report

**Phase Goal:** Users receive structured sentiment signals from financial news with FinBERT classification and retrievable source attribution.
**Verified:** 2026-06-15T12:14:34Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

All code-level must-haves are implemented, wired, and green in both the sentiment-specific test suite and the full project suite. The only unverified surface is the live external integration (NewsAPI + HuggingFace model download), which requires a real API key.

### Observable Truths

| #   | Truth | Status | Evidence |
| --- | ----- | ------ | -------- |
| 1   | A caller can fetch up to 10 relevant financial news articles for a ticker from NewsAPI. | VERIFIED | `NewsApiClient.fetch_articles` uses `pageSize=self.page_size` (default 10), `/v2/everything`, last-24-hour UTC window, `language="en"`, `sortBy="relevancy"`, and curated financial `sources`. `TestNewsClient::test_fetch_news` passes. |
| 2   | Fetched articles are validated into a typed Pydantic model. | VERIFIED | `src/fin_prediction/data/news/models.py` defines `Article(BaseModel)` with `title`, `description`, `url: HttpUrl`, `published_at`, `source`, and `classification_text`. Client validates each raw article into `Article`. |
| 3   | The API key is read only from the `NEWSAPI_KEY` environment variable. | VERIFIED | `_analyze` reads `os.environ["NEWSAPI_KEY"]` and passes it to `NewsApiClient`. The client constructor accepts the key as an argument and never logs it. |
| 4   | A user can call `sentiment_analyst(ticker)` and receive a structured `AgentReport`. | VERIFIED | `sentiment_analyst("AAPL")` returns an `AgentReport` in `test_asyncio_run_bridge` and `test_full_cycle`. Sync wrapper uses `asyncio.run(_analyze(ticker))`. |
| 5   | The agent is auto-discovered by the orchestration registry. | VERIFIED | `register_agent("sentiment_analyst", sentiment_analyst)` is at module bottom; `import fin_prediction.agents` registers `"sentiment_analyst"` in `get_registered_agents()`. |
| 6   | The agent returns a safe neutral report on any failure. | VERIFIED | `_analyze` is wrapped in `try/except`; any exception returns `_safe_report` with `direction="neutral"`, `confidence=0.0`. Spot-check with `NEWSAPI_KEY` unset confirms this. |
| 7   | Sentiment classification uses the local `ProsusAI/finbert` model as the primary classifier. | VERIFIED | `_get_finbert()` builds `pipeline("text-classification", model="ProsusAI/finbert", tokenizer="ProsusAI/finbert", device=-1, truncation=True)`. `pyproject.toml` pins `transformers = "^5.11"` and `torch = "^2.12"`. `test_primary_classifier_is_finbert` confirms no direct commercial LLM imports. |
| 8   | Each article is classified individually and mapped to bullish/bearish/neutral. | VERIFIED | `_classify_article` runs `_get_finbert()(article.classification_text)[0]` and maps labels via `LABEL_TO_DIRECTION`. Tests cover positive/negative/neutral mapping. |
| 9   | The FinBERT pipeline is lazily loaded once and reused. | VERIFIED | `_get_finbert()` caches the pipeline in module-level `_finbert`; `test_get_finbert_caches_pipeline` asserts identity across calls. |
| 10  | Every headline and score in the sentiment report has a retrievable source URL. | VERIFIED | `_build_reasoning` appends `[Source: {article.url}]` to every headline line. `test_reasoning_includes_sources` asserts the extracted URL set equals the mocked article URL set. |
| 11  | The report summary states the article count, aggregate direction, and confidence. | VERIFIED | `_build_reasoning` opens with `Sentiment analysis for {ticker}: {count} articles, aggregate direction {direction} (confidence {confidence:.2f}).` and tests assert the summary line contents. |
| 12  | Reasoning remains within the `AgentReport` 10,000-character limit. | VERIFIED | `_build_reasoning` returns `"\n".join(lines)[:10000]`; `AgentReport` schema also enforces `max_length=10000` on `reasoning`. |
| 13  | When FinBERT confidence is below 0.4 and a `ModelRouter` is available, the agent re-evaluates with the configured `fast_model`. | VERIFIED | `LLM_FALLBACK_THRESHOLD = 0.4`; `_classify_article` calls `_llm_fallback` below threshold; `_llm_fallback` invokes `router.get_fast_model().invoke(...)`. `test_llm_fallback_triggers_below_threshold` passes. |
| 14  | If the LLM fallback fails or is unavailable, the original FinBERT result is kept. | VERIFIED | `_llm_fallback` returns `None` on any exception or missing router; `_classify_article` only replaces the result when a tuple is returned. `test_llm_fallback_failure_keeps_finbert` passes. |
| 15  | The LLM is never called when FinBERT confidence is 0.4 or above. | VERIFIED | `_classify_article` checks `if confidence < LLM_FALLBACK_THRESHOLD` before fallback. `test_llm_fallback_skips_above_threshold` passes. |
| 16  | A user can see the required environment variables in `.env.example`. | VERIFIED | `.env.example` exists with `NEWSAPI_KEY=` and `HF_HOME=` placeholders plus free-tier usage notes. |
| 17  | A full mocked prediction cycle produces a sentiment report satisfying all SENT requirements. | VERIFIED | `TestSentimentCycle::test_full_cycle` calls `sentiment_analyst("AAPL")` with mocked NewsAPI and stubbed FinBERT, asserting `AgentReport` shape, article count, direction, confidence, headline presence, and source attribution. |
| 18  | The complete sentiment test suite passes without live external calls. | VERIFIED | `python -m pytest tests/test_sentiment_analyst.py -x` → 17 passed. No test hits `newsapi.org` or downloads FinBERT weights. |

**Score:** 18/18 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `src/fin_prediction/data/news/__init__.py` | Re-export `Article`, `NewsApiClient`, `NewsApiError` | VERIFIED | Exists, substantive (3 exports), imported by tests and agent. |
| `src/fin_prediction/data/news/models.py` | Pydantic `Article` model | VERIFIED | Exists, substantive, validates fields, provides `classification_text`. |
| `src/fin_prediction/data/news/client.py` | Async `NewsApiClient` | VERIFIED | Exists, substantive, fetches/validates/errors correctly, wired into agent. |
| `src/fin_prediction/agents/sentiment_analyst.py` | Sentiment analyst agent | VERIFIED | Exists, substantive, contains `_analyze`, `_classify_article`, `_get_finbert`, `_build_reasoning`, `_llm_fallback`, `sentiment_analyst`, and `register_agent` side-effect. |
| `src/fin_prediction/agents/__init__.py` | Import side-effect for registration | VERIFIED | Imports `sentiment_analyst`, triggering auto-registration. |
| `pyproject.toml` | Runtime dependencies | VERIFIED | Contains `transformers = "^5.11"`, `torch = "^2.12"`, and `httpx` in `[tool.poetry.dependencies]`. |
| `.env.example` | Environment variable template | VERIFIED | Contains `NEWSAPI_KEY=` and `HF_HOME=` placeholders, no real secrets. |
| `tests/conftest.py` | Reusable fixtures | VERIFIED | Defines `newsapi_client`, `mocked_articles` (3 articles), `finbert_pipeline`, and `mixed_finbert_pipeline`. |
| `tests/test_sentiment_analyst.py` | Full test coverage | VERIFIED | Contains `TestNewsClient`, `TestFinBERT`, `TestSentimentAnalyst`, `TestFallback`, and `TestSentimentCycle`. |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `NewsApiClient.fetch_articles` | `NEWSAPI_KEY` env var | `os.environ` in `_analyze` | WIRED | `_analyze` reads `os.environ["NEWSAPI_KEY"]` and passes it to the client constructor. |
| `NewsApiClient.fetch_articles` | `https://newsapi.org/v2/everything` | `httpx.AsyncClient.get` | WIRED | `_build_params` builds the endpoint/params; `_client.get(url, params=params)` is awaited. |
| `src/fin_prediction/agents/sentiment_analyst.py` | `register_agent("sentiment_analyst", ...)` | module-level call | WIRED | `register_agent("sentiment_analyst", sentiment_analyst)` at module bottom. |
| `sentiment_analyst(ticker)` | `_analyze(ticker)` | `asyncio.run` | WIRED | `sentiment_analyst` returns `asyncio.run(_analyze(ticker))`. |
| `_get_finbert()` | `ProsusAI/finbert` | `transformers.pipeline` | WIRED | Builds `pipeline("text-classification", model="ProsusAI/finbert", ...)`. |
| `_classify_article` | `_get_finbert()` | function call | WIRED | `_classify_article` calls `_get_finbert()(article.classification_text)[0]`. |
| `_build_reasoning` | `Article.url` | `[Source: {url}]` | WIRED | Every top-headline line includes `[Source: {article.url}]`. |
| `_classify_article` | `_llm_fallback` | `confidence < LLM_FALLBACK_THRESHOLD` | WIRED | `_classify_article` calls `_llm_fallback` only when `confidence < 0.4`. |
| `_llm_fallback` | `ModelRouter.get_fast_model` | `router.get_fast_model().invoke(...)` | WIRED | `_llm_fallback` invokes the configured fast model and parses the response. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `client.py` | `articles` | `httpx.AsyncClient.get` + NewsAPI JSON | Yes (live) / Yes (mocked in tests) | FLOWING |
| `sentiment_analyst.py` | `scored` | `_classify_article` over fetched `articles` | Yes (FinBERT labels/scores) | FLOWING |
| `sentiment_analyst.py` | `direction/confidence/reasoning` | `_aggregate` over `scored` | Yes (computed from per-article scores) | FLOWING |
| `sentiment_analyst.py` | `AgentReport` | `_analyze` constructs from aggregate | Yes (carries computed values and source-attributed reasoning) | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Sentiment test suite passes | `python -m pytest tests/test_sentiment_analyst.py -x` | 17 passed in 7.07s | PASS |
| Full project suite passes | `python -m pytest tests/` | 121 passed, 5 skipped in 28.01s | PASS |
| Agent auto-registers on import | `python -c "import fin_prediction.agents; ..."` | `"sentiment_analyst" in get_registered_agents()` → `True` | PASS |
| Safe fallback on missing key | `python -c "sentiment_analyst('AAPL') with NEWSAPI_KEY unset"` | Returns neutral `AgentReport` with failure reasoning | PASS |

### Probe Execution

No probes were declared for this phase; not applicable.

### Requirements Coverage

| Requirement | Source Plan(s) | Description | Status | Evidence |
| ----------- | -------------- | ----------- | ------ | -------- |
| SENT-01 | 04-01, 04-02, 04-06 | Ingest financial news articles relevant to a ticker from at least one news API | SATISFIED | `NewsApiClient.fetch_articles` targets NewsAPI `/v2/everything`; mocked fetch tests and full-cycle integration test exercise the flow. |
| SENT-02 | 04-03, 04-05 | Classify article sentiment using FinBERT as the primary model | SATISFIED | `_get_finbert`/`_classify_article` use `ProsusAI/finbert`; label mapping tests pass; no direct commercial LLM imports in the agent module. |
| SENT-03 | 04-02, 04-04, 04-06 | Output structured report with aggregate sentiment score, top headlines, article count, and confidence level | SATISFIED | `_aggregate`/`_build_reasoning` produce summary line and top headlines; `AgentReport` returned in integration test. |
| SENT-04 | 04-04, 04-06 | Cite a retrievable source for every numerical claim or quotation | SATISFIED | `_build_reasoning` pairs every headline/score with `[Source: <url>]`; `test_reasoning_includes_sources` asserts URL equality. |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| None | — | — | — | No TBD/FIXME/XXX/PLACEHOLDER markers, no empty implementations, no hardcoded empty data flowing to output, no console.log-only handlers. |

Notes:
- `pyproject.toml` declares `pytest-timeout` in dev dependencies, but the installed `pytest` warns that `timeout` is an unknown config option. Tests run and pass without it; this is an environment/installation drift, not a code blocker.
- Empty list literals (e.g., `scored: list[ScoredArticle] = []`) are local accumulators populated by real data flows, not stubs.

### Human Verification Required

1. **Live end-to-end sentiment analysis**
   - **Test:** Export a valid `NEWSAPI_KEY`, ensure internet access, and run `python -c "from fin_prediction.agents.sentiment_analyst import sentiment_analyst; print(sentiment_analyst('AAPL'))"`. If FinBERT is not cached, allow the first run to download the model.
   - **Expected:** A non-empty `AgentReport` is returned with `agent_id="sentiment_analyst"`, a valid `direction`, `0.0 <= confidence <= 1.0`, a summary line containing the article count, and a `[Source: <url>]` attribution for every headline.
   - **Why human:** Requires a real NewsAPI API key and external network access to NewsAPI and HuggingFace; cannot be exercised automatically without credentials or incurring rate limits.

### Gaps Summary

No code gaps found. All 18 code-level must-haves are implemented, wired, and covered by passing tests. The phase is awaiting the human live-integration check above.

---

_Verified: 2026-06-15T12:14:34Z_
_Verifier: the agent (gsd-verifier)_
