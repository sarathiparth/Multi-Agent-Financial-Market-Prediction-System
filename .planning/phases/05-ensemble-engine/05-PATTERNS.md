# Phase 5: Ensemble Engine - Pattern Map

**Mapped:** 2026-06-16
**Files analyzed:** 18 (10 source, 5 test, 3 configuration/support)
**Analogs found:** 6 / 6

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `src/fin_prediction/orchestration/nodes/ensemble.py` | controller | request-response + DB read | `src/fin_prediction/orchestration/nodes/ingest.py` | role-match |
| `src/fin_prediction/orchestration/weight_optimizer.py` (NEW) | utility | transform | `src/fin_prediction/agents/technical_analyst.py` | partial |
| `src/fin_prediction/orchestration/blackboard.py` | model | — | Existing — add fields only | exact |
| `tests/test_ensemble.py` (NEW) | test | unit | `tests/test_agent_registry.py` | role-match |
| `tests/test_audit_trail.py` (NEW) | test | unit | `tests/test_technical_analyst.py` | role-match |
| `tests/test_weight_optimizer.py` (NEW) | test | unit | `tests/test_agent_registry.py` | role-match |
| `tests/conftest.py` (APPEND) | test | fixture | `tests/conftest.py` | exact |

## Pattern Assignments

### `src/fin_prediction/orchestration/nodes/ensemble.py` (controller, request-response + DB read)

**Analog:** `src/fin_prediction/orchestration/nodes/ingest.py` (role-match — sync LangGraph node with `asyncio.run()` bridge for DB reads)

**Also consult:** `src/fin_prediction/agents/technical_analyst.py` (sync→async bridge pattern, error containment via `_safe_report`-style fallback)

---

#### LangGraph Node Signature (lines 84-108 of `ingest.py`):
```python
def ingest_node(state: PredictionBlackboard) -> dict:
    """Ingest node: validates ticker universe, then checks market data.

    Args:
        state: Current PredictionBlackboard state (ticker used).

    Returns:
        Dict with market_data_loaded flag.

    Raises:
        ValueError: If ticker validation fails.
        Exception: Re-raised per D-06 abort semantics.
    """
    log = logger.bind(ticker=state.ticker)
    try:
        ticker = state.ticker
        market_data_loaded = asyncio.run(_check_ticker_data(ticker))
        log.info("ingest_node_complete", market_data_loaded=market_data_loaded)
        return {"market_data_loaded": market_data_loaded}
    except ValueError as e:
        logger.error("ingest_node_validation_failed", ticker=state.ticker, error=str(e))
        raise  # D-06: abort on failure
    except Exception as e:
        logger.error("ingest_node_failed", ticker=state.ticker, error=str(e))
        raise  # D-06: abort on failure
```

**Key protocol:**
- Function signature: `(state: PredictionBlackboard) -> dict`
- Returns dict with single key matching the blackboard field name
- Uses `logger.bind()` for contextual logging
- **Ensemble must follow** — but use catch-all fallback per RESEARCH.md §Pattern 1 (return neutral `EnsembleResult` instead of re-raising), unlike ingest's re-raise pattern

---

#### Sync→Async Bridge Pattern (lines 58-82 of `ingest.py` + lines 550-555 of `technical_analyst.py`):

From `technical_analyst.py` (line 550-555):
```python
def technical_analyst(ticker: str) -> AgentReport:
    """Synchronous entry point used by the orchestration graph.

    Bridges the sync LangGraph node execution to the async analysis core.
    """
    return asyncio.run(_analyze(ticker))
```

From `ingest.py` (lines 58-82):
```python
async def _check_ticker_data(ticker: str) -> bool:
    """Check if market data exists for the given ticker."""
    try:
        from fin_prediction.data.storage.engine import get_session
        from fin_prediction.data.storage.repository import get_ticker_coverage
        async with get_session() as session:
            coverage = await get_ticker_coverage(session, ticker)
            has_data = coverage is not None and (coverage.get("present_days", 0) or 0) > 0
            return has_data
    except Exception:
        logger.warning("ingest_db_unavailable", ticker=ticker)
        return False
```

**Key protocol:**
- Sync entry point calls `asyncio.run(_async_core(...))`
- Private async function handles DB I/O
- DB session obtained via `get_session()` from `fin_prediction.data.storage.engine`
- **Ensemble must use same pattern** for `_fetch_historical_signals()` async private function

---

#### Error Fallback Pattern (lines 480-487 of `technical_analyst.py`):

```python
def _safe_report(ticker: str, reason: str) -> AgentReport:
    """Return a safe neutral report with the given reasoning text."""
    return AgentReport(
        agent_id="technical_analyst",
        direction="neutral",
        confidence=0.0,
        reasoning=reason,
    )
```

