---
phase: 05-ensemble-engine
plan: 03
subsystem: orchestration
tags: ensemble, langgraph, async, weighted-voting, correlation-penalty, weight-optimization

# Dependency graph
requires:
  - phase: 05-ensemble-engine (Plan 02)
    provides: 8 pure computation functions for weighted voting, correlation penalty, recommendation mapping, audit trail generation

provides:
  - Complete ensemble_node LangGraph node with sync→async bridge for DB reads
  - _load_optimized_weights function for ENSM-05 weight optimizer integration
  - Error resilience: neutral fallback on any exception with [ERROR] audit trail
  - 10 integration tests covering ensemble_node, warm-up, optimized weights, and error paths

affects:
  - 05-ensemble-engine (Plan 04: weight_optimizer reads/writes ensemble_weights.json that _load_optimized_weights reads)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Sync entry point + async core for LangGraph node with DB reads (Pattern 1 from RESEARCH.md)
    - Weight source tracking: static → static_with_penalty → optimized (three-tier)
    - Warm-up period detection: < 20 cycles skips correlation penalty
    - Optimized weights skip correlation penalty (optimizer accounts for it)

key-files:
  created: []
  modified:
    - src/fin_prediction/orchestration/nodes/ensemble.py
    - src/fin_prediction/orchestration/blackboard.py
    - tests/test_ensemble.py

key-decisions:
  - "EnsembleResult.weight_source supports three values: static, static_with_penalty, optimized (added 'static_with_penalty' to the Literal)"
  - "Optimized weights skip correlation penalty — the optimizer already accounts for correlation during grid search on separate time periods"
  - "Async DB fetch uses min_cycles=1 for warm-up check (performance: avoids full historical load during warm-up), then full fetch only when needed"

patterns-established:
  - "Weight source three-tier: static (1/N) → static_with_penalty (correlation-adjusted) → optimized (ENSM-05)"
  - "Error fallback on any exception returns neutral with [ERROR] audit trail prefix"
  - "Empty agent reports returns neutral with [WARN] audit trail prefix"

requirements-completed:
  - ENSM-01
  - ENSM-02
  - ENSM-03
  - ENSM-04

# Metrics
duration: 32min
completed: 2026-06-17
---

# Phase 05 Ensemble Engine Plan 03: Complete ensemble_node Wiring Summary

**Full ensemble_node replacement with sync→async bridge, warm-up detection, three-tier weight source tracking (static/static_with_penalty/optimized), and 10 integration tests — 159 tests pass with 0 regressions**

## Performance

- **Duration:** 32 min
- **Started:** 2026-06-17T05:00:00Z (approx)
- **Completed:** 2026-06-17T05:32:35Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- **Full ensemble_node implementation** replacing the stub — sync entry point with `asyncio.run()` bridge to async core for DB reads, following Pattern 1 from RESEARCH.md
- **Three-tier weight source tracking:** `static` (1/N), `static_with_penalty` (correlation-adjusted), `optimized` (ENSM-05 loaded weights)
- **Warm-up detection:** First call gets historical cycle count with `min_cycles=1`, uses < 20 threshold to skip correlation penalty during warm-up
- **Optimized weights integration:** `_load_optimized_weights` reads `data/ensemble_weights.json` written by Plan 04 weight optimizer CLI (`--save` flag)
- **Correlation penalty skipped when optimized** — the triple hold-out optimizer already accounts for correlation
- **Error resilience:** Any exception in the async core returns neutral fallback with `[ERROR]` audit trail; empty reports return neutral with `[WARN]` audit trail
- **EnsembleResult model updated:** `weight_source` Literal now supports `"static_with_penalty"` for correlation-adjusted weights
- **10 integration tests** covering: populated results, empty fallback, bullish/bearish majority, all 7 audit trail sections, warm-up detection, weight source tracking, optimized weights loading, correlation penalty skip with optimized weights, and error fallback

## Task Commits

Each task was committed atomically:

1. **Task 1: Rewrite ensemble_node with full wiring and sync→async bridge** — `7e04ece` (feat)
2. **Task 2: Add integration tests for ensemble_node and full graph cycle** — `f715489` (test)

## Key Files Modified

- **`src/fin_prediction/orchestration/nodes/ensemble.py`** — Replaced 16-line stub with 164 lines of full implementation: `ensemble_node`, `_async_ensemble`, `_load_optimized_weights`
- **`src/fin_prediction/orchestration/blackboard.py`** — Added `"static_with_penalty"` to `EnsembleResult.weight_source` Literal
- **`tests/test_ensemble.py`** — Added 10 integration tests (now 32 total ensemble tests)

## Decisions Made

