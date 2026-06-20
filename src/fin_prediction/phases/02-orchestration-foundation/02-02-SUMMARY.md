---
phase: 02-orchestration-foundation
plan: 02
subsystem: orchestration
tags: langgraph, send-api, agent-registry, parallel-execution

# Dependency graph
requires:
  - phase: 02-orchestration-foundation (Plan 01)
    provides: PredictionBlackboard schema, StateGraph backbone, stub run_agent/aggregate nodes
provides:
  - Agent registry module (register_agent, get_registered_agents, clear_agents)
  - Send API fan-out node with route_to_agents, run_agent, aggregate_agent_results
  - Dynamic parallel agent execution within a single LangGraph superstep
  - Graceful empty-registry handling (no agents → empty reports)
  - 11 tests covering registry, fan-out routing, and end-to-end cycles
affects:
  - 03-technical-analysis-agent (registers agent node via registry)
  - 04-sentiment-analysis-agent (registers agent node via registry)
  - 05-ensemble-engine (consumes AgentReport outputs from blackboard)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - LangGraph Send API for dynamic parallel fan-out (D-05)
    - Module-level agent registry with dict[str, Callable] (D-15)
    - Conditional edge returns list[Send] for N-way parallel branches
    - operator.add reducer on agent_reports prevents parallel overwrite (Pitfall 2)

key-files:
  created:
    - src/fin_prediction/orchestration/registry.py — Agent registry: register_agent(), get_registered_agents(), clear_agents()
    - src/fin_prediction/orchestration/nodes/analysis.py — Send API fan-out: route_to_agents(), run_agent(), aggregate_agent_results()
    - tests/test_agent_registry.py — 11 tests for registry, fan-out, and E2E cycles
  modified:
    - src/fin_prediction/orchestration/graph.py — Replaced stubs with real fan-out, conditional_edges
    - tests/test_prediction_cycle.py — Added setup_method clear_agents for test isolation

key-decisions:
  - "Empty registry routes via Send to aggregate with full state dict; aggregate reconstructs PredictionBlackboard for downstream compatibility"
  - "Dict-to-Pydantic reconstruction in aggregate_agent_results to handle Send API partial state delivery"
  - "Per-test registry isolation via clear_agents() in setup_method across both test files"
  - "module-level singleton registry (no class wrapper) per D-15 and PATTERNS.md"

patterns-established:
  - "Send API conditional edge: route_to_agents returns list[Send], one per registered agent"
  - "run_agent receives state dict (not PredictionBlackboard) from Send partial state"
  - "aggregate_agent_results handles both dict and Pydantic input via _get_report_count helper"
  - "Graph edge structure: START → ingest → conditional_edges(route_to_agents) → [run_agent] → aggregate → ensemble → ... → END"

requirements-completed:
  - ORCH-02
  - ORCH-03
  - ORCH-06

# Metrics
duration: 5min
completed: 2026-06-13
---

# Phase 02 Orchestration Foundation Plan 02: Parallel Agent Fan-Out Summary

**Dynamic agent registry module with LangGraph Send API fan-out — registered agents execute in parallel within a single superstep, each writing AgentReport to the blackboard via operator.add reducer**

## Performance

- **Duration:** 5 min
- **Started:** 2026-06-13T16:11:48Z
- **Completed:** 2026-06-13T16:16:02Z
- **Tasks:** 3
- **Files modified:** 5

## Accomplishments

- **Agent registry module** — `register_agent()`, `get_registered_agents()`, `clear_agents()` as module-level singleton (D-15). Downstream phases (3, 4) register agent nodes without modifying graph code.
- **Send API fan-out node** — `route_to_agents()` conditional edge creates one `Send` per registered agent. All agents execute concurrently in a single LangGraph superstep. Empty registry gracefully sends to aggregate for continued flow.
- **`run_agent()` Send receiver** — Executes registered agent function with ticker from blackboard state. Returns `AgentReport` wrapped in a list for the `operator.add` reducer (Pitfall 2 mitigation). Error propagation per D-06 abort semantics.
- **`aggregate_agent_results()` fan-in** — Logs report count; handles both Pydantic model (normal path) and dict (empty-registry Send path) by reconstructing `PredictionBlackboard` for downstream compatibility.
- **Graph rewired** — `_stub_run_agent` and `_stub_aggregate` removed. `ingest` → `conditional_edges(route_to_agents)` → `["run_agent", "aggregate"]` → `aggregate` → `ensemble` → ... → `END`.
- **11 new tests** — 4 registry tests (register, discover, clear, overwrite), 4 fan-out routing tests (empty registry, create sends, execute, error propagation), 3 end-to-end cycle tests (2-agent, 0-agent, 3-agent append).

## Task Commits

Each task was committed atomically:

1. **Task 1: Agent registry module** — `eb84876` (feat)
   - Created `registry.py` with register/discover/clear
   - 4 registry tests all passing

2. **Task 2: Send API fan-out node** — `117afa5` (feat)
   - Created `analysis.py` with route_to_agents, run_agent, aggregate_agent_results
   - 4 fan-out routing tests all passing

3. **Task 3: Wire fan-out into graph + E2E tests** — `ef884a9` (feat)
   - Replaced stubs in graph.py with real analysis.py functions
   - 3 E2E tests covering 2-agent, 0-agent, 3-agent cycles
   - 53/55 tests passing (2 pre-existing Docker skips)

## Files Created/Modified

### Created
- `src/fin_prediction/orchestration/registry.py` — Agent registry: `register_agent()`, `get_registered_agents()`, `clear_agents()`
- `src/fin_prediction/orchestration/nodes/analysis.py` — Send API fan-out: `route_to_agents()`, `run_agent()`, `aggregate_agent_results()`
- `tests/test_agent_registry.py` — 11 tests (registry + fan-out + E2E)

