# Phase 2: Orchestration Foundation - Pattern Map

**Mapped:** 2026-06-13
**Files analyzed:** 17 (12 new, 3 modified, 2 package inits)
**Analogs found:** 17 / 17

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `src/fin_prediction/orchestration/__init__.py` | package-init | — | `src/fin_prediction/data/__init__.py` | exact |
| `src/fin_prediction/orchestration/blackboard.py` | model | CRUD | `src/fin_prediction/config/settings.py` | role-match |
| `src/fin_prediction/orchestration/graph.py` | service | request-response | `src/fin_prediction/data/ingest/ingestion.py` | role-match |
| `src/fin_prediction/orchestration/router.py` | service | request-response | `src/fin_prediction/config/settings.py` | partial |
| `src/fin_prediction/orchestration/registry.py` | utility | event-driven | `src/fin_prediction/data/ingest/datasource.py` | partial |
| `src/fin_prediction/orchestration/persistence.py` | service | CRUD | `src/fin_prediction/data/storage/repository.py` | role-match |
| `src/fin_prediction/orchestration/nodes/__init__.py` | package-init | — | `src/fin_prediction/data/__init__.py` | exact |
| `src/fin_prediction/orchestration/nodes/ingest.py` | service | CRUD | `src/fin_prediction/data/ingest/ingestion.py` | role-match |
| `src/fin_prediction/orchestration/nodes/analysis.py` | service | event-driven | `src/fin_prediction/data/ingest/datasource.py` | partial |
| `src/fin_prediction/orchestration/nodes/ensemble.py` | service | request-response | `src/fin_prediction/data/ingest/ingestion.py` | partial |
| `src/fin_prediction/orchestration/nodes/risk_check.py` | service | request-response | `src/fin_prediction/data/ingest/ingestion.py` | partial |
| `src/fin_prediction/orchestration/nodes/output.py` | service | transform | `src/fin_prediction/cli/quality_cmd.py` | partial |
| `src/fin_prediction/cli/predict_cmd.py` | controller | request-response | `src/fin_prediction/cli/ingest_cmd.py` | exact |
| `tests/test_orchestration.py` | test | — | (no existing tests — use RESEARCH.md pattern) | none |
| `src/fin_prediction/cli/app.py` *(modify)* | controller | request-response | *(self — add command registration)* | exact |
| `src/fin_prediction/config/settings.py` *(modify)* | config | — | *(self — add nested settings model)* | exact |
| `pyproject.toml` *(modify)* | config | — | *(self — add dependencies)* | exact |

## Pattern Assignments

---

### `src/fin_prediction/cli/predict_cmd.py` (controller, request-response)

**Analog:** `src/fin_prediction/cli/ingest_cmd.py`

**Imports pattern** (lines 1-22):
```python
"""`fin-prediction predict <ticker>` CLI command (D-11)."""
import json
import structlog
import typer

from fin_prediction.orchestration.graph import run_prediction_cycle

logger = structlog.get_logger("fin_prediction")
```

**Core CLI command pattern** (ingest_cmd.py lines 26-87, predict_cmd variant):
```python
def predict_cmd(
    ticker: str = typer.Argument(..., help="Stock ticker symbol (e.g., AAPL)"),
    db_path: str = typer.Option("checkpoints.db", "--db-path", help="Checkpoint database path"),
) -> None:
    """Run a full prediction cycle for a ticker.

    Outputs machine-readable JSON to stdout per D-12.
    """
    try:
        blackboard = run_prediction_cycle(ticker=ticker, db_path=db_path)
        output = blackboard.model_dump_json(indent=2)
        print(output)
    except Exception as e:
        logger.error("predict_command_failed", ticker=ticker, error=str(e))
        error_output = json.dumps({"error": str(e), "ticker": ticker})
        print(error_output)
        raise typer.Exit(code=1)
```

**Error handling pattern** (ingest_cmd.py lines 82-87):
```python
    try:
        results = asyncio.run(run_ingestion(settings, ticker_list))
    except Exception as e:
        logger.error("ingest_cli_fatal_error", error=str(e))
        console.print(f"[red]Fatal error: {e}[/red]")
        raise typer.Exit(code=1) from e
```

**Structlog logger pattern** (ingest_cmd.py lines 13, 22):
```python
import structlog
logger = structlog.get_logger("fin_prediction")
```

---

### `src/fin_prediction/cli/app.py` (modify — controller)

**Analog:** Existing file itself. Add `predict_cmd` import and registration following the exact `_add_commands()` pattern.

