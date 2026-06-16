---
phase: 05-ensemble-engine
plan: 02
subsystem: orchestration
tags: ensemble, numpy, correlation, audit-trail, numpy.corrcoef, pytest

# Dependency graph
requires:
  - phase: 05-ensemble-engine (Plan 01)
    provides: EnsembleResult model with weights/weight_source fields, test stubs in test_ensemble.py/test_audit_trail.py, shared conftest fixtures

provides:
  - 8 pure computation functions for weighted voting, recommendation mapping, correlation penalty, and audit trail generation
  - 31 completed unit tests (22 ensemble + 9 audit trail) replacing all stubs

affects:
  - 05-ensemble-engine (Plan 03: ensemble_node wiring against these functions)
  - 05-ensemble-engine (Plan 04: weight_optimizer, independent module)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Pure function separation for testability (all computation is side-effect-free)
    - Progressive truncation strategy for audit trail (reasoning→100 chars → drop warnings → truncate agent outputs)
    - Correlation penalty with NaN/zero-variance guards for numerical stability

key-files:
  created: []
  modified:
    - src/fin_prediction/orchestration/nodes/ensemble.py
    - tests/test_ensemble.py
    - tests/test_audit_trail.py

key-decisions:
  - "Tie-breaking rule: equal weights for two+ directions returns neutral with 0 confidence"
  - "Audit trail truncation order per D-20: shorten reasoning 200→100, then trim warnings, then truncate agent outputs — aggregation math is NEVER truncated"
  - "NaN handling in correlation: agents with <2 data points or zero variance are filtered; NaN in corrcoef is explicitly skipped via np.isnan()"

requirements-completed:
  - ENSM-01
  - ENSM-02
  - ENSM-03
  - ENSM-04

# Metrics
duration: 40min
completed: 2026-06-17
---

# Phase 05 Ensemble Engine Plan 02: Ensemble Core Logic Summary

**Weighted voting, confidence-band recommendation mapping, correlation-penalized weight adjustment, and 7-section structured audit trail — 8 pure functions with 31 unit tests replacing all 29 stubs**

## Performance

- **Duration:** 40 min
- **Started:** 2026-06-17T03:07:37Z
- **Completed:** 2026-06-17T03:48:21Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- **8 pure functions implemented** in `ensemble.py`:
  - `_compute_initial_weights` — equal 1/N weights per D-01
  - `_weighted_vote` — direction-weighted accumulation with tie-breaking per D-03
  - `_map_recommendation` — all 7 direction+confidence band combinations per D-12
  - `_confidence_score` — 0-100 conversion per D-13
  - `_signal_value` — signed signal encoding per D-08
  - `_compute_penalty_matrix` — quadratic correlation penalty with NaN/zero-variance guards per D-09/D-10
  - `_fetch_historical_signals` — async SQLAlchemy query from prediction_cycles table per D-06/D-07
  - `_build_audit_trail` / `_truncate_audit` — 7-section structured audit trail with progressive truncation per D-15 through D-20
- **31 tests completed** (22 in test_ensemble.py, 9 in test_audit_trail.py) — all stubs replaced with real assertions
- **Stub `ensemble_node` preserved** — compiles and returns correct neutral default
- **Full suite green**: 149 passed, 9 skipped (ENSM-05 weight optimizer stubs for Plan 04), 0 regressions

## Task Commits

Each task was committed atomically:

1. **Task 1: Implement voting, recommendation mapping, and correlation penalty pure functions** — `b5f543b` (feat)
2. **Task 2: Implement audit trail builder and fill audit trail tests** — `0a416ca` (feat)

## Files Modified

- `src/fin_prediction/orchestration/nodes/ensemble.py` — Replaced 32-line stub with 380+ lines of pure function implementation
- `tests/test_ensemble.py` — 22 real tests replacing all stubs (ENSM-01, ENSM-02, ENSM-03)
- `tests/test_audit_trail.py` — 9 real tests replacing all stubs (ENSM-04)

