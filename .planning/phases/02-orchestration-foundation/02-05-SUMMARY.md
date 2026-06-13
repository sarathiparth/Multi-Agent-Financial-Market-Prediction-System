---
phase: 02-orchestration-foundation
plan: 05
subsystem: orchestration
tags: security, hardening, validation, schema-constraints, error-formatting

# Dependency graph
requires:
  - phase: 02-orchestration-foundation (Plan 01)
    provides: PredictionBlackboard schema, graph nodes
  - phase: 02-orchestration-foundation (Plan 02)
    provides: Agent registry, Send API fan-out
  - phase: 02-orchestration-foundation (Plan 03)
    provides: Configurable ticker universe (settings.tickers)
  - phase: 02-orchestration-foundation (Plan 04)
    provides: cycle_id, run_prediction_cycle structure, structured logging
provides:
  - _validate_ticker() with regex format + universe whitelist check
  - ingest_node: ticker validated before data access (T-02-01)
  - Pydantic max_length constraints on all str fields in AgentReport, EnsembleResult, RiskAssessment, PredictionBlackboard
  - 'status' field in error JSON and structured log events
  - 16 security hardening tests in test_security.py
affects:
  - 06-backtesting-framework (ticker validation applies to replay inputs)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - ValueError with descriptive message for ticker validation rejection
    - Field(max_length=...) + Field(min_length=...) on Pydantic models
    - case-insensitive matching against ticker universe
    - json.dumps for predictable CLI error output
    - status="completed"/"failed" on structured log events

key-files:
  created:
    - tests/test_security.py — 16 tests for ticker validation, schema hardening, error flow
  modified:
    - src/fin_prediction/orchestration/nodes/ingest.py — Added _validate_ticker() + ingest_node validation call (86 lines)
    - src/fin_prediction/orchestration/blackboard.py — Added max_length constraints on all str fields (53 lines)
    - src/fin_prediction/cli/predict_cmd.py — Error JSON includes "status": "failed"
    - src/fin_prediction/orchestration/graph.py — Structured log events include status field

key-decisions:
  - "Ticker validation in ingest node (not graph entry) — avoids redundant validation for non-ingest pathways"
  - "ValueError for unknown ticker (not Exception) — D-06 error boundaries already handle ValueError differently"
  - "case-insensitive matching via .upper() — aligns with exchange convention for ticker normalization"
  - "max_length=64 for agent_id — UUID4 hex + some prefix is 36 chars, 64 leaves room"
  - "max_length=10000 for reasoning — generous but bounded prevents abuse"
  - "Error JSON includes 'status': 'failed' field — matches log event convention"

patterns-established:
  - "First-node validation gate: Validate inputs at the first node that touches them, not at graph entry. Ingest node validates ticker before any data access, preventing cascading failures."
  - "Schema hard boundaries: Pydantic max_length is a security constraint (not a validation rule) — it sets hard upper bounds to prevent memory exhaustion from unbounded string fields."

requirements-completed:
  - T-02-01
  - T-02-02
  - D-06

# Metrics
duration: 8min
completed: 2026-06-13
---

# Phase 02 Orchestration Foundation Plan 05: Security Hardening Summary

**Input validation (ticker universe whitelist + regex), Pydantic schema field constraints (max_length), structured error response formatting (status field), and 16 security hardening tests**

## Performance

- **Duration:** 8 min
- **Started:** 2026-06-13T16:31:22Z
- **Completed:** 2026-06-13T16:33:57Z
- **Tasks:** 3
- **Files modified:** 5

## Accomplishments

- **Ticker universe validation (T-02-01)** — `_validate_ticker()` in `ingest.py` performs two-stage validation: (1) regex format check (`^[A-Z0-9.-]{1,10}$` plus length 1-10) ensures ticker follows exchange symbol conventions and rejects injection patterns, empty strings, and whitespace; (2) case-insensitive whitelist match against the configured `settings.tickers` list. `ingest_node()` calls `_validate_ticker()` as its first operation, before any data access — preventing cascading failures from invalid tickers.
- **Schema field constraints (T-02-02)** — Added `max_length` (and `min_length` where appropriate) to all string fields across `PredictionBlackboard`, `AgentReport`, `EnsembleResult`, and `RiskAssessment`: `agent_id` (64), `reasoning` (10000), `audit_trail` (50000), `position_size` (500), `ticker` (1-10), `cycle_id` (64). These are hard upper bounds preventing memory exhaustion from unbounded string fields while accommodating all valid use cases.
- **Structured error responses (D-06)** — CLI error JSON now includes `"status": "failed"` field, matching the structured logging convention. Graph exception handler logs both `ticker` and `cycle_id` with `status="completed"` on success and `status="failed"` on failure. Three error flow tests verify: unknown ticker aborts with ValueError, valid ticker completes successfully, and CLI error output is valid JSON with status field.
- **16 security hardening tests** — `tests/test_security.py` with `TestTickerValidation` (8 tests), `TestSchemaHardening` (5 tests), and `TestErrorFlow` (3 tests). Full suite: 75 passed, 5 skipped (pre-existing), no regressions.