**Pattern to follow** (app.py lines 30-41):
```python
def _add_commands() -> None:
    """Register subcommand modules with the app."""
    from fin_prediction.cli.ingest_cmd import ingest_cmd
    from fin_prediction.cli.quality_cmd import quality_report_cmd
    from fin_prediction.cli.predict_cmd import predict_cmd  # ADD

    app.command(name="ingest")(ingest_cmd)
    app.command(name="quality-report")(quality_report_cmd)
    app.command(name="predict")(predict_cmd)  # ADD
```

---

### `src/fin_prediction/orchestration/blackboard.py` (model, CRUD)

**Analog:** `src/fin_prediction/config/settings.py` — Pydantic BaseModel with nested sub-models

**Imports pattern** (settings.py lines 6-13):
```python
from typing import Annotated, Literal, operator
from pydantic import BaseModel, Field
```

**Nested Pydantic models pattern** (settings.py lines 28-44, adapted for blackboard):
```python
class AgentReport(BaseModel):
    """Report from a single analyst agent (D-08)."""
    model_config = {"frozen": True}

    agent_id: str
    direction: Literal["bullish", "bearish", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


class EnsembleResult(BaseModel):
    """Result from the ensemble engine (Phase 5)."""
    recommendation: Literal["strong_sell", "sell", "neutral", "buy", "strong_buy"] = "neutral"
    confidence_score: float = Field(ge=0.0, le=100.0, default=0.0)
    audit_trail: str = ""


class RiskAssessment(BaseModel):
    """Risk metrics for the prediction (Phase 6)."""
    volatility: float = 0.0
    value_at_risk: float = 0.0
    position_size: str = ""


class PredictionBlackboard(BaseModel):
    """Graph state for prediction cycles. Serves as both the LangGraph
    state schema and shared communication bus (hub-and-spoke, D-10)."""
    ticker: str
    market_data_loaded: bool = False

    agent_reports: Annotated[list[AgentReport], operator.add] = Field(
        default_factory=list,
        description="Reports from all analyst agents in this cycle",
    )
    debate_history: Annotated[list[str], operator.add] = Field(
        default_factory=list,
    )
    ensemble_result: EnsembleResult = Field(default_factory=EnsembleResult)
    risk_assessment: RiskAssessment = Field(default_factory=RiskAssessment)
    error: str | None = None
```

**Setting default factory for nested models** (settings.py lines 80-82):
```python
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    ingestion: IngestionSettings = Field(default_factory=IngestionSettings)
```

---

### `src/fin_prediction/orchestration/graph.py` (service, request-response)

**Analog:** `src/fin_prediction/data/ingest/ingestion.py` — top-level orchestrator with try/except error handling

**Module docstring and imports pattern** (ingestion.py lines 1-28):
```python
"""Build and compile the prediction cycle state graph."""
import json
import sqlite3
from datetime import datetime, timezone

import structlog
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from fin_prediction.orchestration.blackboard import PredictionBlackboard
from fin_prediction.orchestration.nodes.ingest import ingest_node
from fin_prediction.orchestration.nodes.analysis import route_to_agents, run_agent, aggregate_agent_results
from fin_prediction.orchestration.nodes.ensemble import ensemble_node
from fin_prediction.orchestration.nodes.risk_check import risk_check_node
from fin_prediction.orchestration.nodes.output import output_node

logger = structlog.get_logger("fin_prediction")
```

**Top-level orchestrator function pattern** (ingestion.py lines 48-67):
```python
def build_prediction_graph() -> StateGraph:
    """Build the flat prediction state graph per D-02."""
    builder = StateGraph(PredictionBlackboard)

    builder.add_node("ingest", ingest_node)
    builder.add_node("run_agent", run_agent)
    builder.add_node("aggregate", aggregate_agent_results)
    builder.add_node("ensemble", ensemble_node)
    builder.add_node("risk_check", risk_check_node)
    builder.add_node("output", output_node)

    builder.add_edge(START, "ingest")
    builder.add_conditional_edges("ingest", route_to_agents, ["run_agent"])
    builder.add_edge("run_agent", "aggregate")
    builder.add_edge("aggregate", "ensemble")
    builder.add_edge("ensemble", "risk_check")
    builder.add_edge("risk_check", "output")
    builder.add_edge("output", END)

    return builder
```

