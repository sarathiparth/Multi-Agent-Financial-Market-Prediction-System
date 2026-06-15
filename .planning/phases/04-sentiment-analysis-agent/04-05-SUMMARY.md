---
phase: 04-sentiment-analysis-agent
plan: 05
subsystem: agent
tags: [sentiment, finbert, llm, fallback, model-router]

# Dependency graph
requires:
  - phase: 04-04
    provides: lazy FinBERT classifier and per-article direction/confidence scoring
provides:
  - LLM fallback for FinBERT classifications when per-article confidence < 0.4
  - `_llm_fallback()` helper using `ModelRouter.get_fast_model()`
  - `_get_router()` lazy initializer that respects `model_routing.enabled`
  - Updated `_classify_article()` with threshold-gated fallback logic
  - `TestFallback` unit tests covering trigger, skip, failure, and missing-router cases
affects:
  - 04-06-PLAN.md

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Optional LLM fallback gated by a confidence threshold
    - Lazy ModelRouter singleton with defensive construction
    - Robust LLM response parsing with case-insensitive label matching and score clamping

key-files:
  created: []
  modified:
    - src/fin_prediction/agents/sentiment_analyst.py
    - tests/test_sentiment_analyst.py

key-decisions:
  - "Keep FinBERT as the primary classifier; LLM is only a fallback for low-confidence articles"
  - "Trigger LLM fallback only when FinBERT confidence is strictly below 0.4"
  - "Preserve the original FinBERT result whenever the LLM fallback fails or returns unparseable output"
  - "Reuse the existing ModelRouter and ModelRoutingSettings instead of ad-hoc provider clients"

patterns-established:
  - "Confidence-threshold fallback: avoid LLM calls unless the primary model is uncertain"
  - "Defensive optional dependency: catch all router/LLM failures and degrade gracefully"

requirements-completed:
  - SENT-02
  - SENT-03

# Metrics
duration: 30min
completed: 2026-06-15
---

# Phase 04 Plan 05: LLM Fallback for Low-Confidence Articles Summary

**Optional LLM fallback via `ModelRouter.get_fast_model()` that re-evaluates FinBERT classifications only when per-article confidence is below 0.4, preserving the FinBERT result on any failure.**

## Performance

- **Duration:** 30 min
- **Started:** 2026-06-15T08:00:00Z
- **Completed:** 2026-06-15T08:29:00Z
- **Tasks:** 2 (04-05-01, 04-05-02)
- **Files modified:** 2

## Accomplishments

- Added `LLM_FALLBACK_THRESHOLD = 0.4` per D-13.
- Implemented lazy `_get_router()` that constructs a `ModelRouter` only when `model_routing.enabled` is `True`, catching all exceptions per D-15.
- Implemented `_llm_fallback()` using the configured `fast_model` with a constrained classification prompt and robust response parsing.
- Updated `_classify_article()` to invoke the fallback only when FinBERT confidence is below the threshold and a router is available.
- Added `TestFallback` with four tests covering trigger-below-threshold, skip-above-threshold, failure-keeps-FinBERT, and missing-router behavior.

## Task Commits

Each task was committed atomically:

1. **Task 04-05-01: Add LLM fallback logic to sentiment analyst** - `74dac83` (feat)
2. **Task 04-05-02: Add TestFallback unit tests** - `2fb5689` (test)

**Plan metadata:** `TBD` (docs: complete plan)

## Files Created/Modified

- `src/fin_prediction/agents/sentiment_analyst.py` — added `LLM_FALLBACK_THRESHOLD`, `_router`, `_get_router()`, `_parse_llm_sentiment()`, `_llm_fallback()`, and threshold logic in `_classify_article()`.
- `tests/test_sentiment_analyst.py` — added `FakeRouter` helper and `TestFallback` class.

## Decisions Made

- Followed the plan exactly: FinBERT remains the primary classifier and the LLM is only a fallback.
- Added an optional `router` parameter to `_classify_article()` for testability; production callers continue to use the lazy `_get_router()` path.
- Kept the response parser simple and tolerant so minor formatting differences do not crash the agent.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- `pytest-timeout` is not installed in this environment, so the planned `--timeout=120` flag is rejected; tests were run without it and complete quickly because FinBERT and the LLM are stubbed.

## User Setup Required

None beyond the `NEWSAPI_KEY` setup already documented in 04-01-SUMMARY.md.

## Next Phase Readiness

- LLM fallback is wired and tested.
- Ready for **04-06: Sentiment Analysis Verification/Integration**, or phase wrap-up.

## Self-Check: PASSED

- [x] `src/fin_prediction/agents/sentiment_analyst.py` contains `LLM_FALLBACK_THRESHOLD = 0.4`.
- [x] `_llm_fallback()` returns `None` when `router` is `None`.
- [x] `_llm_fallback()` invokes `router.get_fast_model().invoke(...)` when a router is provided.
- [x] `_classify_article()` returns `("bullish", 0.85)` when FinBERT confidence is `0.3` and the fake router returns `"positive (0.85)"`.
- [x] `_classify_article()` does not call `invoke` when FinBERT confidence is `0.6`.
- [x] `_classify_article()` keeps the original FinBERT result when `invoke` raises.
- [x] `python -m pytest tests/test_sentiment_analyst.py::TestFallback -x` passes (4/4).
- [x] `python -m pytest tests/test_sentiment_analyst.py -x` passes (16/16).
- [x] All task commits present in git log (`74dac83`, `2fb5689`).

---
*Phase: 04-sentiment-analysis-agent*
*Completed: 2026-06-15*
