---
phase: 04
slug: sentiment-analysis-agent
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-06-14
---

# Phase 04 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x with pytest-asyncio 0.25.x |
| **Config file** | `pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `pytest tests/test_sentiment_analyst.py -x --timeout=120` |
| **Full suite command** | `pytest tests/ -x --timeout=120` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_sentiment_analyst.py -x --timeout=120`
- **After every plan wave:** Run `pytest tests/ -x --timeout=120`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 120 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 04-01-01 | 01 | 1 | SENT-01 | T-04-01 | NewsAPI key read from env only | unit | `pytest tests/test_sentiment_analyst.py::TestNewsClient::test_fetch_news -x` | ❌ W0 | ⬜ pending |
| 04-01-02 | 01 | 1 | SENT-01 | T-04-02 | API errors return safe empty result | unit | `pytest tests/test_sentiment_analyst.py::TestNewsClient::test_api_error_handling -x` | ❌ W0 | ⬜ pending |
| 04-02-01 | 02 | 1 | SENT-02 | T-04-03 | FinBERT pipeline stubbed in tests | unit | `pytest tests/test_sentiment_analyst.py::TestFinBERT::test_classify_article -x` | ❌ W0 | ⬜ pending |
| 04-02-02 | 02 | 1 | SENT-02 | T-04-04 | No LLM imports in primary classifier | structural | `pytest tests/test_sentiment_analyst.py::TestFinBERT::test_primary_classifier_is_finbert -x` | ❌ W0 | ⬜ pending |
| 04-03-01 | 03 | 2 | SENT-03 | — | Aggregate score, headlines, count, confidence | unit | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_aggregate_report -x` | ❌ W0 | ⬜ pending |
| 04-03-02 | 03 | 2 | SENT-03 | — | Agent registers and returns AgentReport | integration | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_agent_registered -x` | ❌ W0 | ⬜ pending |
| 04-04-01 | 04 | 2 | SENT-04 | T-04-05 | Source URLs cited per headline/score | unit | `pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_reasoning_includes_sources -x` | ❌ W0 | ⬜ pending |
| 04-05-01 | 05 | 3 | — | T-04-06 | LLM fallback triggers below threshold | unit | `pytest tests/test_sentiment_analyst.py::TestFallback::test_llm_fallback -x` | ❌ W0 | ⬜ pending |
| 04-06-01 | 06 | 3 | — | — | Full prediction cycle includes sentiment report | integration | `pytest tests/test_sentiment_analyst.py::TestSentimentCycle::test_full_cycle -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_sentiment_analyst.py` — stubs covering SENT-01 through SENT-04
- [ ] `tests/conftest.py` — fixtures for stubbed FinBERT pipeline and mock NewsAPI
- [ ] `pyproject.toml` — add `transformers` and `torch` dependencies
- [ ] Environment documentation — how to set `NEWSAPI_KEY` and pre-download FinBERT

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live NewsAPI call returns real articles | SENT-01 | Requires valid `NEWSAPI_KEY` and consumes rate limit | Export `NEWSAPI_KEY`, run `python -c "from fin_prediction.agents.sentiment_analyst import sentiment_analyst; print(sentiment_analyst('AAPL'))"` |
| FinBERT model downloads and classifies on CPU | SENT-02 | Requires ~1.5 GB model download on first run | Ensure `HF_HOME` is set, run `python -c "from fin_prediction.agents.sentiment_analyst import _get_finbert; print(_get_finbert()('Apple earnings beat'))"` |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 120s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