**Ensemble analog:** Return `EnsembleResult` with neutral recommendation and error audit trail per RESEARCH.md §Pattern 1, lines 226-231.

---

#### Current Stub (lines 14-32 of `ensemble.py`) — Must Replace:
```python
def ensemble_node(state: PredictionBlackboard) -> dict:
    logger.info("ensemble_node_stub", agent_count=len(state.agent_reports))
    return {
        "ensemble_result": EnsembleResult(
            recommendation="neutral",
            confidence_score=0.0,
            audit_trail="Stub: Phase 5 implements ensemble logic",
        ),
    }
```

---

#### Imports Pattern (lines 7-9 of `ensemble.py`, keep pattern):
```python
import structlog
from fin_prediction.orchestration.blackboard import EnsembleResult, PredictionBlackboard

logger = structlog.get_logger("fin_prediction")
```

**Add:** `import asyncio`, `import numpy as np` (for correlation), `from datetime import datetime, timezone`

---

### `src/fin_prediction/orchestration/weight_optimizer.py` (utility, transform — NEW)

**Analog:** `src/fin_prediction/agents/technical_analyst.py` (partial match — pure function module with no LangGraph dependency)

**No direct analog for CLI utility pattern.** Follow conventions from:

#### Top-level module structure pattern (from `technical_analyst.py` lines 1-9):
```python
"""Technical Analysis Agent — deterministic, LLM-free signal generator.

Reads the latest pre-computed IndicatorRow from the database, applies
hard-coded threshold rules to all 25 indicator columns, and returns a
structured AgentReport with direction, confidence, and reasoning.
"""

import asyncio
# ... stdlib + third-party imports ...
import structlog

from fin_prediction.orchestration.blackboard import AgentReport
# ... project imports ...

logger = structlog.get_logger("fin_prediction")
```

**No LangGraph dependency** — `weight_optimizer.py` is a standalone CLI utility. It does NOT participate in the graph.

---

### `src/fin_prediction/orchestration/blackboard.py` (model — MINOR changes)

**Existing `EnsembleResult` model (lines 30-35):**
```python
class EnsembleResult(BaseModel):
    """Result from the ensemble engine (Phase 5, stub for now)."""

    recommendation: Literal["strong_sell", "sell", "neutral", "buy", "strong_buy"] = "neutral"
    confidence_score: float = Field(ge=0.0, le=100.0, default=0.0)
    audit_trail: str = Field(default="", max_length=50000)
```

**Fields to add per RESEARCH.md Open Question #3:** `weights: dict[str, float]` and `weight_source: Literal["static", "optimized"]`. Follow existing field pattern with `Field()` descriptor and docstrings.

**Existing model pattern (lines 15-27):**
```python
class AgentReport(BaseModel):
    """Report from a single analyst agent (D-08)."""
    model_config = {"frozen": True}

    agent_id: str = Field(max_length=64, description="Unique agent identifier")
    direction: Literal["bullish", "bearish", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(max_length=10000, description="Free-text reasoning supporting the signal")
```

---

## Shared Patterns

### Logging
**Source:** All modules — project-wide standard
```python
import structlog
logger = structlog.get_logger("fin_prediction")
# Usage in functions:
log = logger.bind(agent_id="...", ticker=state.ticker)
log.info("event_name", field=value)
log.warning("event_name", field=value, error=str(e))
log.error("event_name", error=str(e))
logger.exception("event_name")  # when catching exceptions
```

### LangGraph Node Protocol
**Source:** `src/fin_prediction/orchestration/nodes/ingest.py`, `ensemble.py`, `risk_check.py`, `output.py`
- All nodes: `def node_name(state: PredictionBlackboard) -> dict`
- Return dict keys correspond to `PredictionBlackboard` field names
- Reducer fields (`agent_reports`, `debate_history`) use `operator.add` — return lists to append
- Single-writer fields (`ensemble_result`, `risk_assessment`) are set directly — return full model

### Graph Wiring (from `graph.py`)
**Source:** `src/fin_prediction/orchestration/graph.py` lines 58-68
```python
builder.add_edge("aggregate", "ensemble")   # aggregate → ensemble
builder.add_edge("ensemble", "risk_check")   # ensemble → risk_check
```
**Ensemble must NOT change graph wiring** — it's already connected.

### Pydantic Model Serialization
**Source:** `src/fin_prediction/orchestration/persistence.py` line 150; `graph.py` line 150
```python
snapshot = blackboard.model_dump(mode="json")
```