**Invocation with error handling pattern** (ingestion.py lines 82-87 adapt to graph invoke):
```python
def run_prediction_cycle(ticker: str, db_path: str = "checkpoints.db") -> PredictionBlackboard:
    """Execute a prediction cycle for the given ticker."""
    import time
    cycle_id = f"pred-{ticker}-{int(time.time())}"

    try:
        with SqliteSaver.from_conn_string(db_path) as checkpointer:
            builder = build_prediction_graph()
            graph = builder.compile(checkpointer=checkpointer)

            result = graph.invoke(
                PredictionBlackboard(ticker=ticker),
                config={"configurable": {"thread_id": cycle_id}},
            )

        blackboard = PredictionBlackboard(**result)  # DICT → Pydantic (Pitfall 1)
        logger.info("prediction_cycle_complete", ticker=ticker, cycle_id=cycle_id)
        return blackboard

    except Exception:
        logger.error("prediction_cycle_failed", ticker=ticker, cycle_id=cycle_id)
        raise
```

**Async orchestration pattern** (ingestion.py lines 82-87 — use sync invoke for CLI):
```python
    try:
        results = asyncio.run(run_ingestion(settings, ticker_list))
    except Exception as e:
        ...
```
Note: `run_prediction_cycle` is synchronous (sync `invoke()`, not `ainvoke()`) to match the CLI's sync nature (D-11).

---

### `src/fin_prediction/orchestration/registry.py` (utility, event-driven)

**Analog:** `src/fin_prediction/data/ingest/datasource.py` — simple module with Protocol

**Module-level registry pattern:**
```python
"""Agent registry — auto-discovered by the fan-out node (D-15)."""
from collections.abc import Callable

_AGENT_REGISTRY: dict[str, Callable] = {}


def register_agent(agent_id: str, node_fn: Callable) -> None:
    """Register an agent for inclusion in prediction cycles."""
    _AGENT_REGISTRY[agent_id] = node_fn


def get_registered_agents() -> dict[str, Callable]:
    """Return all registered agents for the fan-out node."""
    return dict(_AGENT_REGISTRY)


def clear_agents() -> None:
    """Clear all registered agents (for testing)."""
    _AGENT_REGISTRY.clear()
```

**Data class for typed results** (datasource.py lines 22-38 — FetchResult pattern):
```python
@dataclass
class FetchResult:
    ticker: str
    rows: int
    fetch_start: date | None
    fetch_end: date | None
    fetched_at: datetime
```

---

### `src/fin_prediction/orchestration/persistence.py` (service, CRUD)

**Analog:** `src/fin_prediction/data/storage/repository.py` — async SQLAlchemy repository functions

**Async CRUD pattern** (repository.py lines 27-79):
```python
"""Store final blackboard snapshot to TimescaleDB for audit (ORCH-07)."""
from datetime import datetime, timezone

import structlog
from sqlalchemy import Column, DateTime, Float, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from fin_prediction.data.models.base import Base

logger = structlog.get_logger("fin_prediction")


class PredictionCycleRow(Base):
    """Audit trail row for completed prediction cycles (ORCH-07)."""
    __tablename__ = "prediction_cycles"

    id: Column[int] = Column(Integer, primary_key=True, autoincrement=True)
    ticker: Column[str] = Column(String(10), nullable=False)
    cycle_id: Column[str] = Column(String(64), nullable=False, unique=True)
    blackboard_snapshot: Column[dict] = Column(JSONB, nullable=False)
    created_at: Column[datetime] = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )
```

**Bulk insert with conflict handling** (repository.py lines 48-79 pattern):
```python
async def store_prediction_cycle(
    session: AsyncSession,
    ticker: str,
    cycle_id: str,
    blackboard_snapshot: dict,
) -> int:
    """Store a completed prediction cycle to the audit table."""
    stmt = pg_insert(PredictionCycleRow).values(
        ticker=ticker,
        cycle_id=cycle_id,
        blackboard_snapshot=blackboard_snapshot,
    )
    stmt = stmt.on_conflict_do_nothing(
        index_elements=["cycle_id"],
    )

    await session.execute(stmt)
    await session.commit()

    logger.info("prediction_cycle_stored", ticker=ticker, cycle_id=cycle_id)
    return 1
```

**AsyncSession context manager pattern** (engine.py lines 85-103):
```python
from fin_prediction.data.storage.engine import init_engine, close_engine, get_session

async def store_result(settings, ticker, cycle_id, blackboard_dict):
    await init_engine(settings)
    try:
        async with get_session() as session:
            await store_prediction_cycle(session, ticker, cycle_id, blackboard_dict)
    finally:
        await close_engine()
```

