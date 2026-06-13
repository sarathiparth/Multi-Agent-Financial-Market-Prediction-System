---
phase: 02-orchestration-foundation
plan: 01
subsystem: orchestration
tags: langgraph, pydantic, state-machine, cli, sqlite-checkpoint

# Dependency graph
requires:
  - phase: 01-core-cli
    provides: project structure, data layer (repository, engine), CLI pattern, pytest config
provides:
  - PredictionBlackboard schema (AgentReport, EnsembleResult, RiskAssessment)
  - LangGraph StateGraph with 6 nodes in D-02 ordering
  - run_prediction_cycle() function
  - fin-prediction predict CLI command
  - SqliteSaver checkpointing infrastructure
affects:
  - 02-orchestration-foundation (Plans 02-05: parallel agent fan-out, ModelRouter, persistence)
  - 03-technical-analysis-agent (registers agent node in graph)
  - 04-sentiment-analysis-agent (registers agent node in graph)
  - 05-ensemble-engine (implements real ensemble logic)
  - 06-backtesting-framework (replays prediction cycles from persisted state)

# Tech tracking
tech-stack:
  added:
    - langgraph ^1.2.5 (orchestration framework)
    - langgraph-checkpoint-sqlite ^3.1.0 (SQLite checkpoint backend)
    - langchain-core ^1.4.7 (chat model abstractions)
    - aiosqlite ^0.20 (async SQLite driver)
  patterns:
    - LangGraph StateGraph with Pydantic BaseModel as state schema
    - LangGraph node signature: receives typed state, returns dict
    - Sequential flat graph with 6 nodes (parallel fan-out in Plan 02)
    - SqliteSaver context manager with unique thread_id per cycle
    - Dict-to-Pydantic conversion after graph.invoke() (Pitfall 1 workaround)
    - Graceful degradation in ingest node when DB unavailable

key-files:
  created:
    - src/fin_prediction/orchestration/__init__.py
    - src/fin_prediction/orchestration/blackboard.py
    - src/fin_prediction/orchestration/nodes/__init__.py
    - src/fin_prediction/orchestration/nodes/ingest.py
    - src/fin_prediction/orchestration/nodes/ensemble.py
    - src/fin_prediction/orchestration/nodes/risk_check.py
    - src/fin_prediction/orchestration/nodes/output.py
    - src/fin_prediction/orchestration/graph.py
    - src/fin_prediction/cli/predict_cmd.py
    - tests/test_prediction_cycle.py
  modified:
    - pyproject.toml
    - src/fin_prediction/cli/app.py

key-decisions:
  - "Used SqliteSaver from_conn_string() context manager for safe setup/teardown"
  - "Sync invoke() (not async) — CLI is sync-based, simplifies development"
  - "Sequential edges in Plan 02-01 (no Send API yet — fan-out added in Plan 02)"
  - "In-memory SQLite ('checkpoints.db' or ':memory:') for graph checkpointing"
  - "Ticker validation: basic non-empty guard in ingest node; universe validation deferred to Plan 05"

patterns-established:
  - "All graph nodes follow (state: PredictionBlackboard) -> dict signature"
  - "Stub nodes return Pydantic model instances (not raw dicts) for type safety"
  - "ingest_node wraps async DB call in asyncio.run() for sync compatibility"
  - "DB unavailability degrades gracefully (market_data_loaded: False, cycle continues)"
  - "Thread_id format: pred-{ticker}-{unix_timestamp} for uniqueness"

requirements-completed:
  - ORCH-01
  - ORCH-03
  - ORCH-04

# Metrics
duration: 12min
completed: 2026-06-13
---

# Phase 02 Orchestration Foundation Plan 01: Prediction Cycle Backbone Summary

**LangGraph state machine with PredictionBlackboard schema, 6-node graph, SqliteSaver checkpointing, and `fin-prediction predict` CLI command**

## Performance

- **Duration:** 12 min
- **Started:** 2026-06-13T15:57:00Z
- **Completed:** 2026-06-13T16:09:00Z
- **Tasks:** 2
- **Files modified:** 12

## Accomplishments

- **PredictionBlackboard schema** — Pydantic BaseModel with AgentReport (frozen, typed), EnsembleResult, RiskAssessment, and PredictionBlackboard with Annotated reducers for parallel-safe blackboard state
- **6-node LangGraph state machine** — ingest, run_agent (stub), aggregate (stub), ensemble (stub), risk_check (stub), output wired in D-02 sequential order
- **SqliteSaver checkpointing** — per-cycle thread_id (`pred-{ticker}-{timestamp}`), from_conn_string context manager for safe teardown
- **ingest_node** — validates ticker (non-empty guard per T-02-01), checks market data coverage via Phase 1 repository, graceful degradation when DB unavailable
- **`fin-prediction predict <ticker>` CLI** — Typer command producing machine-readable JSON to stdout (D-12), error JSON with non-zero exit code on failure
- **42/42 tests passing** — all existing tests green, 12 new orchestration tests cover schema validation, graph structure, cycle execution, and error propagation