### Modified
- `src/fin_prediction/orchestration/graph.py` — Replaced stubs with real functions, conditional_edges for fan-out
- `tests/test_prediction_cycle.py` — Added `clear_agents()` in `setup_method` for registry isolation

## Decisions Made

- **Empty registry routes via Send to aggregate with full state dict**: When no agents are registered, `route_to_agents` sends the full state dict to the aggregate node. The aggregate function reconstructs a `PredictionBlackboard` from the dict so downstream nodes get the typed model — ensuring graceful behavior with zero agents.
- **Dict-to-Pydantic reconstruction in aggregate**: The aggregate node detects dict input (from empty-registry Send path) and calls `PredictionBlackboard(**state)` to reconstruct the typed model, enabling downstream nodes (ensemble, risk_check, output) to use attribute access without modification.
- **Per-test registry isolation**: Tests in both `test_agent_registry.py` and `test_prediction_cycle.py` clear the module-level registry in `setup_method` to prevent cross-test contamination.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Fixed empty-registry Send state compatibility with downstream nodes**

- **Found during:** Task 3 (E2E tests)
- **Issue:** The empty-registry path sent `Send("aggregate", {"agent_reports": []})` to the aggregate node. LangGraph delivered this as a plain dict, but downstream nodes (ensemble, risk_check, output) expect Pydantic `PredictionBlackboard` with dot-attribute access. The initial test crashed with `AttributeError: 'dict' object has no attribute 'agent_reports'`.
- **Fix:** Two changes: (1) `route_to_agents` now sends the full state dict (`state.model_dump() | {"agent_reports": []}`) to aggregate in the empty case. (2) `aggregate_agent_results` detects dict input and reconstructs a `PredictionBlackboard` from it, returning `model_dump()` so downstream nodes get the typed model.
- **Files modified:** `src/fin_prediction/orchestration/nodes/analysis.py`, `tests/test_agent_registry.py`
- **Verification:** `test_fanout_empty_registry` verifies Send carries full state. `test_full_cycle_no_agents` verifies end-to-end cycle with zero agents produces empty reports.
- **Committed in:** `117afa5` (Task 2) + `ef884a9` (Task 3)

**2. [Rule 1 - Bug] Fixed `send.args` attribute name in test assertions**

- **Found during:** Task 2 (fan-out routing tests)
- **Issue:** LangGraph's `Send` object uses `.arg` (singular), not `.args` (plural). Initial test assertions used `send.args` and got `AttributeError`.
- **Fix:** Changed all test assertions from `send.args[...]` to `send.arg[...]`.
- **Files modified:** `tests/test_agent_registry.py`
- **Verification:** All 4 fan-out routing tests pass.
- **Committed in:** `117afa5` (Task 2)

**3. [Rule 2 - Missing Critical] Added test isolation via clear_agents() in prediction cycle tests**

- **Found during:** Task 3 (cross-test isolation)
- **Issue:** The module-level `_AGENT_REGISTRY` persists across test files. Tests in `test_agent_registry.py` register agents that would contaminate `test_prediction_cycle.py` tests, which expect empty agent_reports.
- **Fix:** Added `setup_method` to `TestPredictionCycle` class that calls `clear_agents()` before each test.
- **Files modified:** `tests/test_prediction_cycle.py`
- **Verification:** All 12 prediction cycle tests pass in isolation and when run after agent registry tests.
- **Committed in:** `ef884a9` (Task 3)

---

**Total deviations:** 3 auto-fixed (1 blocking, 1 bug, 1 missing critical)
**Impact on plan:** All auto-fixes necessary for correctness. No scope creep.

## Issues Encountered

- **Send API state delivery:** LangGraph's `Send` delivers the arg dict directly to the target node without merging with the graph state schema. The empty-registry path needed special handling to reconstruct the typed state model for downstream compatibility. Fixed via dict-to-Pydantic reconstruction in `aggregate_agent_results`.
- **Test isolation with module-level singleton:** The global registry required explicit cleanup between test files. Added `clear_agents()` calls in both test files' setup methods.

## Known Stubs

| Location | Component | Phase | Description |
|----------|-----------|-------|-------------|
| `nodes/ensemble.py` | `ensemble_node` | Phase 05 | Returns neutral default with audit trail message |
| `nodes/risk_check.py` | `risk_check_node` | Phase 06 | Returns zeroed risk metrics with placeholder message |

These stubs are pre-existing from Plan 01. The fan-out replacement stubs (`_stub_run_agent`, `_stub_aggregate`) have been removed.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- Agent registry ready for Phase 3 (Technical Analysis Agent) and Phase 4 (Sentiment Analysis Agent) registration
- Parallel fan-out integrated into graph — downstream agents register via `register_agent('name', fn)` and are auto-discovered
- All 53 tests pass (2 pre-existing Docker integration skips)
- CLI output confirms: `run_prediction_cycle("AAPL")` with registered agents produces valid JSON with `agent_reports` populated

## Self-Check: PASSED

- [x] All 3 created files exist on disk
- [x] All 3 task commits present (eb84876, 117afa5, ef884a9)
- [x] No accidental file deletions
- [x] test_agent_registry.py: 11/11 tests pass
- [x] test_prediction_cycle.py: 12/12 tests pass (no regression)
- [x] Full suite: 53 passed, 2 skipped (pre-existing Docker integration tests)
- [x] CLI verification: `run_prediction_cycle("AAPL", db_path=":memory:")` with mock agent produces valid JSON
- [x] Graph edges verified: START → ingest → conditional_edges(route_to_agents) → [run_agent] → aggregate → ensemble → risk_check → output → END

---

*Phase: 02-orchestration-foundation*
*Completed: 2026-06-13*
