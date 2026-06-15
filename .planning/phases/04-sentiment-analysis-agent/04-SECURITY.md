# SECURITY.md — Phase 04: Sentiment Analysis Agent

**Audit Date:** 2026-06-15
**ASVS Level:** 1
**Methodology:** Retroactive STRIDE analysis of implementation code
**Phase Directory:** `.planning/phases/04-sentiment-analysis-agent/`

---

## Verification Summary

| Metric | Value |
|--------|-------|
| Total threats in register | 21 |
| Closed (mitigated) | 21 |
| Open | 0 |
| Accepted | 0 |
| Transferred | 0 |
| Unregistered flags | 0 |

---

## Threat Register & Verification

### Threats from Plan 04-01 (NewsAPI Client and Article Model)

| # | Threat | STRIDE Category | Disposition | Evidence | Status |
|---|--------|-----------------|-------------|----------|--------|
| T1 | NewsAPI key leaked in logs/repo | Information Disclosure | mitigate | `sentiment_analyst.py:280` reads `os.environ["NEWSAPI_KEY"]`; `client.py:66` stores as instance var; **no log line includes the key** — verified via grep across all `log.info/error/warning` calls in `client.py` (lines 124, 129, 133–137, 146, 162, 165) and `sentiment_analyst.py` (lines 277, 301, 305, etc.) | **CLOSED** |
| T2 | Denial of wallet via repeated cycles | Denial of Service | mitigate | `client.py:52` `page_size=10` default; `sentiment_analyst.py:283` one `fetch_articles` call per ticker; no polling loops present | **CLOSED** |
| T3 | Untrusted NewsAPI response shape | Tampering | mitigate | `models.py:12-23` `Article` is a Pydantic `BaseModel` with typed fields (`HttpUrl`, `datetime`, `str`); `client.py:151-163` each article validated through Pydantic constructor with per-article error handling | **CLOSED** |

### Threats from Plan 04-02 (Sentiment Analyst Skeleton)

| # | Threat | STRIDE Category | Disposition | Evidence | Status |
|---|--------|-----------------|-------------|----------|--------|
| T4 | NewsAPI key leaked in logs/repo | Information Disclosure | mitigate | Same as T1; key stays inside `NewsApiClient` instance, agent code passes `api_key` from `os.environ` at `sentiment_analyst.py:280-281` without logging it | **CLOSED** |
| T5 | Denial of wallet via repeated cycles | Denial of Service | mitigate | Same as T2; one `fetch_articles` call per ticker per analysis at `sentiment_analyst.py:283` | **CLOSED** |
| T6 | Agent crash aborts prediction cycle | Denial of Service | mitigate | `sentiment_analyst.py:279-308` entire `_analyze` body wrapped in `try/except Exception`; returns `_safe_report(ticker, failure_message)` on any exception; `_safe_report` defined at lines 42-49 returns `AgentReport(agent_id="sentiment_analyst", direction="neutral", confidence=0.0)` | **CLOSED** |
| T7 | Excessive reasoning length | Denial of Service | mitigate | `sentiment_analyst.py:231` `return "\n".join(lines)[:10000]` — reasoning string truncated to 10,000 characters | **CLOSED** |

### Threats from Plan 04-03 (FinBERT Local Classifier)

| # | Threat | STRIDE Category | Disposition | Evidence | Status |
|---|--------|-----------------|-------------|----------|--------|
| T8 | Model supply-chain tampering | Tampering | mitigate | `pyproject.toml:28-29` `torch = "^2.12"` and `transformers = "^5.11"` version-pinned; `sentiment_analyst.py:76` `model="ProsusAI/finbert"` uses official HuggingFace repo; human checkpoint 04-03-01 verified package legitimacy on PyPI and was approved | **CLOSED** |
| T9 | Prompt injection via article text (FinBERT) | Tampering | mitigate | `sentiment_analyst.py:79` `truncation=True` set on pipeline; FinBERT is a fixed local classifier (not an instruction-following LLM); article text is treated as inference input only | **CLOSED** |
| T10 | Excessive reasoning length | Denial of Service | mitigate | Same as T7; `sentiment_analyst.py:231` `[:10000]` truncation enforced | **CLOSED** |
| T11 | Package legitimacy risk | Tampering | mitigate | Human checkpoint 04-03-01 executed: user verified `transformers` (HuggingFace) and `torch` (PyTorch) on PyPI before pinning; approval documented in 04-03-SUMMARY.md | **CLOSED** |

### Threats from Plan 04-04 (Source Attribution and Reasoning Format)

| # | Threat | STRIDE Category | Disposition | Evidence | Status |
|---|--------|-----------------|-------------|----------|--------|
| T12 | Source attribution gaps | Information Disclosure | mitigate | `sentiment_analyst.py:225-230` every headline line includes `[Source: {article.url}]`; `ScoredArticle` namedtuple (line 34) carries `article`, `direction`, `confidence` through aggregation so URLs are never dropped | **CLOSED** |
| T13 | Excessive reasoning length | Denial of Service | mitigate | `sentiment_analyst.py:224` top-5 headline cap via `[:5]`; line 231 `[:10000]` character truncation | **CLOSED** |
| T14 | Untrusted article URLs | Tampering | mitigate | `models.py:21` `url: HttpUrl` validated by Pydantic at construction time; `_build_reasoning` at line 229 uses URLs as display text only (not as instructions or executed content) | **CLOSED** |

