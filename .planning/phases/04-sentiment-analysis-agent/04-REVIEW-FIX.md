---
phase: 04-sentiment-analysis-agent
fixed_at: 2026-06-15T20:45:00Z
review_path: .planning/phases/04-sentiment-analysis-agent/04-REVIEW.md
iteration: 1
findings_in_scope: 8
fixed: 8
skipped: 0
status: all_fixed
---

# Phase 04: Sentiment Analysis Agent — Code Review Fix Report

**Fixed at:** 2026-06-15T20:45:00Z
**Source review:** .planning/phases/04-sentiment-analysis-agent/04-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 8 (WR-01 through WR-08)
- Fixed: 8
- Skipped: 0

## Fixed Issues

### WR-01: LLM fallback parser matches negated labels

**Files modified:** `src/fin_prediction/agents/sentiment_analyst.py`
**Commit:** d4381d4
**Applied fix:** Replaced sequential-first-match logic in `_parse_llm_sentiment()` with a position-aware scan that collects all matching labels and picks the earliest-occurring one. This prevents negated phrasing like "not positive, actually negative (0.85)" from incorrectly resolving to "positive".

### WR-02: `sentiment_analyst()` cannot be called from an async context

**Files modified:** `src/fin_prediction/agents/sentiment_analyst.py`
**Commit:** 90535b6
**Applied fix:** Wrapped `asyncio.run()` with a try/except for `RuntimeError` from `asyncio.get_running_loop()`. If no loop is running, falls back to `asyncio.run()`. If a loop is already running, schedules the coroutine via `asyncio.run_coroutine_threadsafe()`.

### WR-03: `_get_router()` does not load project configuration

**Files modified:** `src/fin_prediction/agents/sentiment_analyst.py`
**Commit:** ee11c4d
**Applied fix:** Changed `_get_router()` to load settings through `Settings.load().model_routing` instead of constructing `ModelRoutingSettings()` directly with hardcoded defaults. This ensures changes to `config/default.yaml` under the `model_routing` key are respected.

### WR-04: `ModelRouter` constructed with the wrong settings type

**Files modified:** `src/fin_prediction/agents/sentiment_analyst.py`
**Commit:** c6da868
**Applied fix:** Added `ModelConfig` import and explicitly constructs `ModelConfig(fast_model=..., reasoning_model=...)` before passing it to `ModelRouter`, instead of passing a `ModelRoutingSettings` instance. Prevents silent breakage if `ModelConfig` is changed to `extra="forbid"`.

### WR-05: NewsAPI timestamps lack explicit timezone designator

**Files modified:** `src/fin_prediction/data/news/client.py`
**Commit:** 5d63d4c
**Applied fix:** Appended `Z` to both `strftime` format strings in `_iso_window()`, changing `"%Y-%m-%dT%H:%M:%S"` → `"%Y-%m-%dT%H:%M:%SZ"` so NewsAPI unambiguously receives UTC timestamps.

### WR-06: Untrusted article text interpolated directly into LLM prompt

**Files modified:** `src/fin_prediction/agents/sentiment_analyst.py`
**Commit:** 76668d2
**Applied fix:** Wrapped the article text in `---BEGIN TEXT---` / `---END TEXT---` delimiters and updated the instruction to say "the financial news text below" to clarify the text is data, not instructions. This mitigates prompt-injection attacks from malicious article content.

### WR-07: `ModelRouter` initializes unused reasoning model

**Files modified:** `src/fin_prediction/orchestration/router.py`
**Commit:** d5b8bb6
**Applied fix:** Changed `ModelRouter` to initialize `_fast_model` and `_reasoning_model` as `None` at construction time. `get_fast_model()` and `get_reasoning_model()` now lazily call `init_chat_model()` on first access, so a misconfigured reasoning model does not prevent fast-model-only callers (e.g., the sentiment agent) from working.

### WR-08: Broad exception handlers suppress diagnostic information

**Files modified:** `src/fin_prediction/agents/sentiment_analyst.py`
**Commit:** cf61ca6
**Applied fix:** Added `logger.exception()` calls in all three broad exception handlers:
- `_get_router()`: logs `"get_router_failed"` with exception traceback
- `_llm_fallback()`: logs `"llm_fallback_failed"` with exception traceback
- `_analyze()`: changed from `log.error("sentiment_analysis_failed")` to `log.exception("sentiment_analysis_failed", ticker=ticker)` with exception traceback

## Skipped Issues

None — all 8 Warning findings were successfully fixed.

---

_Fixed: 2026-06-15T20:45:00Z_
_Fixer: the agent (gsd-code-fixer)_
_Iteration: 1_
