---
status: testing
phase: 02-orchestration-foundation
source:
  - 02-01-SUMMARY.md
  - 02-02-SUMMARY.md
  - 02-03-SUMMARY.md
  - 02-04-SUMMARY.md
  - 02-05-SUMMARY.md
started: 2026-06-13T17:52:52Z
updated: 2026-06-13T17:52:52Z
---

## Current Test

number: 1
name: Cold Start Smoke Test
expected: |
  From a fresh shell, run the orchestration test suite. All orchestration-related tests pass with no failures or unexpected errors.
awaiting: user response

## Tests

### 1. Cold Start Smoke Test
expected: From a fresh shell, run `pytest tests/test_prediction_cycle.py tests/test_agent_registry.py tests/test_model_router.py tests/test_security.py -q`. All tests pass (some Docker-dependent persistence tests may be skipped).
result: [pending]

### 2. Trigger Prediction Cycle via CLI
expected: Run `python -m fin_prediction predict AAPL --db-path :memory:` (or configured DB). CLI prints a single JSON object to stdout with "status": "completed", "ticker": "AAPL", and a "cycle_id" field.
result: [pending]

### 3. Parallel Agent Execution
expected: Register two or more mock agents via the registry and run a prediction cycle. The resulting JSON contains an "agent_reports" array with one report per registered agent, each having "agent_id", "signal", "confidence", and "reasoning".
result: [pending]

### 4. Inspect Blackboard State
expected: The prediction cycle JSON output contains top-level keys: ticker, cycle_id, market_data_loaded, agent_reports, ensemble_result (with signal/confidence/audit_trail), and risk_assessment (with max_drawdown/volatility/position_size).
result: [pending]

### 5. Add Agent Without Modifying Orchestration Code
expected: Define a new agent as a plain Python function that accepts the blackboard state and returns an AgentReport. Register it with `register_agent("my-agent", my_agent_fn)`. Running the prediction cycle includes the new agent's report without editing graph.py, registry.py, or any orchestration node.
result: [pending]

### 6. Ticker Validation Blocks Invalid Input
expected: Run `python -m fin_prediction predict INVALID$ --db-path :memory:`. CLI exits with non-zero status and prints JSON error output containing "status": "failed" and a descriptive message. No exception traceback is leaked.
result: [pending]

### 7. Configurable Model Router Initializes
expected: Construct `ModelRouter` with default config (or custom provider:model strings). `get_fast_model()` and `get_reasoning_model()` each return a non-None chat model instance. Invalid provider strings raise immediately at construction time.
result: [pending]

### 8. Persisted Cycle Audit Retrieval
expected: With a running TimescaleDB (or test container), run a prediction cycle and query the `prediction_cycles` table. A row exists with matching `cycle_id`, `ticker`, and a JSONB `blackboard_snapshot` containing the full blackboard state, agent reports, and final prediction.
result: [pending]

## Summary

total: 8
passed: 0
issues: 0
pending: 8
skipped: 0
blocked: 0

## Gaps

[none yet]
