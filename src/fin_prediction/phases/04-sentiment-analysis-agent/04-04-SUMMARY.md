---
phase: 04-sentiment-analysis-agent
plan: 04
subsystem: agent
tags: [sentiment, finbert, source-attribution, reasoning, newsapi]

# Dependency graph
requires:
  - phase: 04-03
    provides: lazy FinBERT classifier and per-article direction/confidence scoring
provides:
  - ScoredArticle namedtuple linking Article, direction, and confidence
  - _build_reasoning() that pairs every headline/score with [Source: <url>]
  - 10,000-character reasoning truncation and top-5 headline cap
  - Unit test verifying source attribution for every headline
affects:
  - 04-05-PLAN.md

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Namedtuple data carrier for scored articles through aggregation
    - Single _build_reasoning() formatter for AgentReport reasoning text
    - Source URL attribution via Article.url (Pydantic HttpUrl)

key-files:
  created: []
  modified:
    - src/fin_prediction/agents/sentiment_analyst.py
    - tests/test_sentiment_analyst.py

key-decisions:
  - "Use ScoredArticle namedtuple to carry Article, direction, and confidence through aggregation"
  - "Delegate reasoning construction to _build_reasoning for testability and clear source attribution"
  - "Sort top headlines by confidence descending and cap at 5 with 10,000-character truncation"

patterns-established:
  - "ScoredArticle carrier: keep article metadata attached to its score for retrievable source URLs"
  - "Reasoning formatter function: isolate report text generation from aggregation logic"

requirements-completed:
  - SENT-04

# Metrics
duration: 15min
completed: 2026-06-15
---

# Phase 04 Plan 04: Source Attribution and Reasoning Format Summary

**Replaced inline reasoning construction with a `_build_reasoning()` formatter that pairs every top headline and score with its retrievable NewsAPI source URL, and added a unit test verifying full source attribution.**

## Performance

- **Duration:** 15 min
- **Started:** 2026-06-15T06:52:16Z
- **Completed:** 2026-06-15T07:07:16Z
- **Tasks:** 2 (04-04-01, 04-04-02)
- **Files modified:** 2

## Accomplishments

- Introduced `ScoredArticle` namedtuple holding `article`, `direction`, and `confidence`.
- Added `_build_reasoning(ticker, scored_articles, direction, confidence)` that emits a summary line plus up to 5 source-attributed headline lines.
- Every headline line now includes `[Source: <url>]` from the validated Pydantic `Article.url` field.
- Enforced 10,000-character reasoning truncation at the formatter boundary.
- Added `test_reasoning_includes_sources` asserting URL set equality and headline presence with fully stubbed FinBERT and NewsAPI.

## Task Commits

Each task was committed atomically:

1. **Task 04-04-01: Add ScoredArticle and source-attributed _build_reasoning** - `9d0795a` (feat)
2. **Task 04-04-02: Add source attribution verification test** - `38572d2` (test)

**Plan metadata:** `TBD` (docs: complete plan)

## Files Created/Modified

- `src/fin_prediction/agents/sentiment_analyst.py` — added `ScoredArticle`, `_build_reasoning()`, and refactored `_aggregate()` to accept scored articles and the ticker.
- `tests/test_sentiment_analyst.py` — added `test_reasoning_includes_sources` verifying source URLs and headline presence.

## Decisions Made

- Followed the plan exactly: used a namedtuple carrier, separated reasoning formatting, and kept articles in-memory only per D-16/D-17.
- Chose to sort top headlines by confidence descending so the most influential articles appear first.
- Continued using `sys.modules` access for monkeypatching due to the existing submodule name shadowing documented in 04-03-SUMMARY.md.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- The system `pytest` command resolved to an Anaconda installation without `pytest-asyncio`, so tests were run with `python -m pytest` instead. All targeted tests pass.
- `pytest-timeout` is not installed, so the planned `--timeout=120` flag is rejected; tests were run without it and complete quickly because FinBERT/NewsAPI are stubbed.

## User Setup Required

None beyond the `NEWSAPI_KEY` setup already documented in 04-01-SUMMARY.md.

## Next Phase Readiness

- Source attribution is wired and tested.
- Ready for **04-05: LLM Fallback for Low-Confidence Articles**, which will re-evaluate articles when FinBERT confidence is below 0.4.

## Self-Check: PASSED

- [x] `src/fin_prediction/agents/sentiment_analyst.py` contains `_build_reasoning()`.
- [x] Reasoning from mocked articles contains both source URLs in `[Source: ...]` form.
- [x] Summary line contains article count, direction, and confidence.
- [x] Reasoning is truncated to 10,000 characters.
- [x] `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst::test_reasoning_includes_sources -x` passes.
- [x] `python -m pytest tests/test_sentiment_analyst.py::TestSentimentAnalyst -x` passes (3/3).
- [x] All task commits present in git log (`9d0795a`, `38572d2`).

---
*Phase: 04-sentiment-analysis-agent*
*Completed: 2026-06-15*
