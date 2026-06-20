---
phase: 03-technical-analysis-agent
plan: 03
subsystem: ai-agents
tags: [tie-resolution, caching, edge-cases, e2e-testing, prediction-cycle]

requires:
  - phase: 03-02-technical-analysis-agent
    provides: 25-indicator voting logic, confidence scoring, happy-path tests

provides:
  - Tie resolution via last-known bias from prediction_cycles
  - In-memory bias cache with DB fallback
  - Safe neutral fallback for missing data and unexpected errors
  - End-to-end prediction cycle test with the technical analyst registered

affects:
  - 05-ensemble-engine
  - 06-backtesting-framework

tech-stack:
  added: []
  patterns:
    - Module-level cache for last-known signal per ticker
    - Async tie resolution inside the async analysis core
    - Defensive try/except around agent core returning safe neutral report

key-files:
  created: []
  modified:
    - src/fin_prediction/agents/technical_analyst.py
    - tests/test_technical_analyst.py

key-decisions:
  - Tie resolution queries prediction_cycles.blackboard_snapshot for the most recent technical_analyst report
  - In-memory cache avoids repeated DB queries for the same ticker
  - Any exception during analysis returns a safe neutral report
  - _analyze returns None from _evaluate on tie so the async session can be used for bias lookup

patterns-established:
  - "Async core resolves ties with await _fetch_last_known_bias(session, ticker)"
  - "Sync wrapper technical_analyst(ticker) bridges to async core without nested event loops"

requirements-completed:
  - TECH-01
  - TECH-02
  - TECH-03

duration: 40min
completed: 2026-06-13
---

# Phase 03 Plan 03: Edge Cases & End-to-End Integration Summary

**Hardened the technical analyst with tie resolution from persisted cycles, missing-data fallbacks, and a full prediction-cycle integration test.**

## Performance

- **Duration:** 40 min
- **Started:** 2026-06-13T23:50:00Z
- **Completed:** 2026-06-14T00:30:00Z
- **Tasks:** 3
- **Files modified:** 2

## Accomplishments

- Added `_fetch_last_known_bias()` to query `prediction_cycles` for the prior technical analyst direction.
- Added `_LAST_BIAS_CACHE` module-level cache and updated `_analyze()` to resolve ties asynchronously within the existing session.
- Hardened `_analyze()` with safe neutral fallbacks for missing indicator/price data and unexpected exceptions.
- Added edge-case tests (tie with prior bias, tie without prior bias, cache behavior, DB failure fallback, missing data, sync/async bridge).
- Added end-to-end tests running `run_prediction_cycle("AAPL", db_path=":memory:")` with the technical analyst registered.

## Files Created/Modified

- `src/fin_prediction/agents/technical_analyst.py` — tie resolution, bias cache, missing-data handling.
- `tests/test_technical_analyst.py` — edge-case and E2E tests.

## Decisions Made

- Refactored `_evaluate()` to return `direction=None` on tie so `_analyze()` can use its async session to look up the last-known bias, avoiding nested `asyncio.run()` calls inside an event loop.
- Cached the final direction after every analysis (not just ties) so the next tie can reuse the most recent actual signal.
- Imported `PredictionCycleRow` at module level in the test file so `Base.metadata.create_all` includes the `prediction_cycles` table.

## Deviations from Plan

### Auto-fixed Issues

**1. [Nested event loop] Tie resolution originally used asyncio.run() inside async tests**
- **Found during:** Task 1 (tie resolution test)
- **Issue:** `_last_known_bias()` called `asyncio.run()` to fetch bias, which fails when `_analyze()` is already running in an event loop (e.g. pytest-asyncio tests or any async caller).
- **Fix:** Moved bias lookup into `_analyze()` and made `_fetch_last_known_bias(session, ticker)` async; `_evaluate()` now signals a tie by returning `direction=None`.
- **Files modified:** `src/fin_prediction/agents/technical_analyst.py`, `tests/test_technical_analyst.py`
- **Verification:** `test_tie_uses_last_known_bias` passes; sync wrapper `technical_analyst()` also passes.

**2. [Test isolation] Module-level bias cache leaked between tests**
- **Found during:** Task 1 (tie resolution test)
- **Issue:** `_LAST_BIAS_CACHE["AAPL"]` was populated by earlier neutral-plurality tests, causing the tie test to use stale cached "neutral" instead of querying the seeded prior cycle.
- **Fix:** Added `_clear_bias_cache()` helper and called it in every test class `setup_method`.
- **Files modified:** `tests/test_technical_analyst.py`
- **Verification:** Tie tests pass in sequence with the full suite.

**3. [Missing table] prediction_cycles table was not created in test database**
- **Found during:** Task 1 (tie resolution test)
- **Issue:** `Base.metadata.create_all()` in `conftest.py` ran before `PredictionCycleRow` was imported in the test module, so the `prediction_cycles` table did not exist.
- **Fix:** Imported `PredictionCycleRow` at module level in `tests/test_technical_analyst.py` so it is registered before `db_session` creates tables.
- **Files modified:** `tests/test_technical_analyst.py`
- **Verification:** Tie tests insert and query `PredictionCycleRow` successfully.

---

**Total deviations:** 3 auto-fixed (1 async bridge, 1 test isolation, 1 test schema)
**Impact on plan:** All fixes necessary for correctness and reliable tests. No scope creep.

## Issues Encountered

- Constructing a true tied row (10 bullish / 10 bearish / 5 neutral) required careful value assignment because several indicators are always neutral or can only be bearish/neutral.
- End-to-end cycle tests needed module reload to re-trigger agent registration after `clear_agents()`.
- Local Postgres was available but used a different password than the project config; created `finpred` user/database with the expected credentials for test runs.

## Next Phase Readiness

- Technical analyst phase is complete and verified.
- Ready for Phase 04 (sentiment analysis agent) and Phase 05 (ensemble engine).
- No blockers.

---
*Phase: 03-technical-analysis-agent*
*Completed: 2026-06-13*