## Task Commits

Each task was committed atomically:

1. **Task 1: Ticker universe validation in ingest node** — `1265ea1` (feat)
2. **Task 2: Pydantic schema field constraints** — `1eec7da` (feat)
3. **Task 3: Robust error response formatting + error flow tests** — `75ba5e0` (feat)

## Files Created/Modified

### Created
- `tests/test_security.py` — 16 tests covering ticker validation (8), schema hardening (5), error flow (3)

### Modified
- `src/fin_prediction/orchestration/nodes/ingest.py` — Added `_validate_ticker()` with regex format check + universe whitelist; `ingest_node()` calls it first (86 lines)
- `src/fin_prediction/orchestration/blackboard.py` — Added `max_length` constraints on all str fields in AgentReport, EnsembleResult, RiskAssessment, PredictionBlackboard (53 lines)
- `src/fin_prediction/cli/predict_cmd.py` — Error JSON includes `"status": "failed"` field in the `except` handler
- `src/fin_prediction/orchestration/graph.py` — Structured log events now include `status="completed"` (success) and `status="failed"` (failure)

## Decisions Made

- **Ticker validation in ingest node, not graph entry:** The graph runner creates a `PredictionBlackboard` before invoking the graph. Putting validation in the graph entry would require either a new node or modifying the runner. The ingest node is the first place ticker data is accessed, so validating there is the natural boundary. This also avoids redundant validation for non-ingest pathways.
- **ValueError for unknown ticker (not generic Exception):** The D-06 error boundary in `run_prediction_cycle()` already separates ValueError from Exception — ValueError propagates cleanly with a descriptive message while generic Exception gets wrapped. Using ValueError aligns with this existing pattern.
- **Case-insensitive matching via `.upper()`:** Ticker normalization to uppercase before format check and whitelist matching ensures "aapl" and "AAPL" both match "AAPL" in the universe. This aligns with exchange convention where tickers are case-insensitive.
- **Field length limits based on domain analysis:** `agent_id` at 64 chars (UUID hex is 36, with prefix leaves room), `reasoning` at 10000 chars (generous for LLM output, prevents abuse), `audit_trail` at 50000 chars (trace aggregation), `ticker` at 1-10 chars (exchange max), `cycle_id` at 64 chars (prefix + ticker + timestamp fits easily).
- **Error JSON status field matches log convention:** The `"status": "failed"` field in CLI error JSON mirrors the `status="failed"` key in structured log events, ensuring consistent semantics across output channels.

## Deviations from Plan

### Auto-added Missing Functionality (Rule 2)

**1. Added `status` field to graph.py log events**
- **Found during:** Task 3 (error response formatting)
- **Issue:** Plan specified CLI error JSON should include `status: "failed"` but did not mention graph.py's structured log events. These are the same output channel used by the orchestrator — missing `status` on log events would create an inconsistency where log events and CLI JSON use different schemas for the same semantic.
- **Fix:** Added `status="completed"` to the success log event and `status="failed"` to the failure log event in `graph.py`'s `run_prediction_cycle()` exception handler.
- **Files modified:** `src/fin_prediction/orchestration/graph.py`
- **Commit:** `75ba5e0`

## Auth Gates

None — no authentication was required during this plan.

## Issues Encountered

- **Pre-existing warning in test_cli.py (unawaited coroutine mock):** Two CLI tests (`test_get_ticker_coverage_returns_available_at`, `test_get_ticker_coverage_structure`) produce a `RuntimeWarning: coroutine 'AsyncMockMixin._execute_mock_call' was never awaited`. This is a pre-existing issue in the CLI test suite, not related to this plan's changes.

## Known Stubs

None — all three hardening areas are fully implemented with passing tests.

## Threat Surface Scan

No new threat surface introduced beyond the plan's threat model:
- T-02-01 (Tampering): mitigated — ticker validated before data access
- T-02-02 (Tampering): mitigated — Pydantic max_length on all string fields
- D-06 (Denial of Service): mitigated — structured error responses prevent info leakage

## Next Phase Readiness

- T-02-01 ticker validation complete and tested
- T-02-02 schema constraints complete and tested
- D-06 error formatting complete and tested
- Plan 05 is the final plan in phase 02-orchestration-foundation
- All 75 tests pass; 5 skipped (pre-existing integration test infrastructure requirements)
- Phase 02 is ready for completion

## Self-Check: PASSED

- ✅ `src/fin_prediction/orchestration/nodes/ingest.py` — found
- ✅ `src/fin_prediction/orchestration/blackboard.py` — found
- ✅ `src/fin_prediction/cli/predict_cmd.py` — found
- ✅ `src/fin_prediction/orchestration/graph.py` — found
- ✅ `tests/test_security.py` — found
- ✅ Commit `1265ea1` — found
- ✅ Commit `1eec7da` — found
- ✅ Commit `75ba5e0` — found

---

*Phase: 02-orchestration-foundation*
*Completed: 2026-06-13*