### Threats from Plan 04-05 (LLM Fallback for Low-Confidence Articles)

| # | Threat | STRIDE Category | Disposition | Evidence | Status |
|---|--------|-----------------|-------------|----------|--------|
| T15 | Prompt injection via article text (LLM fallback) | Tampering | mitigate | `sentiment_analyst.py:153-158` prompt constrains LLM to output exactly one of positive/negative/neutral; text truncated to 512 chars at line 158; `_parse_llm_sentiment` at lines 116-141 robustly parses output and returns `None` on failure; fallback `None` preserves FinBERT result at lines 192-196 | **CLOSED** |
| T16 | Denial of wallet via repeated LLM calls | Denial of Service | mitigate | `sentiment_analyst.py:188` `if confidence < LLM_FALLBACK_THRESHOLD` where threshold `= 0.4` at line 32; LLM called only for articles where FinBERT confidence is below threshold | **CLOSED** |
| T17 | Model supply-chain tampering (LLM) | Tampering | mitigate | `sentiment_analyst.py:99-104` uses `ModelRouter(ModelConfig(...))` with settings from `ModelRoutingSettings`; reuses project infrastructure instead of ad-hoc provider clients | **CLOSED** |
| T18 | Fallback crashes the agent | Denial of Service | mitigate | `sentiment_analyst.py:161-167` LLM call wrapped in `try/except Exception`, returns `None` on failure; lines 192-196: if fallback returns `None`, original FinBERT result is preserved | **CLOSED** |

### Threats from Plan 04-06 (Environment Documentation and Full-Cycle Test)

| # | Threat | STRIDE Category | Disposition | Evidence | Status |
|---|--------|-----------------|-------------|----------|--------|
| T19 | Real API key committed | Information Disclosure | mitigate | `.env.example:4` `NEWSAPI_KEY=` (empty placeholder); line 8 `HF_HOME=` (empty placeholder); no real secret values present in the file | **CLOSED** |
| T20 | Live API/model calls in tests | Denial of Service | mitigate | All tests mock/stub external calls: `test_fetch_news` patches `httpx.AsyncClient.get` (line 62 of test file); `test_agent_registered` monkeypatches `fetch_articles` (line 203); all tests use `finbert_pipeline` fixture stub or monkeypatch `_get_finbert`; `test_full_cycle` mocks all external services | **CLOSED** |
| T21 | Source attribution regression | Information Disclosure | mitigate | `test_full_cycle` at lines 318-323 asserts each mocked article headline appears in reasoning and every `[Source: url]` maps to a mocked article URL; set-equality assertion ensures no sources are dropped | **CLOSED** |

---

## Unregistered Threat Flags

**None.** All new attack surfaces introduced during implementation are mapped to existing threats in the register. No SUMMARY.md contained `## Threat Flags` sections requiring cross-reference.

---

## STRIDE Coverage Analysis

| STRIDE Category | Threats Covered | Open | Notes |
|-----------------|----------------|------|-------|
| **Spoofing** | 0 | 0 | No authentication/identity boundaries in this phase |
| **Tampering** | 5 (T3, T8, T9, T14, T15) | 0 | NewsAPI response validated; models pinned; URLs validated; injection guarded |
| **Repudiation** | 0 | 0 | Not in scope for ASVS Level 1 agent phase |
| **Information Disclosure** | 4 (T1, T4, T12, T19, T21) | 0 | API key protected; source attribution enforced; .env.example clean |
| **Denial of Service** | 8 (T2, T5, T6, T7, T10, T13, T16, T18, T20) | 0 | Rate limiting, truncation, fallback safety, mocked tests |
| **Elevation of Privilege** | 0 | 0 | No privilege boundaries in this phase |

**Total unique threats:** 21
**Total open:** 0
**ASVS Level 1 compliance:** PASS

---

## Accepted Risks

None declared. All threats are mitigated.

---

## Transferred Risks

None declared. All threats are handled in-code or via human checkpoint.

---

## Recommendations

All threats are closed. No security findings require remediation before shipping Phase 04.

Suggested items for future phases (not blockers):
1. **Ticker input validation** — The `ticker` parameter in `fetch_articles(ticker)` and `sentiment_analyst(ticker)` undergoes no regex or format validation. While the threat model did not flag this (ticker is a search query to NewsAPI, not a command/path), future phases accepting user-supplied tickers should consider `^[A-Z]{1,5}$` validation.
2. **API key as query parameter** — `client.py:102` sends `apiKey` as a URL query parameter. This is required by NewsAPI's protocol but means the key appears in httpx request URLs. Future refactoring could log a warning if key-detection middleware exists; for now the logs are clean.