---

### `src/fin_prediction/orchestration/router.py` (service, request-response)

**Analog:** `src/fin_prediction/config/settings.py` for the ModelConfig pattern + `init_chat_model()` from research

**Config model pattern** (settings.py lines 28-44, adapted):
```python
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel


class ModelConfig(BaseModel):
    """Configuration for model routing (ORCH-05)."""
    fast_model: str = "ollama:llama3"
    reasoning_model: str = "ollama:phi3"


class ModelRouter:
    """Routes tasks to configured models based on complexity."""

    def __init__(self, config: ModelConfig):
        self._fast_model = init_chat_model(config.fast_model)
        self._reasoning_model = init_chat_model(config.reasoning_model)

    def get_fast_model(self) -> BaseChatModel:
        return self._fast_model

    def get_reasoning_model(self) -> BaseChatModel:
        return self._reasoning_model
```

---

### `src/fin_prediction/config/settings.py` (modify — config)

**Analog:** Existing file itself. Add `ModelRoutingSettings` as a nested sub-model.

**Pattern to follow** (settings.py lines 47-70 — nested settings model):
```python
class ModelRoutingSettings(BaseModel):
    """Settings for model routing (ORCH-05)."""
    fast_model: str = "ollama:llama3"
    reasoning_model: str = "ollama:phi3"
    enabled: bool = True


class Settings(BaseSettings):
    """Application settings loaded from YAML configuration files."""
    # ... existing fields ...
    model_routing: ModelRoutingSettings = Field(default_factory=ModelRoutingSettings)
```

---

### `src/fin_prediction/orchestration/nodes/ingest.py` (service, CRUD)

**Analog:** `src/fin_prediction/data/ingest/ingestion.py` — `_ingest_single_ticker()` reads data from repository

**LangGraph node function pattern** (ingestion.py lines 129-135, adapted):
```python
"""Ingest node — fetches market data for ticker from TimescaleDB."""

import structlog
from fin_prediction.data.storage.repository import (
    get_latest_date, get_ticker_coverage,
)

logger = structlog.get_logger("fin_prediction")


def ingest_node(state: PredictionBlackboard) -> dict:
    """Ingest node: fetches market data for ticker.

    Reads OHLCV data and indicator data from TimescaleDB using
    existing repository functions and populates the blackboard.

    Args:
        state: Current PredictionBlackboard state (only ticker used).

    Returns:
        Dict with market_data_loaded flag and any context needed
        by downstream agents.
    """
    try:
        ticker = state.ticker
        # Read market data from database via Phase 1 repository functions
        # This node does async DB access — run via asyncio.run() or
        # use async node with AsyncSqliteSaver
        logger.info("ingest_node_start", ticker=ticker)
        return {"market_data_loaded": True}

    except Exception as e:
        logger.error("ingest_node_failed", ticker=state.ticker, error=str(e))
        raise  # D-06: abort propagation
```

---

### `src/fin_prediction/orchestration/nodes/analysis.py` (service, event-driven)

**Analog:** `src/fin_prediction/data/ingest/datasource.py` — Protocol pattern for the interface

**Send API fan-out pattern:**
```python
"""Parallel agent analysis node — dynamic fan-out (D-05)."""
from langgraph.types import Send

from fin_prediction.orchestration.registry import get_registered_agents


def route_to_agents(state: PredictionBlackboard) -> list[Send]:
    """Route to all registered agents in parallel via Send API."""
    agents = get_registered_agents()
    if not agents:
        return [Send("aggregate", {"agent_reports": []})]

    return [
        Send("run_agent", {"ticker": state.ticker, "agent_id": agent_id})
        for agent_id in agents
    ]


def run_agent(state: dict) -> dict:
    """Execute a single agent's analysis (invoked via Send)."""
    agents = get_registered_agents()
    agent_fn = agents[state["agent_id"]]
    report = agent_fn(state["ticker"])
    return {"agent_reports": [report]}
```

---

### `src/fin_prediction/orchestration/nodes/ensemble.py` (service, request-response — stub)

**Analog:** `src/fin_prediction/data/ingest/ingestion.py` lines 218-225 — stub calls in the ingestion pipeline

**Stub node pattern:**
```python
"""Ensemble node stub — Phase 5 implements this fully."""

import structlog

logger = structlog.get_logger("fin_prediction")


def ensemble_node(state: PredictionBlackboard) -> dict:
    """Stub: combine agent reports into ensemble result.

    Phase 5 (Ensemble Engine) replaces this with real logic.
    """
    logger.info("ensemble_node_stub", agent_count=len(state.agent_reports))
    return {
        "ensemble_result": {
            "recommendation": "neutral",
            "confidence_score": 0.0,
            "audit_trail": "Stub: no ensemble logic yet",
        }
    }
```