## Task Commits

Each task was committed atomically:

1. **Task 1: Install deps, orchestration package, PredictionBlackboard schema** — `c539d6c` (feat)
   - Packages: langgraph ^1.2.5, langgraph-checkpoint-sqlite ^3.1.0, langchain-core ^1.4.7, aiosqlite ^0.20
   - Created orchestration package structure, blackboard.py with all 4 Pydantic models
   - 6 schema tests (all passing)

2. **Task 2: All 5 nodes, graph builder, CLI command, end-to-end tests** — `87f7937` (feat)
   - 4 node files (ingest, ensemble, risk_check, output) + graph.py + predict_cmd.py + app.py modification
   - 6 additional tests (graph structure, cycle execution, error propagation)

## Files Created/Modified

### Created
- `src/fin_prediction/orchestration/__init__.py` — Package init with docstring
- `src/fin_prediction/orchestration/blackboard.py` — PredictionBlackboard + AgentReport + EnsembleResult + RiskAssessment Pydantic models
- `src/fin_prediction/orchestration/nodes/__init__.py` — Package init with docstring
- `src/fin_prediction/orchestration/nodes/ingest.py` — Ingest node with ticker validation and DB coverage check
- `src/fin_prediction/orchestration/nodes/ensemble.py` — Stub ensemble node (Phase 5 placeholder)
- `src/fin_prediction/orchestration/nodes/risk_check.py` — Stub risk check node (Phase 6 placeholder)
- `src/fin_prediction/orchestration/nodes/output.py` — Output node with completion logging
- `src/fin_prediction/orchestration/graph.py` — Graph builder + run_prediction_cycle() with SqliteSaver
- `src/fin_prediction/cli/predict_cmd.py` — `predict <ticker>` CLI command
- `tests/test_prediction_cycle.py` — 12 tests (schema, graph structure, cycle, error propagation)

### Modified
- `pyproject.toml` — Added langgraph, langgraph-checkpoint-sqlite, langchain-core, aiosqlite
- `src/fin_prediction/cli/app.py` — Registered predict command in _add_commands()

## Decisions Made

- **SqliteSaver over AsyncSqliteSaver:** CLI is sync-based, so we use sync `invoke()` with `SqliteSaver.from_conn_string()` for simplicity. AsyncSqliteSaver can be adopted later if async graph execution is needed.
- **Sequential edges (no Send API in Plan 02-01):** The parallel fan-out pattern (Send API) is deferred to Plan 02-02. This plan establishes the backbone with sequential edges; Plan 02-02 replaces the stub run_agent/aggregate nodes with the real fan-out.
- **Graceful DB degradation:** If the database is uninitialized, ingest_node logs a warning and returns `market_data_loaded: False` rather than aborting the cycle. This allows development and testing without a running DB.
- **In-memory checkpointing for tests:** Tests use `db_path=":memory:"` so no checkpoint files are created during test runs. This keeps tests clean and self-contained.

## Known Stubs

| Location | Component | Phase | Description |
|----------|-----------|-------|-------------|
| `graph.py` | `_stub_run_agent` | Plan 02-02 | Temporary pass-through; replaced by Send API fan-out |
| `graph.py` | `_stub_aggregate` | Plan 02-02 | No-op; replaced by aggregation logic for fan-in |
| `nodes/ensemble.py` | `ensemble_node` | Phase 05 | Returns neutral default with audit trail message |
| `nodes/risk_check.py` | `risk_check_node` | Phase 06 | Returns zeroed risk metrics with placeholder message |

All stubs are intentional per the plan design. Downstream phases replace each stub with real logic.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

- **Pydantic frozen_instance error message format:** The test for frozen AgentReport used regex pattern `"frozen instance"` (with space), but Pydantic v2.13 uses `"frozen_instance"` (with underscore). Fixed the test regex to match the actual error output.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- Prediction cycle backbone is in place — `run_prediction_cycle("AAPL")` produces valid JSON output
- Ready for Plan 02-02: Parallel agent fan-out with Send API and aggregator logic
- Agent registry module will be created in Plan 02-02 alongside the fan-out pattern
- All 42 tests pass (0 failures, 2 pre-existing skips for Docker-dependent integration tests)

## Self-Check: PASSED

- [x] All 11 created files exist on disk
- [x] Both task commits present (c539d6c, 87f7937)
- [x] All 12 prediction cycle tests pass
- [x] Full test suite: 42 passed, 2 skipped (pre-existing Docker integration tests)
- [x] `fin-prediction predict AAPL --db-path :memory:` produces valid JSON output
- [x] Graph edges verified (START → ingest → run_agent → aggregate → ensemble → risk_check → output → END)

---

*Phase: 02-orchestration-foundation*
*Completed: 2026-06-13*
