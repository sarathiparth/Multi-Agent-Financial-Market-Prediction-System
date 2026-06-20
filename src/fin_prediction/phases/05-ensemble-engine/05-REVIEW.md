---
phase: 05-ensemble-engine
reviewed: 2026-06-17T04:00:00Z
depth: standard
files_reviewed: 7
files_reviewed_list:
  - src/fin_prediction/orchestration/blackboard.py
  - src/fin_prediction/orchestration/nodes/ensemble.py
  - src/fin_prediction/orchestration/weight_optimizer.py
  - tests/test_ensemble.py
  - tests/test_audit_trail.py
  - tests/test_weight_optimizer.py
  - tests/conftest.py
findings:
  critical: 2
  warning: 4
  info: 3
  total: 9
status: issues_found
---

# Phase 5: Ensemble Engine — Code Review Report

**Reviewed:** 2026-06-17T04:00:00Z
**Depth:** standard
**Files Reviewed:** 7
**Status:** issues_found

## Summary

Reviewed 7 source files covering the ensemble engine (weighted voting, correlation penalties, weight optimization, audit trail generation, and tests). Two **Critical** issues were found: the weight optimizer optimizes against circular targets (using previous ensemble predictions as "ground truth"), and the sync `ensemble_node` can crash when called from a running event loop. Additionally, four **Warning**-severity issues were identified, including a missing `latency_ms` field on `AgentReport` that always displays "N/A" in audit trails, a hardcoded relative path for weight files, and an unsafe `str.index()` call in the truncation path.

## Critical Issues

### CR-01: Weight optimizer optimizes against circular targets (ENSM-05 invalid)

**File:** `src/fin_prediction/orchestration/weight_optimizer.py:296-307`

**Issue:** The `_load_historical_data` function derives `actual_outcomes` from `snapshot.get("ensemble_result", {}).get("recommendation", "neutral")`. This means the "actual outcomes" used for scoring weight candidates are actually the **previous ensemble's predictions**, not real market outcome data. The optimizer is trying to find weights that reproduce previous ensemble decisions — a circular dependency that produces meaningless optimization results.

```python
# Lines 296-307 in _load_historical_data
ensemble = snapshot.get("ensemble_result", {})
if isinstance(ensemble, dict):
    recommendation = ensemble.get("recommendation", "neutral")
    # Map recommendation to direction
    if recommendation in ("strong_buy", "buy"):
        actual_outcomes.append("bullish")
    elif recommendation in ("strong_sell", "sell"):
        actual_outcomes.append("bearish")
    else:
        actual_outcomes.append("neutral")
```

The `actual_outcomes` variable should contain real market direction outcomes (what actually happened after each prediction), not the previous predictions. Without actual outcome data, `optimize_weights` will always find weights that best replicate whatever the previous ensemble said — the training/validation/test split only measures how well weights reproduce past ensemble outputs, not how well they predict markets.

**Fix:** Provide actual market outcome data from an external source (e.g., price movement after cycle timestamp). The `prediction_cycles` table does not store actual outcomes; a new column or data source is needed. Until then, the optimizer cannot produce meaningful results. One option:
1. Add an `actual_direction` column to `PredictionCycleRow`
2. After price data matures (e.g., N days after the prediction), backfill actual direction via a CLI command
3. Wire that column into `_load_historical_data`

Alternatively, if weight optimization must work without real outcomes, document the limitation explicitly and rename `actual_outcomes` to `previous_ensemble_outcomes` everywhere to make the circularity transparent.

---

### CR-02: `asyncio.run()` in synchronous node will crash from running event loop

**File:** `src/fin_prediction/orchestration/nodes/ensemble.py:575`