---

### `src/fin_prediction/orchestration/nodes/risk_check.py` (service, request-response — stub)

**Analog:** Same stub pattern as ensemble.py

**Stub node pattern:**
```python
"""Risk check node stub — Phase 6 implements this fully."""

import structlog

logger = structlog.get_logger("fin_prediction")


def risk_check_node(state: PredictionBlackboard) -> dict:
    """Stub: compute risk metrics for the prediction.

    Phase 6 (Risk Assessment Module) replaces this with real logic.
    """
    logger.info("risk_check_node_stub")
    return {
        "risk_assessment": {
            "volatility": 0.0,
            "value_at_risk": 0.0,
            "position_size": "Stub: no risk logic yet",
        }
    }
```

---

### `src/fin_prediction/orchestration/nodes/output.py` (service, transform)

**Analog:** `src/fin_prediction/cli/quality_cmd.py` — `_generate_quality_report()` transforms DB rows to dicts

**Output serialization pattern:**
```python
"""Output node — serialize blackboard to JSON (D-12)."""
import json

import structlog

logger = structlog.get_logger("fin_prediction")


def output_node(state: PredictionBlackboard) -> dict:
    """Serialize final blackboard state to JSON for stdout output.

    The CLI predict command prints this JSON. This node also
    triggers DB persistence (ORCH-07).
    """
    logger.info("output_node", ticker=state.ticker)
    # Blackboard is serialized at the CLI level (predict_cmd.py)
    # This node just marks completion and triggers persistence
    return {"error": state.error}
```

---

### `pyproject.toml` (modify — config)

**Pattern to follow** (lines 7-22 — add dependencies after existing ones):
```toml
[tool.poetry.dependencies]
# ... existing deps ...
langgraph = "^1.2.5"
langgraph-checkpoint-sqlite = "^3.1.0"
langchain-core = "^1.4.7"
aiosqlite = "^0.20"
```

---

### `tests/test_orchestration.py` (test — no existing analog)

**No existing test files found in the project.** Use the test patterns from RESEARCH.md:

**pytest-asyncio with auto mode** (from pyproject.toml lines 38-41):
```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
timeout = 120
```

**Test structure (from RESEARCH.md):**
```python
"""Tests for the orchestration layer (ORCH-01 through ORCH-07)."""
import pytest
from langgraph.graph import StateGraph, START, END

from fin_prediction.orchestration.blackboard import (
    PredictionBlackboard, AgentReport, EnsembleResult, RiskAssessment,
)
from fin_prediction.orchestration.registry import register_agent, clear_agents, get_registered_agents


class TestBlackboardSchema:
    """ORCH-04: PredictionBlackboard schema validation."""

    def test_valid_agent_report(self):
        report = AgentReport(agent_id="test", direction="bullish", confidence=0.8, reasoning="Test")
        assert report.agent_id == "test"

    def test_invalid_confidence_raises(self):
        with pytest.raises(ValueError):
            AgentReport(agent_id="test", direction="bullish", confidence=1.5, reasoning="Test")


class TestAgentRegistration:
    """ORCH-06: Agent registration and discovery."""

    def setup_method(self):
        clear_agents()

    def test_register_and_discover(self):
        def mock_agent(ticker): ...
        register_agent("test_agent", mock_agent)
        assert "test_agent" in get_registered_agents()


class TestGraphStructure:
    """ORCH-01: State machine executes nodes in correct order."""

    def test_graph_nodes_registered(self):
        builder = StateGraph(PredictionBlackboard)
        from fin_prediction.orchestration.graph import build_prediction_graph
        builder = build_prediction_graph()
        graph = builder.compile()
        nodes = list(graph.nodes.keys())
        assert "ingest" in nodes
        assert "ensemble" in nodes
        assert "output" in nodes


class TestParallelFanOut:
    """ORCH-02: Parallel agent execution via Send API."""

    def test_fanout_creates_sends(self):
        from fin_prediction.orchestration.nodes.analysis import route_to_agents
        clear_agents()
        register_agent("agent_a", lambda t: {})
        register_agent("agent_b", lambda t: {})
        state = PredictionBlackboard(ticker="AAPL")
        sends = route_to_agents(state)
        assert len(sends) == 2
```

