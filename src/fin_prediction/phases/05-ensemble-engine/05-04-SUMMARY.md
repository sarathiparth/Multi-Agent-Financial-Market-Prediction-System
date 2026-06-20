---
phase: 05-ensemble-engine
plan: 04
subsystem: orchestration
tags: ensemble, weight-optimization, grid-search, triple-holdout, cli

# Dependency graph
requires:
  - phase: 05-ensemble-engine (Plan 02)
    provides: _weighted_vote function used by _score_weights
  - phase: 05-ensemble-engine (Plan 03)
    provides: _load_optimized_weights consumes ensemble_weights.json written by --save flag

provides:
  - Offline weight optimization CLI utility with triple hold-out grid search
  - optimize_weights() pure function callable from scripts or scheduled tasks
  - ensemble_weights.json output format readable by _load_optimized_weights

affects:
  - 05-ensemble-engine (Phase complete — next: Phase 6 backtesting)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Standalone CLI utility with no LangGraph dependency (per PATTERNS.md "No Analog Found")
    - Dict-based interface for optimize_weights() to stay pure (no DB coupling)
    - Async bridge (_load_and_optimize) separates DB I/O from pure computation
    - Duck-typed report objects via SimpleNamespace avoid unnecessary AgentReport construction for direction-only data

key-files:
  created:
    - src/fin_prediction/orchestration/weight_optimizer.py (426 lines)
  modified:
    - tests/test_weight_optimizer.py (210 lines, 8 tests)

key-decisions:
  - "optimize_weights() accepts dict[str, list] for historical_reports to decouple from DB layer — lists contain direction strings for simple tests or AgentReport-like objects for real data"
  - "Duck-typed report objects via SimpleNamespace instead of constructing AgentReport for direction-only historical data — avoids FrozenInstanceError from AgentReport model_config frozen=True"
  - "Validation accuracy used for weight selection (not training accuracy) per triple hold-out protocol; test accuracy reported for information only"
  - "Grid search produces 11 combos for 2 agents, 66 for 3 agents — all at 0.1 increments per D-02"
  - "CLI uses argparse (not typer) to keep the module dependency-free for standalone use"

patterns-established:
  - "Optimizer is a standalone utility: dict-based I/O, no LangGraph, no graph wiring changes"
  - "Historical report loading fills SimpleNamespace objects from DB snapshots for compat with _weighted_vote"
  - "Grid search weights always sum to 1.0 (normalization enforced at generation time)"

requirements-completed:
  - ENSM-05

# Metrics
duration: 39min
completed: 2026-06-17
---

# Phase 05 Ensemble Engine Plan 04: Weight Optimizer Summary

**Offline triple hold-out weight optimizer with 0.1-step grid search, CLI entry point, and 8 passing tests — completes the ensemble engine phase with 167 tests passing, 0 regressions**

## Performance

- **Duration:** 39 min
- **Started:** 2026-06-17T06:14:44Z
- **Completed:** 2026-06-17T06:53:49Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- **Weight optimizer module** (426 lines) implementing ENSM-05: `_generate_weight_grid`, `_triple_holdout_split`, `_score_weights`, `optimize_weights`, `_load_historical_data`, and `cli()` entry point
- **Grid search** over 0.1 weight increments: 11 combos for 2 agents, 66 for 3 agents, all summing to 1.0
- **Triple hold-out** chronologically splits data into 60/20/20 training/validation/test periods — validation accuracy used for weight selection, test accuracy reported for information
- **Asynchronous DB loading** (`_load_historical_data`) reads `prediction_cycles` table via SQLAlchemy following the same pattern as `_fetch_historical_signals`
- **CLI entry point** with `--ticker` (required) and `--save` (writes `data/ensemble_weights.json`) producing structured output
- **8 passing tests** covering grid generation, triple hold-out separation, synthetic weight differentiation, CLI invocation, save flag, empty data, and single-agent edge cases
- **167 tests pass** with 0 regressions across the full suite

## Task Commits

Each task was committed atomically:

1. **Task 1: Implement weight optimizer with grid search and triple hold-out** — `6ecdac8` (feat)
2. **Task 2: Fill weight optimizer tests** — `e254b1f` (test)

## Key Files Created/Modified

- **`src/fin_prediction/orchestration/weight_optimizer.py`** — Created: 426-line module with grid search, triple hold-out, scoring, CLI entry point, and async DB loading
- **`tests/test_weight_optimizer.py`** — Filled: 8 tests replacing 4 stubs, covering all ENSM-05 requirements

## Decisions Made

- **Dict-based interface for optimize_weights:** Accepts `dict[str, list]` for historical reports to decouple from DB layer. Lists can contain direction strings (for tests) or AgentReport-like objects (for real data).
- **Duck-typed reports via SimpleNamespace:** Uses `types.SimpleNamespace` instead of constructing `AgentReport` objects for direction-only historical data, avoiding `FrozenInstanceError` from the frozen AgentReport model.
- **Validation accuracy for selection:** The optimizer selects weights based on validation period accuracy (not training), following proper triple hold-out protocol. Test accuracy is reported as an informational metric.
- **CLI uses argparse:** Follows the standalone utility pattern — no typer dependency, keeps the module free for import without side effects.

## Verification Results

- ✅ `python -m pytest tests/test_weight_optimizer.py -x -q` — 8 passed
- ✅ `python -m pytest tests/ --ignore=tests/test_model_router.py -x -q` — 167 passed, 5 skipped
- ✅ `python -c "from fin_prediction.orchestration.weight_optimizer import optimize_weights, cli"` — clean import
- ✅ Grid search generates 11 combos for 2 agents, 66 for 3 agents
- ✅ Triple hold-out splits 100 items into 60/20/20 with order preserved
- ✅ Optimizer correctly identifies stronger agent in synthetic data (a=0.6 > b=0.4)
- ✅ CLI --help produces structured output with expected flags
- ✅ --save writes ensemble_weights.json with ticker, weights, timestamps, and accuracy values

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

- None

## Threat Surface Scan

No new threat surface beyond what was already scoped. All file writes go to the project's `data/` directory, controlled by the `--save` flag (opt-in). CLI `--ticker` is consumed by argparse (standard string parsing, no shell injection).

## Next Phase Readiness

- Phase 5 complete — all 5 ENSM requirements implemented and tested
- Weight optimizer writes `data/ensemble_weights.json` that `_load_optimized_weights` reads
- 167 tests pass with 0 regressions
- Ready for Phase 6 (Backtesting Framework)

---

## Self-Check: PASSED

- [x] `src/fin_prediction/orchestration/weight_optimizer.py` — created (426 lines, all exports work)
- [x] `tests/test_weight_optimizer.py` — filled (210 lines, 8 tests all pass)
- [x] `.planning/phases/05-ensemble-engine/05-04-SUMMARY.md` — created
- [x] Commit `6ecdac8` present (Task 1)
- [x] Commit `e254b1f` present (Task 2)
- [x] `python -m pytest tests/test_weight_optimizer.py -x -q` — 8 passed
- [x] `python -m pytest tests/ --ignore=tests/test_model_router.py -x -q` — 167 passed, 5 skipped
- [x] `python -c "from fin_prediction.orchestration.weight_optimizer import optimize_weights, cli"` — clean import

---

*Phase: 05-ensemble-engine*
*Completed: 2026-06-17*
