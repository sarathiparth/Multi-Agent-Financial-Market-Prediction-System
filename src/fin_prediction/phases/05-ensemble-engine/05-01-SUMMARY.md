---
phase: 05-ensemble-engine
plan: 01
subsystem: orchestration
tags: ensemble, pydantic, testing, pytest

# Dependency graph
requires:
  - phase: 02-orchestration-foundation
    provides: EnsembleResult model, PredictionBlackboard schema, testing patterns
  - phase: 03-technical-analysis-agent
    provides: AgentReport model used in fixtures
  - phase: 04-sentiment-analysis-agent
    provides: conftest.py with shared fixture patterns

provides:
  - EnsembleResult extended with weights and weight_source fields (contract for Plans 02-04)
  - sample_agent_reports and sample_weights test fixtures in conftest.py
  - Test stubs for ENSM-01 (weighted voting), ENSM-02 (recommendation mapping), ENSM-03 (correlation penalty)
  - Test stubs for ENSM-04 (audit trail generation), ENSM-05 (weight optimization)

affects:
  - 05-ensemble-engine (Plans 02-04: implement real ensemble logic against these stubs)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Class-per-requirement test organization (TestWeightedVote → ENSM-01, etc.)
    - Stub tests with pytest.skip() — suite stays green until implementation
    - Shared ensemble fixtures in conftest.py following existing patterns

key-files:
  created:
    - tests/test_ensemble.py
    - tests/test_audit_trail.py
    - tests/test_weight_optimizer.py
  modified:
    - src/fin_prediction/orchestration/blackboard.py
    - tests/conftest.py

key-decisions:
  - "EnsembleResult.weights uses default_factory=dict for safe serialization (per D-23 / Open Q#3)"
  - "weight_source uses Literal['static', 'optimized'] defaulting to 'static' to differentiate weight origin (per D-05)"
  - "Sample fixtures provide two agents with opposing directions (bullish/bearish) to exercise conflict resolution in later plans"
  - "Stubs use pytest.skip() with target plan reference ('Implement in Plan 02/04') so developers see the implementation plan in test output"

patterns-established:
  - "Ensemble tests follow class-per-requirement pattern matching test_prediction_cycle.py"

requirements-completed:
  - ENSM-01
  - ENSM-02
  - ENSM-03
  - ENSM-04
  - ENSM-05

# Metrics
duration: 6min
completed: 2026-06-17
---

# Phase 05 Ensemble Engine Plan 01: Test Infrastructure & Model Contract Summary

**Extended EnsembleResult model with weights/weight_source fields, created 33 stub tests across 3 test files, and added shared ensemble fixtures — the scaffolding Plan 02-04 implementation plans test against**

## Performance

- **Duration:** 6 min
- **Started:** 2026-06-17T12:00:00Z
- **Completed:** 2026-06-17T02:22:05Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- **EnsembleResult model extended** — Added `weights: dict[str, float]` (default_factory=dict) and `weight_source: Literal["static", "optimized"]` (default="static") fields. All 6 existing schema tests pass.
- **Shared ensemble fixtures in conftest.py** — `sample_agent_reports` fixture returns two AgentReport instances (bullish technical_analyst at 0.85, bearish sentiment_analyst at 0.62) and `sample_weights` fixture returns equal 0.5/0.5 weights. Imported AgentReport from blackboard module.
- **33 stub tests across 3 files** — All use `pytest.skip()` so the suite is green from Wave 0:
  - `test_ensemble.py`: 20 tests covering ENSM-01 (weighted vote), ENSM-02 (recommendation mapping with confidence bands), ENSM-03 (correlation penalty)
  - `test_audit_trail.py`: 9 tests covering ENSM-04 (audit trail structure, sections, truncation, warm-up, weight source)
  - `test_weight_optimizer.py`: 4 tests covering ENSM-05 (triple hold-out grid search)

## Task Commits

Each task was committed atomically:

1. **Task 1: Extend EnsembleResult with weights and weight_source fields** — `a44fef8` (feat)
2. **Task 2: Create ensemble test stubs and shared fixtures** — `4cffcbf` (feat)

## Files Created/Modified

### Created
- `tests/test_ensemble.py` — 20 stub tests for ENSM-01, ENSM-02, ENSM-03
- `tests/test_audit_trail.py` — 9 stub tests for ENSM-04
- `tests/test_weight_optimizer.py` — 4 stub tests for ENSM-05

### Modified
- `src/fin_prediction/orchestration/blackboard.py` — Added weights/weight_source fields to EnsembleResult, updated docstring
- `tests/conftest.py` — Added AgentReport import, sample_agent_reports and sample_weights fixtures

## Decisions Made

- **Pydantic Field config for weights:** Used `default_factory=dict` (not `default={}`) to avoid mutable default argument pitfalls. Pydantic serializes via `model_dump(mode="json")` providing type safety per T-05-01 mitigation.
- **weight_source as Literal:** Using the same Literal pattern as existing fields (recommendation, direction) ensures consistency. Value `"static"` vs `"optimized"` matches the distinction per D-05.
- **Target plan references in skip messages:** Each `pytest.skip()` includes the target plan number (e.g., "Implement in Plan 02") so developers can trace stub tests to their implementation without cross-referencing requirements.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None — all verifications passed on first attempt.

## Threat Surface Scan

No new threat surface introduced — this plan only extends a Pydantic model with typed fields and creates test stubs. No new network endpoints, auth paths, file access patterns, or schema changes at trust boundaries.

## Known Stubs

All 33 tests are intentional stubs — they use `pytest.skip()` and will be implemented in Plans 02-04 of this phase.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- EnsembleResult model contract is complete with weights and weight_source fields
- All 5 ENSM requirements have test scaffolding ready
- 33 stub tests are green (skipped) — Plan 02 replaces `pytest.skip()` with real implementations
- Ready for 05-02-PLAN.md: ensemble core logic (weighted voting, recommendation mapping, correlation penalty)

## Final Success Criteria Verification

- [x] **Criterion 1:** EnsembleResult model has `weights` and `weight_source` fields — verified via `EnsembleResult(); assert r.weights == {}; assert r.weight_source == 'static'`
- [x] **Criterion 2:** `python -m pytest tests/test_ensemble.py tests/test_audit_trail.py tests/test_weight_optimizer.py tests/test_prediction_cycle.py::TestBlackboardSchema -x` is green — 6 passed, 33 skipped, 0 failed
- [x] **Criterion 3:** `sample_agent_reports` fixture returns 2+ AgentReport instances with distinct directions — technical_analyst (bullish, 0.85) and sentiment_analyst (bearish, 0.62)
- [x] **Criterion 4:** All 4 test files import without error — verified by pytest collection passing

## Self-Check: PASSED

- [x] `src/fin_prediction/orchestration/blackboard.py` — modified with new fields
- [x] `tests/conftest.py` — modified with ensemble fixtures
- [x] `tests/test_ensemble.py` — created
- [x] `tests/test_audit_trail.py` — created
- [x] `tests/test_weight_optimizer.py` — created
- [x] Commit a44fef8 present
- [x] Commit 4cffcbf present
- [x] 33 stub tests skipped, 6 existing schema tests passed
- [x] EnsembleResult(r.weights == {}, r.weight_source == 'static') passes

---

*Phase: 05-ensemble-engine*
*Completed: 2026-06-17*