## Decisions Made

- **Tie rule:** Equal-weight ties resolve to neutral with 0 confidence. Implemented as tolerance-based comparison (`abs(w2 - w1) < 1e-9`). The audit trail notes the tie in the Conflict Resolution section.
- **Alphabetical ordering:** Agent outputs in audit trail sorted by `agent_id` alphabetically — deterministic and predictable.
- **Truncation order per D-20:** (1) Shorten reasoning from 200→100 chars, (2) drop Warnings section lines, (3) truncate from Agent Outputs onward with `[TRUNCATED]` marker. Aggregation math and Final Result are never removed.
- **NaN handling in correlation:** Agents with <2 data points or `np.nanstd == 0` (zero variance) are filtered before matrix computation. NaN in `corrcoef` result is explicitly skipped via `np.isnan()` — no penalty applied for that pair.
- **Historical signal fetch:** Uses the existing `get_session()` / `select()` pattern from `persistence.py`, filtered by ticker and ordered by `created_at`. Returns empty dict if fewer than `min_cycles` (default 20) rows found.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

- **Test assertion fix in test_penalty_reduces_correlated_weights:** The original test asserted that with 2 equally-correlated agents both weights would drop below 0.5. This is incorrect — with exactly 2 equally-correlated agents, the penalty applies equally to both, so after normalization they remain at 0.5 each. Added a 3-agent scenario to demonstrate that the uncorrelated agent preserves higher relative weight.

## Threat Surface Scan

No new threat surface introduced:
- `_fetch_historical_signals` uses parameterized SQLAlchemy `select()` — no raw SQL construction (T-05-02 mitigated)
- `_compute_penalty_matrix` guards against NaN via `np.isnan()` and zero-variance via `np.nanstd() == 0` (T-05-04 mitigated)
- `_build_audit_trail` generates internal-only string; consumed via blackboard in future API phases (T-05-03 accepted)

## Stub Audit

No remaining stubs in this plan's scope. All test stubs have been replaced with real implementations.

Pre-existing stubs (out of scope):
- `tests/test_weight_optimizer.py` — 4 stubs for ENSM-05 (Plan 04)
- `tests/test_model_router.py::test_invalid_provider_raises` — pre-existing failure, unrelated to this plan

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- All 8 pure functions for ensemble computation are implemented and tested
- `ensemble_node` stub preserved — Plan 03 will wire the real `ensemble_node` using these functions
- 31 unit tests validate all ENSM-01 through ENSM-04 behaviors
- Ready for 05-03-PLAN.md: ensemble_node wiring, correlation-penalized voting, cycle integration, and warm-up detection

## Verification Results

- ✅ `python -m pytest tests/test_ensemble.py -x -q` — 22 passed
- ✅ `python -m pytest tests/test_audit_trail.py -x -q` — 9 passed
- ✅ `python -m pytest tests/ --ignore=tests/test_model_router.py -x -q` — 149 passed, 9 skipped
- ✅ `python -c "from fin_prediction.orchestration.nodes.ensemble import _weighted_vote, _map_recommendation, _compute_penalty_matrix, _build_audit_trail"` — all functions importable
- ✅ Stub `ensemble_node` preserved and callable

## Self-Check: PASSED

- [x] `src/fin_prediction/orchestration/nodes/ensemble.py` — modified with all 8 pure functions
- [x] `tests/test_ensemble.py` — 22 real tests (was 20 stubs)
- [x] `tests/test_audit_trail.py` — 9 real tests (was 9 stubs)
- [x] Commit `b5f543b` present (Task 1)
- [x] Commit `0a416ca` present (Task 2)
- [x] All functions importable without error
- [x] Full suite green (excluding pre-existing test_model_router failure)

---

*Phase: 05-ensemble-engine*
*Completed: 2026-06-17*