- **Weight source three-tier:** The plan specifies `static`, `static_with_penalty`, and `optimized`. The `EnsembleResult.model` originally only had `Literal["static", "optimized"]` — added `"static_with_penalty"` as a Rule 2 deviation.
- **Optimized weights skip correlation penalty:** When optimized weights are loaded, the correlation penalty step is skipped because the triple hold-out optimizer already accounts for correlation during grid search.
- **Two-phase historical fetch:** First fetch with `min_cycles=1` to get cycle count (performance), then full fetch with `min_cycles=20` only when needed for correlation matrix computation.
- **Error fallback audit trail:** Errors return `"[ERROR] Ensemble computation failed — returned neutral fallback."` with weight_source "static". Empty reports return `"[WARN] No agent reports received — returned neutral fallback."`

## Verification Results

- ✅ `python -m pytest tests/test_ensemble.py -x -q` — 32 passed
- ✅ `python -m pytest tests/test_audit_trail.py -x -q` — 9 passed
- ✅ `python -m pytest tests/ --ignore=tests/test_model_router.py -x -q` — 159 passed, 9 skipped
- ✅ `python -c "from fin_prediction.orchestration.nodes.ensemble import ensemble_node, _load_optimized_weights; from fin_prediction.orchestration.blackboard import PredictionBlackboard, AgentReport; state = PredictionBlackboard(ticker='TEST', cycle_id='test', agent_reports=[AgentReport(agent_id='a', direction='bullish', confidence=0.8, reasoning='test')]); r = ensemble_node(state); print(r['ensemble_result'].recommendation)"` — produces output (neutral fallback without DB)
- ✅ Smoke test via short Python script with mocked DB — all 7 manual verification tests passed (populated result, empty fallback, warm-up, audit sections, bullish majority, bearish majority)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Added "static_with_penalty" to EnsembleResult.weight_source Literal**
- **Found during:** Task 1 (ensemble_node implementation)
- **Issue:** The `EnsembleResult` model in `blackboard.py` had `weight_source: Literal["static", "optimized"]` but the plan's `_async_ensemble` assigns `"static_with_penalty"` when correlation penalty is applied. Without this fix, Pydantic would raise a validation error.
- **Fix:** Updated the Literal to `Literal["static", "static_with_penalty", "optimized"]` and updated the Field description.
- **Files modified:** `src/fin_prediction/orchestration/blackboard.py`
- **Verification:** Tests pass and `"static_with_penalty"` is a valid weight_source value.
- **Committed in:** `7e04ece` (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 missing critical)
**Impact on plan:** Required for correctness — the implementation assigns a value the model couldn't accept. No scope creep.

## Issues Encountered

- **Smoke test requires database:** The plan's end-to-end smoke test (`python -c "..."`) requires a running TimescaleDB because `_fetch_historical_signals` calls `get_session()`. Without a DB, `ensemble_node` returns the error fallback (neutral). The 10 integration tests all pass with mocked DB via monkeypatch.
- **structlog UnicodeEncodeError on Windows:** The `structlog.exception()` call in the error path uses box-drawing Unicode characters in its traceback rendering, causing a secondary `UnicodeEncodeError` on Windows cp1252 console after the ensemble_node has already caught the original exception. This is cosmetic — the ensemble logic works correctly and the fallback value is returned.

## Threat Surface Scan

No new threat surface beyond what was already scoped:

| Code Path | Trigger | Audit Trail |
|-----------|---------|-------------|
| Success (post-warm-up) | >= 20 cycles, reports present | Full 7-section with correlation penalty |
| Success (warm-up) | < 20 cycles, reports present | Full 7-section with warm-up note, no penalty |
| Empty reports | len(agent_reports) == 0 | Single-line [WARN] |
| Exception | Any unexpected error | Single-line [ERROR] fallback |

All 4 paths from the threat register's audit completeness verification are implemented.

## Next Phase Readiness

- Complete ensemble_node ready for graph integration — `ensemble_node` is already wired in `graph.py` (no changes needed per D-21)
- `_load_optimized_weights` reads from `data/ensemble_weights.json` — Plan 04 (weight_optimizer CLI) will write this file
- 159 tests pass with 0 regressions
- Ready for 05-04-PLAN.md: weight_optimizer module with grid search, triple hold-out, and CLI entry point

## Self-Check: PASSED

- [x] `src/fin_prediction/orchestration/nodes/ensemble.py` — modified with full ensemble_node, _async_ensemble, _load_optimized_weights
- [x] `src/fin_prediction/orchestration/blackboard.py` — modified with "static_with_penalty" added to weight_source Literal
- [x] `tests/test_ensemble.py` — 10 new integration tests added (32 total ensemble tests)
- [x] `.planning/phases/05-ensemble-engine/05-03-SUMMARY.md` — created
- [x] Commit `7e04ece` present (Task 1)
- [x] Commit `f715489` present (Task 2)
- [x] `python -m pytest tests/test_ensemble.py -x -q` — 32 passed
- [x] `python -m pytest tests/test_audit_trail.py -x -q` — 9 passed
- [x] `python -m pytest tests/ --ignore=tests/test_model_router.py -x -q` — 159 passed, 9 skipped

---

*Phase: 05-ensemble-engine*
*Completed: 2026-06-17*