---

## Shared Patterns

### Logging / Structlog
**Source:** `src/fin_prediction/logging/config.py` (lines 35-68)
**Apply to:** All orchestration files
```python
import structlog
logger = structlog.get_logger("fin_prediction")
```
Called via `configure_logging()` in `__main__.py` at startup (lines 13-14):
```python
def main() -> None:
    configure_logging()
    app()
```

### Error Handling — CLI commands
**Source:** `src/fin_prediction/cli/ingest_cmd.py` (lines 82-87)
**Apply to:** `predict_cmd.py`, `app.py`
```python
    except Exception as e:
        logger.error("...", error=str(e))
        raise typer.Exit(code=1) from e
```

### Error Handling — Graph nodes (D-06)
**Source:** RESEARCH.md Pattern 3 (lines 310-327)
**Apply to:** All node files
```python
    try:
        # node logic
        return {...}
    except Exception as e:
        logger.error("node_failed", ticker=state.ticker, error=str(e))
        raise  # Propagates → graph.invoke() raises → caught by caller
```

### Module Docstring Convention
**Source:** `src/fin_prediction/cli/ingest_cmd.py` (lines 1-8), `src/fin_prediction/config/settings.py` (lines 1-4)
**Apply to:** All new files
```python
"""Module purpose summary.

Longer description of what this module provides, referencing
relevant design decisions (D-NN) and requirements (ORCH-NN).
"""
```

### CLI Command Registration Pattern
**Source:** `src/fin_prediction/cli/app.py` (lines 30-41)
**Apply to:** `app.py` modification
```python
def _add_commands() -> None:
    from fin_prediction.cli.ingest_cmd import ingest_cmd
    app.command(name="ingest")(ingest_cmd)
```

### Structlog Logger Binding
**Source:** `src/fin_prediction/data/ingest/ingestion.py` (line 157)
**Apply to:** Node files that need per-call context
```python
    log = structlog.get_logger("fin_prediction").bind(ticker=ticker)
```

### try/finally Cleanup Pattern
**Source:** `src/fin_prediction/data/ingest/ingestion.py` (lines 93-109)
**Apply to:** `persistence.py`, `graph.py`
```python
    await db_engine.init_engine(settings)
    try:
        # ... work ...
    finally:
        await db_engine.close_engine()
```

### Exception Domain Hierarchy
**Source:** `src/fin_prediction/exceptions.py` (lines 1-21)
**Apply to:** `router.py` if custom errors needed
```python
class FinPredictionError(Exception): ...
class ConfigurationError(FinPredictionError): ...
class DatabaseError(FinPredictionError): ...
```

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `tests/test_orchestration.py` | test | — | No existing test files in the codebase. Use patterns from RESEARCH.md and standard pytest-asyncio. |

## Metadata

**Analog search scope:** `C:\Users\sarat\src\fin_prediction\` — full codebase
**Files scanned:** 20 (all `.py` files in the project)
**Pattern extraction date:** 2026-06-13

### Key Pattern Summary

| Pattern | Used In | Analog Source |
|---------|---------|---------------|
| Typer CLI command with `structlog` + try/except + `typer.Exit` | `predict_cmd.py` | `ingest_cmd.py` lines 26-87 |
| CLI command registration via `_add_commands()` | `app.py` (mod) | `app.py` lines 30-41 |
| Pydantic BaseModel with nested sub-models + `Field(default_factory=...)` | `blackboard.py` | `settings.py` lines 28-82 |
| Async CRUD with `AsyncSession` + `pg_insert` + `on_conflict_do_nothing` | `persistence.py` | `repository.py` lines 27-79 |
| LangGraph StateGraph builder with 5 flat nodes + edges | `graph.py` | RESEARCH.md Pattern 1 |
| Send API dynamic fan-out from agent registry | `analysis.py` | RESEARCH.md Pattern 2 |
| `init_chat_model()` model initialization | `router.py` | RESEARCH.md Pattern 4 |
| Top-level orchestration with try/except abort semantics | `graph.py` | `ingestion.py` lines 48-126 |
| Stub functions returning placeholder dicts | `ensemble.py`, `risk_check.py` | `ingestion.py` lines 218-225 |
| Agent registry (module-level dict pattern) | `registry.py` | RESEARCH.md Example 3 |
| LangGraph node signature `(state) -> dict` | all node files | RESEARCH.md Pattern 1 |
| Module-level engine singleton + async context manager | `persistence.py` | `engine.py` lines 31-103 |