### Idempotent DB Storage
**Source:** `src/fin_prediction/orchestration/persistence.py` lines 38-69
```python
stmt = pg_insert(PredictionCycleRow).values(...).on_conflict_do_nothing(index_elements=["cycle_id"])
await session.execute(stmt)
await session.commit()
```

### Agent Reporting Protocol
**Source:** `src/fin_prediction/orchestration/blackboard.py` lines 15-27; `src/fin_prediction/orchestration/registry.py`
- Agents produce `AgentReport` with `agent_id`, `direction`, `confidence`, `reasoning`
- Registered at import time via `register_agent("agent_id", fn)`
- Ensemble reads `state.agent_reports` list (already collected by aggregate node)
- Ensemble does NOT register as an agent — it's a graph node, not an external agent

---

## Test Patterns

### Test Class Structure
**Source:** `tests/test_agent_registry.py` — cleanest unit test structure
```python
class TestFeatureName:
    """Req-ID: Feature description."""

    def setup_method(self):
        """Reset shared state before each test."""
        clear_agents()  # for registry-dependent tests

    def test_behavior(self):
        """Description of what's being tested."""
        from fin_prediction.module import function
        result = function(args)
        assert result == expected
```

### Async Test Pattern
**Source:** `tests/test_technical_analyst.py` lines 106-136
```python
@pytest.mark.asyncio
async def test_analyze_bullish_signal(self, patched_get_session):
    """A bullish indicator row yields a bullish report."""
    from fin_prediction.agents.technical_analyst import _analyze
    session = patched_get_session
    session.add(...)
    session.add(...)
    await session.commit()

    report = await _analyze("AAPL")
    assert isinstance(report, AgentReport)
    assert report.direction == "bullish"
```

### Fixture Pattern
**Source:** `tests/conftest.py` lines 128-139
```python
@pytest.fixture
def finbert_pipeline():
    """Return a stub FinBERT pipeline callable for unit tests."""
    def _pipeline(text: str) -> list[dict]:
        return [{"label": "positive", "score": 0.9}]
    return _pipeline
```

**Ensemble tests will need fixtures for:**
- Sample `AgentReport` instances (bullish, bearish, neutral with varying confidences)
- Expected weight dictionaries
- Correlation test data (signal vectors)

### E2E Cycle Test Pattern
**Source:** `tests/test_agent_registry.py` lines 165-201
```python
def test_full_cycle_with_agents(self):
    """With 2 registered agents, prediction cycle collects both reports."""
    from fin_prediction.orchestration.graph import run_prediction_cycle

    def analyst_a(ticker):
        return AgentReport(agent_id="analyst_a", direction="bullish", confidence=0.8, reasoning="...")
    def analyst_b(ticker):
        return AgentReport(agent_id="analyst_b", direction="bearish", confidence=0.6, reasoning="...")

    register_agent("analyst_a", analyst_a)
    register_agent("analyst_b", analyst_b)

    blackboard = run_prediction_cycle("AAPL", db_path=":memory:")

    assert len(blackboard.agent_reports) == 2
    assert blackboard.ensemble_result.recommendation == "neutral"  # Will change with Phase 5
```

### Config / Project Settings
**Source:** `C:\Users\sarat\pyproject.toml`

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
timeout = 120
```

```toml
[tool.poetry.group.dev.dependencies]
pytest = ">=8"
pytest-asyncio = ">=0.25"
pytest-timeout = ">=2"
testcontainers = ">=4"
```

**Key dependencies for ensemble:**
- `numpy >= 2.0` (already installed — for `numpy.corrcoef`)
- `structlog = "26.1.0"` (already installed — logging)
- `pydantic = "2.13.4"` (already installed — models)
- `sqlalchemy = {extras = ["asyncio"], version = "2.0.50"}` (already installed — DB reads)

---

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `src/fin_prediction/orchestration/weight_optimizer.py` | utility | transform | No existing CLI utility pattern in orchestration; closest is agent modules (pure functions + structlog) |

The weight optimizer is a standalone utility with no LangGraph dependency. Follow the module structure from `technical_analyst.py` (docstring, imports, constants, pure functions, `logger` at module level) but without the agent registration or async bridge.

---

## Metadata

**Analog search scope:**
- `src/fin_prediction/orchestration/nodes/` — all 4 node files
- `src/fin_prediction/orchestration/` — graph, blackboard, persistence, registry, router
- `src/fin_prediction/agents/` — both agent implementations
- `tests/` — all 13 test files + conftest
- `src/fin_prediction/config/` — settings
- `C:\Users\sarat\pyproject.toml` — project config
- `src/fin_prediction/exceptions.py` — domain error hierarchy
- `src/fin_prediction/data/models/base.py` — ORM base

**Files scanned:** ~30 source, test, and config files  
**Pattern extraction date:** 2026-06-16
