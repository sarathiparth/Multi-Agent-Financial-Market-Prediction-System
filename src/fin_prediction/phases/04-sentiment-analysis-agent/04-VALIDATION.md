---
phase: 04
slug: sentiment-analysis-agent
status: validated
nyquist_compliant: true
wave_0_complete: true
created: 2026-06-14
updated: 2026-06-16
---

# Phase 04 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x with pytest-asyncio 0.25.x |
| **Config file** | `pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `python -m pytest tests/test_sentiment_analyst.py -x -q` |
| **Full suite command** | `python -m pytest tests/ -x -q` |
| **Estimated runtime** | ~30 seconds |

> Note: `--timeout=120` is defined in `pyproject.toml` but `pytest-timeout` is not installed in this environment.
> Use `python -m pytest` (not bare `pytest`) to avoid picking up Anaconda's stale pytest.

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/test_sentiment_analyst.py -x -q`
- **After every plan wave:** Run `python -m pytest tests/ -x -q`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 120 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 04-01-01 | 01 | 1 | SENT-01 | T-04-01 | NewsAPI key read from env only | unit | `python -m pytest tests/test_sentiment_analyst.py::TestNewsClient::test_fetch_news -x` | ✅ | ✅ green |
| 04-01-02 | 01 | 1 | SENT-01 | T-04-02 | API errors return safe empty result | unit | `python -m pytest tests/test_sentiment_analyst.py::TestNewsClient::test_api_error_handling -x` | ✅ | ✅ green |
| 04-02-01 | 02 | 1 | SENT-02 | T-04-03 | FinBERT pipeline stubbed in tests | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFinBERT::test_classify_article_positive -x` | ✅ | ✅ green |
| 04-02-01 | 02 | 1 | SENT-02 | T-04-03 | FinBERT negative label mapping | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFinBERT::test_classify_article_negative -x` | ✅ | ✅ green |
| 04-02-01 | 02 | 1 | SENT-02 | T-04-03 | FinBERT neutral label mapping | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFinBERT::test_classify_article_neutral -x` | ✅ | ✅ green |
| 04-02-01 | 02 | 1 | SENT-02 | T-04-03 | FinBERT pipeline singleton caching | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFinBERT::test_get_finbert_caches_pipeline -x` | ✅ | ✅ green |
| 04-02-02 | 02 | 1 | SENT-02 | T-04-04 | No LLM imports in primary classifier | structural | `python -m pytest tests/test_sentiment_analyst.py::TestFinBERT::test_primary_classifier_is_finbert -x` | ✅ | ✅ green |
| 04-03-01 | 03 | 2 | SENT-03 | — | Aggregate score, headlines, count, confidence (direct _aggregate) | unit | `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_aggregate_report -x` | ✅ | ✅ green |
| 04-03-01 | 03 | 2 | SENT-03 | — | Aggregate ties resolve to neutral | unit | `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_aggregate_report_ties_resolve_neutral -x` | ✅ | ✅ green |
| 04-03-01 | 03 | 2 | SENT-03 | — | Aggregate empty articles returns safe default | unit | `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_aggregate_report_empty_articles -x` | ✅ | ✅ green |
| 04-03-02 | 03 | 2 | SENT-03 | — | Agent registers and returns AgentReport | integration | `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_agent_registered -x` | ✅ | ✅ green |
| 04-03-02 | 03 | 2 | SENT-03 | — | Sync/async bridge works | integration | `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_asyncio_run_bridge -x` | ✅ | ✅ green |
| 04-04-01 | 04 | 2 | SENT-04 | T-04-05 | Source URLs cited per headline/score | unit | `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_reasoning_includes_sources -x` | ✅ | ✅ green |
| 04-05-01 | 05 | 3 | — | T-04-06 | LLM fallback returns None for missing router | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFallback::test_llm_fallback_returns_none_for_missing_router -x` | ✅ | ✅ green |
| 04-05-01 | 05 | 3 | — | T-04-06 | LLM fallback triggers below threshold | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFallback::test_llm_fallback_triggers_below_threshold -x` | ✅ | ✅ green |
| 04-05-01 | 05 | 3 | — | T-04-06 | LLM fallback skipped above threshold | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFallback::test_llm_fallback_skips_above_threshold -x` | ✅ | ✅ green |
| 04-05-01 | 05 | 3 | — | T-04-06 | LLM fallback failure keeps FinBERT result | unit | `python -m pytest tests/test_sentiment_analyst.py::TestFallback::test_llm_fallback_failure_keeps_finbert -x` | ✅ | ✅ green |
| 04-06-01 | 06 | 3 | — | — | Full prediction cycle includes sentiment report | integration | `python -m pytest tests/test_sentiment_analyst.py::TestSentimentCycle::test_full_cycle -x` | ✅ | ✅ green |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [x] `tests/test_sentiment_analyst.py` — stubs covering SENT-01 through SENT-04 (20 tests, all green)
- [x] `tests/conftest.py` — fixtures for stubbed FinBERT pipeline and mock NewsAPI
- [x] `pyproject.toml` — has `transformers` and `torch` dependencies
- [x] Environment documentation — `.env.example` with `NEWSAPI_KEY=` and `HF_HOME=` placeholders

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live NewsAPI call returns real articles | SENT-01 | Requires valid `NEWSAPI_KEY` and consumes rate limit | Export `NEWSAPI_KEY`, run `python -c "from fin_prediction.agents.sentiment_analyst import sentiment_analyst; print(sentiment_analyst('AAPL'))"` |
| FinBERT model downloads and classifies on CPU | SENT-02 | Requires ~1.5 GB model download on first run | Ensure `HF_HOME` is set, run `python -c "from fin_prediction.agents.sentiment_analyst import _get_finbert; print(_get_finbert()('Apple earnings beat'))"` |

---

## Validation Sign-Off

- [x] All tasks have automated verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 120s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** validated 2026-06-16