**Issue:** The `ensemble_node` function calls `asyncio.run(_async_ensemble(state))` to bridge between its sync LangGraph node contract and the async DB operations needed for historical signal fetching. If `ensemble_node` is ever invoked from an async context (e.g., if LangGraph's graph runner `ainvoke()` is used, or if a test calls it inside an async fixture), `asyncio.run()` raises `RuntimeError: asyncio.run() cannot be called from a running event loop`.

The same pattern exists in `graph.py:133` (`_persist_cycle` also uses `asyncio.run()`).

```python
# ensemble.py:539-582
def ensemble_node(state: PredictionBlackboard) -> dict:
    ...
    try:
        result = asyncio.run(_async_ensemble(state))  # <-- CRASHES in async context
```

**Fix:** Change the function signature to accept and propagate an optional event loop, or restructure the node to use `asyncio.get_event_loop().run_until_complete()` which at least reuses an existing loop. However, the most robust fix is to make `ensemble_node` async (matching `ainvoke` compatibility) if the graph runner supports it, or check for running loop:

```python
import asyncio

def ensemble_node(state: PredictionBlackboard) -> dict:
    ...
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Already in an async context — use the running loop
            result = loop.create_task(_async_ensemble(state))
            # But this returns a Task, not the result...
            # Better: restructure to be async-compatible
        else:
            result = loop.run_until_complete(_async_ensemble(state))
```

But this is messy. The real fix is to make the graph runner and all nodes async-aware, or to remove the async dependency from the ensemble node entirely by making historical signal fetching a synchronous operation (e.g., using `sync_to_async` bridges or a sync DB session pool).

**Recommendation:** Pre-load historical signals in the `run_prediction_cycle` wrapper and pass them through blackboard state, so `ensemble_node` needs no async I/O at all. This keeps the node synchronous per the established pattern.

---

### WR-01: `latency_ms` attribute missing from `AgentReport` — always displays "N/A"

**File:** `src/fin_prediction/orchestration/nodes/ensemble.py:357`
**Cross-file:** `src/fin_prediction/orchestration/blackboard.py:15-27`

**Issue:** The audit trail builder references `getattr(report, 'latency_ms', 'N/A')` on line 357, but `AgentReport` (defined in `blackboard.py`) has no `latency_ms` field. Per D-17, per-agent latency should appear in the audit trail, but it always shows "N/Ams":

```python
# ensemble.py:357
f"Latency: {getattr(report, 'latency_ms', 'N/A')}ms | "
```

This either needs the field added or the feature removed from the audit trail. Additionally, the format string would produce "N/Ams" (no space) which reads poorly.

**Fix:** Add `latency_ms: int | None = None` to `AgentReport` and populate it when reports are created in the analysis agents. Alternatively, if latency tracking is not yet implemented, remove the latency column:

```python
# Option A: Add field to AgentReport
class AgentReport(BaseModel):
    ...
    latency_ms: int | None = Field(default=None, description="Agent execution time in ms")

# Option B: Remove from audit trail (simpler, until latency tracking lands)
# In _build_audit_trail line 357:
f"Latency: N/Ams | "  # Remove the getattr
```

And fix the formatting to handle None:
```python
latency = getattr(report, 'latency_ms', None)
latency_str = f"{latency}ms" if latency is not None else "N/A"
```

---

### WR-02: Hardcoded relative path for ensemble weights file

**File:** `src/fin_prediction/orchestration/nodes/ensemble.py:518`
**File:** `src/fin_prediction/orchestration/weight_optimizer.py:417`

**Issue:** Both `_load_optimized_weights` and the CLI `--save` flag use `os.path.join("data", "ensemble_weights.json")` which is relative to the current working directory. If the application is run from a different directory (e.g., from a cron job, systemd service, or different project root), the weights file won't be found at runtime or will be written to the wrong location.

```python
# ensemble.py:518
weights_path = os.path.join("data", "ensemble_weights.json")
# weight_optimizer.py:417-419
weights_dir = os.path.join("data")
os.makedirs(weights_dir, exist_ok=True)
weights_path = os.path.join(weights_dir, "ensemble_weights.json")
```

**Fix:** Derive the path from a configurable setting (e.g., `settings.ensemble.weights_path`). Fall back to `Path.cwd() / "data"` only when config is absent:

```python
from fin_prediction.config.settings import Settings

def _load_optimized_weights(ticker: str) -> tuple[dict[str, float], str] | None:
    settings = Settings.load()
    weights_path = getattr(settings, "ensemble_weights_path", None) or \
        os.path.join("data", "ensemble_weights.json")
    ...
```

---

### WR-03: `str.index()` in `_truncate_audit` raises `ValueError` on missing section header

**File:** `src/fin_prediction/orchestration/nodes/ensemble.py:490`

**Issue:** The `_truncate_audit` function uses `result.index("--- Agent Outputs ---")` to find the truncation cut point. If the "--- Agent Outputs ---" section header is somehow missing (e.g., from a corrupted or edge-case result), `str.index()` raises `ValueError` instead of returning a safely truncated fallback. Since this function is called from the resilience path of `_build_audit_trail`, it should be maximally defensive.

```python
# ensemble.py:490 — ValueError risk
cutoff = result.index("--- Agent Outputs ---")
preserved = result[:cutoff]
```

**Fix:** Use `str.find()` which returns -1 on missing:

```python
cutoff = result.find("--- Agent Outputs ---")
if cutoff == -1:
    return result[:max_len]
preserved = result[:cutoff]
```

---

### WR-04: Redundant duplicate DB query for historical signals

**File:** `src/fin_prediction/orchestration/nodes/ensemble.py:619-620, 633-634`

**Issue:** In the non-optimized, post-warm-up code path, `_fetch_historical_signals` is called **twice** — first at line 619 (`min_cycles=1`) to determine warm-up status, then at line 634 (`min_cycles=20`) to get full history for penalty computation. The first call's results are discarded and re-queried. This doubles DB load, adds latency, and introduces a (small) window for data inconsistency between the two queries.

```python
# Line 619 — first call
historical_signals = await _fetch_historical_signals(state.ticker, min_cycles=1)

# ... warm-up check ...

# Line 634 — second call (same data, larger min_cycles)
full_signals = await _fetch_historical_signals(state.ticker, min_cycles=20)
```

**Fix:** Make a single call with `min_cycles=20`. If the result has sufficient data, use it for both warm-up detection and penalty computation. If insufficient (< 20 rows), treat as warm-up:

```python
historical_signals = await _fetch_historical_signals(state.ticker, min_cycles=20)
completed_cycles = len(next(iter(historical_signals.values()), []))

if completed_cycles < 20:
    warmup_info = f"[INFO] Correlation penalty inactive: warm-up period ({completed_cycles}/20 cycles)"
else:
    if weight_source == "static":
        adjusted = _compute_penalty_matrix(historical_signals, weights)
        if adjusted != weights:
            weight_source = "static_with_penalty"
            warnings.append(...)
            weights = adjusted
```

This avoids the duplicate fetch entirely and simplifies the logic.

---

### IN-01: Weight optimizer has no mechanism to ingest real outcome data

**File:** `src/fin_prediction/orchestration/weight_optimizer.py:237-311`

**Issue:** Even if the circular target bug (CR-01) were fixed, the data model and CLI have no facility to provide actual market outcome data. The `_load_historical_data` function is tightly coupled to the `prediction_cycles` table, which stores predictions, not outcomes. An external data source and a mechanism to align it with cycle timestamps would be needed.

**Fix:** Document the architectural gap in the module docstring. Plan to add an `actual_direction` column to `PredictionCycleRow` and a backfill CLI command that reads subsequent price data to determine actual outcome.

---

### IN-02: `test_node_error_fallback` uses `pytest.MonkeyPatch()` directly instead of fixture

**File:** `tests/test_ensemble.py:433`

**Issue:** The test creates `monkeypatch = pytest.MonkeyPatch()` directly rather than using the injected `monkeypatch` fixture parameter. While the `finally` block calls `monkeypatch.undo()`, this bypasses pytest's fixture lifecycle management. If the test is refactorted or if cleanup logic changes, this could leave stray patches active.

**Fix:** Add `monkeypatch` as a function parameter:

```python
def test_node_error_fallback(self, monkeypatch):
    ...
    monkeypatch.setattr(ensemble_mod, "_fetch_historical_signals", mock_fetch)
    monkeypatch.setattr(ensemble_mod, "_async_ensemble", broken_async)
    ...
    # No explicit undo needed — pytest handles it
```

---

### IN-03: `test_save_flag` has dead code from incomplete first attempt

**File:** `tests/test_weight_optimizer.py:146-178`

**Issue:** The `test_save_flag` method contains a complete first attempt at testing save logic inside a `with patch(...)` block that ends with a bare `pass` (line 158). The test then restarts with a slightly different patching approach (lines 160-178). The first attempt's code is dead and confusing:

```python
# Line 154-158 — First (abandoned) attempt
with patch(...):
    from fin_prediction.orchestration.weight_optimizer import cli
    pass  # <-- dead code
```

**Fix:** Remove the redundant first attempt (lines 146-158), keeping only the working second approach:

```python
def test_save_flag(self, tmp_path):
    orig_dir = os.getcwd()
    os.chdir(tmp_path)
    try:
        from unittest.mock import patch

        async def mock_load_data(ticker):
            return ({"a": 0.7, "b": 0.3}, 0.65, 0.62, "2026-06-17T12:00:00Z")

        with patch(
            "fin_prediction.orchestration.weight_optimizer._load_and_optimize",
            mock_load_data,
        ):
            test_args = ["weight_optimizer", "--ticker", "AAPL", "--save"]
            with patch.object(sys, "argv", test_args):
                from fin_prediction.orchestration.weight_optimizer import cli
                cli()

        weights_path = os.path.join(tmp_path, "data", "ensemble_weights.json")
        assert os.path.exists(weights_path)
        ...
    finally:
        os.chdir(orig_dir)
```

---

## Files Without Issues

**`src/fin_prediction/orchestration/blackboard.py`** — Clean, well-typed Pydantic models. No defects found. The `latency_ms` gap (referenced in WR-01) is a cross-cutting concern but the file itself is correct.

**`tests/conftest.py`** — Shared fixtures are well-structured. No issues found. The `db_container` fixture's exception handling is appropriate for testing.

**`tests/test_audit_trail.py`** — Comprehensive section-by-section testing. No issues found.

---

_Reviewed: 2026-06-17T04:00:00Z_
_Reviewer: gsd-code-reviewer (the agent)_
_Depth: standard_
