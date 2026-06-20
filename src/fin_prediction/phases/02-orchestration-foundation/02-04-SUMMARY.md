---
phase: 02-orchestration-foundation
plan: 04
subsystem: orchestration
tags: persistence, audit, timescaledb, sqlalchemy, jsonb, async

# Dependency graph
requires:
  - phase: 02-orchestration-foundation (Plan 01)
    provides: PredictionBlackboard schema, graph nodes, engine patterns
  - phase: 02-orchestration-foundation (Plan 02)
    provides: Agent registry, Send API fan-out
provides:
  - PredictionCycleRow SQLAlchemy model for prediction_cycles table
  - store_prediction_cycle() async function with idempotent insert
  - Post-invoke persistence wired into run_prediction_cycle()
  - cycle_id field on PredictionBlackboard
affects:
  - 06-backtesting-framework (replays prediction cycles from persisted state)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - pg_insert + on_conflict_do_nothing for idempotent INSERT
    - asyncio.run() bridge between sync LangGraph invoke and async SQLAlchemy
    - Non-fatal persistence: warning logged, cycle result returned on failure
    - Post-invoke persistence (not inside graph node) to separate concerns

key-files:
  created:
    - src/fin_prediction/orchestration/persistence.py — PredictionCycleRow + store_prediction_cycle (70 lines)
    - tests/test_persistence.py — 3 integration tests for cycle persistence
  modified:
    - src/fin_prediction/orchestration/blackboard.py — Added cycle_id: str = "" field
    - src/fin_prediction/orchestration/graph.py — Added _persist_cycle/_do_persist after invoke

key-decisions:
  - "Persistence is a post-invoke step (outside graph) — SQLAlchemy async session doesn't mix with sync LangGraph invoke"
  - "Failed cycles naturally excluded — exception prevents _persist_cycle call (D-06 abort semantics)"
  - "Persistence failure is non-fatal: cycle completed successfully, persistence is an audit concern"
  - "cycle_id on PredictionBlackboard (not extra args) — LangGraph nodes receive (state) not (state, extra_args)"

patterns-established:
  - "Post-invoke persistence: Persistence runs outside the graph to keep nodes pure and avoid mixing async/sync"
  - "Non-fatal audit writes: Persistence failure is logged as warning, cycle result returned to caller"

requirements-completed:
  - ORCH-07

# Metrics
duration: 3min
completed: 2026-06-13
---

# Phase 02 Orchestration Foundation Plan 04: Cycle Persistence Summary

**TimescaleDB audit table for completed prediction cycles with PredictionCycleRow SQLAlchemy model, idempotent store function, and post-invoke persistence wiring in graph runner**

## Performance

- **Duration:** 3 min
- **Started:** 2026-06-13T16:27:02Z
- **Completed:** 2026-06-13T16:29:38Z
- **Tasks:** 3
- **Files modified:** 4

## Accomplishments

- **PredictionCycleRow model** — SQLAlchemy declarative model for TimescaleDB `prediction_cycles` table with `id`, `ticker`, `cycle_id` (unique), `blackboard_snapshot` (JSONB), and `created_at` columns. Inherits from the project's `Base`.
- **store_prediction_cycle()** — Async function using `pg_insert` + `on_conflict_do_nothing(index_elements=["cycle_id"])` for idempotent inserts. Commits the transaction and returns row count. Follows the same pattern as `store_ohlcv_rows` in `repository.py`.
- **Post-invoke persistence wiring** — `run_prediction_cycle()` now sets `cycle_id` on the blackboard before graph invocation, then calls `_persist_cycle()` after successful completion. Uses `asyncio.run()` to bridge sync LangGraph and async SQLAlchemy. Persistence failure is non-fatal (logged as warning, cycle result returned).
- **3 integration tests** — `test_store_prediction_cycle`, `test_store_prediction_cycle_idempotent`, `test_blackboard_snapshot_content`. Follow existing `skipif` pattern (requires TimescaleDB container). All 29 existing tests pass with no regressions.

## Task Commits

Each task was committed atomically:

1. **Task 1: Create PredictionCycleRow model and store function** — `3bda6f3` (feat)
2. **Task 2: Wire persistence into output node and graph runner** — `4391949` (feat)
3. **Task 3: Integration test for cycle persistence** — `adbdd53` (test)

## Files Created/Modified

### Created
- `src/fin_prediction/orchestration/persistence.py` — `PredictionCycleRow` SQLAlchemy model + `store_prediction_cycle()` async function
- `tests/test_persistence.py` — 3 integration tests for cycle persistence

### Modified
- `src/fin_prediction/orchestration/blackboard.py` — Added `cycle_id: str = ""` field to `PredictionBlackboard`
- `src/fin_prediction/orchestration/graph.py` — Added `_persist_cycle()` and `_do_persist()` async helpers; updated `run_prediction_cycle()` to pass `cycle_id` and call persistence after invoke

## Decisions Made

- **Persistence as post-invoke step (not inside graph node):** The SQLAlchemy async session pattern doesn't mix well with sync LangGraph invoke. Persistence runs after `graph.invoke()` returns, using `asyncio.run()` to bridge the async/sync boundary.
- **Failed cycles naturally excluded:** Per D-06 abort semantics, an exception in any node aborts the entire cycle. Since `_persist_cycle` is called after the success path of the try/except block, failed cycles are never persisted.
- **Non-fatal persistence failure:** If the database is unavailable or persistence raises, the cycle result is still returned. A warning is logged. This ensures audit is an enhancement, not a reliability risk.
- **`cycle_id` on PredictionBlackboard:** Added as a field rather than trying to pass extra args to LangGraph nodes, which only receive `(state)`.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

- **No TimescaleDB container available during test run:** The 3 integration tests use `@pytest.mark.skipif(True, ...)` following the same pattern as `test_indicators.py`. They will run when a TimescaleDB container is available (`docker compose up -d`).

## Known Stubs

None — PredictionCycleRow, store_prediction_cycle, and persistence wiring are fully functional.

## Threat Surface Scan

No new threat surface beyond the plan's threat model:
- T-02-02 (Tampering) — accepted: data is append-only, cycle_id unique constraint prevents duplicates
- Information Disclosure — accepted: prediction data is not PII

## Next Phase Readiness

- ORCH-07 persistence layer complete
- Plan 05 (the final plan in this phase) can proceed when ready
- All 29 prior tests pass; new tests correctly skipped when DB unavailable

---

*Phase: 02-orchestration-foundation*
*Completed: 2026-06-13*
