# Phase 2: Orchestration Foundation - Research

**Researched:** 2026-06-13
**Domain:** LangGraph multi-agent orchestration, state machine, blackboard pattern, model routing
**Confidence:** HIGH

## Summary

Phase 2 builds the orchestration layer that coordinates multi-agent prediction cycles using LangGraph v1.2.5. The architecture is a single flat state machine with five sequential nodes (ingest → parallel_agent_analysis → ensemble → risk_check → output), where the analysis node uses LangGraph's Send API for dynamic parallel agent fan-out. The PredictionBlackboard (a Pydantic BaseModel) serves as LangGraph's graph state, enabling typed shared-state communication between agents. Model routing (ORCH-05) is implemented via a lightweight custom ModelRouter class using LangChain Core's `init_chat_model()`, configured through the existing Pydantic-settings YAML pattern.

**Key architectural insight:** LangGraph v1.2.5 with the Send API and SqliteSaver provides exactly the right primitives for the fan-out/fan-in pattern described in D-02/D-05. The error handler API (`add_node(..., error_handler=fn)`) supports Saga-style compensation, but D-06 specifies abort-on-failure — so the error handler should simply re-raise or let the exception propagate, and the calling code catches at the `graph.invoke()` level.

**Primary recommendation:** Use LangGraph 1.2.5 with Pydantic BaseModel as state_schema, SqliteSaver (sync) for checkpointing during development, dynamic fan-out via Send API for parallel agents, and a custom ModelRouter using `langchain_core.chat_models.init_chat_model()` with YAML config.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| ORCH-01 | State machine with phases: data ingestion, parallel agent analysis, ensemble, risk check, output | LangGraph StateGraph with 5 named nodes connected via edges. Checkpointing enables pause/resume between phases. |
| ORCH-02 | Run independent analyst agents in parallel | Send API in `add_conditional_edges` fan-out: one Send per registered agent. All run in a single superstep. |
| ORCH-03 | Hub-and-spoke via shared blackboard, not peer-to-peer | Blackboard is the LangGraph state (Pydantic BaseModel passed to StateGraph). Agents read/write to it; no direct agent-to-agent communication. |
| ORCH-04 | Typed PredictionBlackboard schema (Pydantic) with AgentReport, EnsembleResult, RiskAssessment | Pydantic BaseModel with nested sub-models. LangGraph supports Pydantic state_schema since v0.5+. Output is dict, easily convertible back via `BlackboardModel(**result)`. |
| ORCH-05 | ModelRouter routing deterministic tasks to fast LLMs, reasoning to deep LLMs | Custom router using `init_chat_model("provider:model")` from langchain-core. Configured via YAML settings (matching existing `config/settings.py` pattern). See Standard Stack. |
| ORCH-06 | Abstract Agent base class with `analyze(context) -> Signal` interface | LangGraph node signature `(state: BlackboardState) -> dict`. Agents are discovered via a registered list (dict of name → callable). Interface defined by what they read from and write to the blackboard. |
| ORCH-07 | Persist completed cycle state (blackboard, agent reports, final prediction) to database | Two-layer strategy: (1) SqliteSaver for runtime checkpointing (thread-scoped, automatic), (2) custom store of final blackboard snapshot to TimescaleDB via SQLAlchemy for audit/reproducibility. |
</phase_requirements>

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Prediction cycle execution | Graph Engine | — | LangGraph StateGraph owns the orchestration flow; no secondary tier needed |
| Data ingestion node | API/Backend | Database | Reads market data from TimescaleDB via repository functions (Phase 1) |
| Parallel agent execution | Graph Engine | — | LangGraph Send API dispatches and coordinates parallel agents within the graph |
| Agent registration/discovery | Graph Engine | — | Agents registered via a dict; LangGraph fan-out node iterates over them |
| Blackboard state management | Graph Engine | — | Blackboard is the LangGraph state schema; LangGraph manages merging/reducers |
| Model routing | API/Backend | — | Configurable routing logic lives in a standalone ModelRouter class |
| Cycle persistence (checkpoint) | Graph Engine | — | SqliteSaver attached at compile time; LangGraph handles save/restore |
| Cycle audit trail (ORCH-07) | Database | — | Final blackboard snapshot stored to TimescaleDB via SQLAlchemy for queryable audit |

## User Constraints (from CONTEXT.md)

### Locked Decisions

#### LangGraph Architecture
- **D-01:** LangGraph is the orchestration framework — locked decision from ROADMAP.md
- **D-02:** Single flat graph with nodes: ingest, parallel_agent_analysis, ensemble, risk_check, output
- **D-03:** LangGraph built-in checkpointing for runtime state persistence using SqliteSaver
- **D-04:** Agents are implemented as LangGraph nodes directly (not standalone objects called by LangGraph)
- **D-05:** Parallel agent analysis uses dynamic fan-out — agents auto-discovered from a registered agent list, not wired as individual nodes
- **D-06:** Graph-level try/except error handling — any node failure aborts the entire cycle with error state

#### PredictionBlackboard Schema
- **D-07:** Typed Pydantic sub-models for each section: AgentReport, EnsembleResult, RiskAssessment
- **D-08:** AgentReport contains: agent_id, signal direction (bullish/bearish/neutral), confidence (0.0-1.0), reasoning text — no raw indicator values (those stay in the DB)
- **D-09:** Debate history stored as a list within the Blackboard (no dedicated DebateRound sub-model in V1)
- **D-10:** Blackboard serves as LangGraph's graph state (State subclass/dict)

#### Trigger Mechanism
- **D-11:** CLI command extending the existing Typer app: `fin-prediction predict AAPL` — single ticker per invocation
- **D-12:** Output is machine-readable JSON to stdout (not Rich formatted table)
- **D-13:** No automated scheduler in V1 — external cron or scheduler can call the CLI

#### Agent Interface
- **D-14:** Agent interface defined by LangGraph node signature: receives typed Blackboard state, returns updated Blackboard
- **D-15:** New agent types registered via a list/module that the fan-out node discovers — no graph changes needed

### the agent's Discretion
- Model routing details (how ModelRouter classifies tasks as deterministic vs reasoning)
- Persistence model for completed cycles (ORCH-07) beyond LangGraph checkpointing
- Parallel execution concurrency limits for the dynamic fan-out node
- Specific Pydantic field schemas for AgentReport, EnsembleResult, RiskAssessment sub-models
- Debate history data structure within the Blackboard

### Deferred Ideas (OUT OF SCOPE)
None.

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `langgraph` | ^1.2.5 | Orchestration state machine | Locked by D-01. Native support for Pydantic state, Send API for dynamic fan-out, SqliteSaver checkpointing, node-level error handlers. [ASSUMED] |
| `langgraph-checkpoint-sqlite` | ^3.1.0 | Persistence backend for graph state | LangGraph's official SQLite checkpoint saver. Needed for D-03. [ASSUMED] |
| `langchain-core` | ^1.4.7 | Chat model abstractions and init_chat_model() | Required to implement ModelRouter (ORCH-05). Provides the standard `BaseChatModel` interface. [ASSUMED] |
| `aiosqlite` | ^0.20 | Async SQLite driver | Required by langgraph-checkpoint-sqlite for async checkpointing. [ASSUMED] |

### Supporting (the agent's Discretion items)
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `pydantic` | ^2.13 (already in pyproject.toml) | Blackboard schema, config models | Already a project dependency. Used for PredictionBlackboard and its sub-models. |
| `structlog` | (existing) | Structured logging from graph nodes | Already a project dependency. Log prediction cycle events. |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| LangGraph Send API | Prefect / Temporal for agent orchestration | LangGraph is locked decision (D-01). Alternatives would add external infrastructure dependencies (worker pools, servers) unsuitable for a CLI tool. |
| SqliteSaver | PostgresSaver (TimescaleDB-backed) | SqliteSaver is simpler for development and matches D-03. PostgresSaver could be adopted later for production multi-threaded use. |
| Custom ModelRouter | LiteLLM proxy, OpenRouter API | Custom router keeps the system self-contained (no external proxy service) and matches the existing YAML config pattern. LiteLLM/OpenRouter can be added later as routing backends. |

**Installation:**
```bash
poetry add langgraph@^1.2.5 langgraph-checkpoint-sqlite@^3.1.0 langchain-core@^1.4.7 aiosqlite@^0.20
```

**Version verification:**
```bash
pip index versions langgraph        # → 1.2.5 (2026-06-12)
pip index versions langgraph-checkpoint-sqlite  # → 3.1.0 (2026-05-12)
pip index versions langchain-core   # → 1.4.7 (2026-06-12)
pip index versions aiosqlite       # → 0.20.0 (2025-12-23)
```

All four packages exist on PyPI and come from the `langchain-ai` GitHub organization (verified via `package-legitimacy` check — verdict SUS due to freshness/download stats, not due to any security signals).

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| `langgraph` | PyPI | ~1.5h (v1.2.5) | 13M+ (checkpoint sub-package) | github.com/langchain-ai/langgraph | SUS | Flagged — too-new (fresh release), legitimate ecosystem |
| `langgraph-checkpoint-sqlite` | PyPI | ~1mo (v3.1.0) | 13M+ lifetime | github.com/langchain-ai/langgraph | SUS | Flagged — unknown downloads, legitimate ecosystem |
| `langchain-core` | PyPI | ~1.5h (v1.4.7) | Major ecosystem pkg | github.com/langchain-ai/langchain | SUS | Flagged — too-new, legitimate ecosystem |
| `aiosqlite` | PyPI | ~6mo (v0.20.0) | Well-known | N/A in check | SUS | Flagged — no-repo in scan, legitimate well-known |

**Packages removed due to [SLOP] verdict:** None
**Packages flagged as suspicious [SUS]:** langgraph, langgraph-checkpoint-sqlite, langchain-core, aiosqlite — all are legitimate ecosystem packages from the `langchain-ai` GitHub org (verified via repoUrl and 13M+ download metrics on the checkpoint sub-package). The SUS verdict is due to freshness (v1.2.5 published hours ago) and PyPI download stats not being available to the scanner. **Planner must add `checkpoint:human-verify` gate before install.**

*All packages discovered via WebSearch and verified by pip index (ecosystem registry) — tagged `[ASSUMED]` pending user confirmation.*

## Architecture Patterns

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        CLI (fin-prediction predict AAPL)             │
│  ┌──────────┐                                                      │
│  │  Typer   │ ──→ parse ticker, create config, invoke graph         │
│  │  App     │                                                      │
│  └──────────┘                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     LangGraph StateGraph (PredictionBlackboard)      │
│                                                                      │
│  ┌──────────┐   ┌──────────────────┐   ┌────────┐   ┌───────────┐   │
│  │  ingest  │──→│parallel_agent_   │──→│ensemble│──→│risk_check │   │
│  │          │   │analysis          │   │        │   │           │──→│──→ output
│  └──────────┘   └──────────────────┘   └────────┘   └───────────┘   │
│                       │                                              │
│                       │ Send() fan-out                               │
│                       ▼                                              │
│             ┌─────────────────┐                                      │
│             │ Agent Registry  │ (dict: name → callable)              │
│             │ ┌─────────────┐ │                                      │
│             │ │tech_analyst │ │  ← Phase 3 registers here            │
│             │ │sentiment_   │ │  ← Phase 4 registers here            │
│             │ │  analyst    │ │                                      │
│             │ └─────────────┘ │                                      │
│             └─────────────────┘                                      │
│                                                                      │
│  Checkpointer: SqliteSaver (saves state at every superstep)          │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
                    ┌────────────────────────────┐
                    │  Persistence (ORCH-07)      │
                    │  ┌──────────────────┐      │
                    │  │ SqliteSaver      │  ← checkpoint file          │
                    │  │ (checkpoints.db) │      │
                    │  └──────────────────┘      │
                    │  ┌──────────────────┐      │
                    │  │ TimescaleDB      │  ← final blackboard snapshot │
                    │  │ (audit table)    │      │
                    │  └──────────────────┘      │
                    └────────────────────────────┘
```

**Data flow:** CLI parses ticker → creates initial Blackboard state → `graph.invoke()` starts → ingest node reads OHLCV/indicators from TimescaleDB via repository → parallel_agent_analysis fans out to all registered agents via Send API → each agent writes AgentReport to blackboard → ensemble node combines reports → risk_check computes VaR/volatility → output node serializes result to JSON stdout → final blackboard snapshot persisted to TimescaleDB for audit.

### Recommended Project Structure
```
src/fin_prediction/
├── cli/
│   ├── app.py              # Existing Typer app — add predict_cmd.py import
│   └── predict_cmd.py      # NEW: `predict` command handler
├── config/
│   ├── settings.py         # Existing — add ModelRoutingSettings
│   └── ...
├── orchestration/          # NEW: orchestration package
│   ├── __init__.py
│   ├── graph.py            # StateGraph builder, compile with checkpointer
│   ├── blackboard.py       # PredictionBlackboard, AgentReport, EnsembleResult, RiskAssessment Pydantic models
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── ingest.py       # Ingest node — fetches market data for ticker
│   │   ├── analysis.py     # Parallel agent analysis node (fan-out router + aggregator)
│   │   ├── ensemble.py     # Ensemble node — combines agent reports (Phase 5 stub)
│   │   ├── risk_check.py   # Risk assessment node (Phase 6 stub)
│   │   └── output.py       # Output node — serialize blackboard to JSON
│   ├── registry.py         # Agent registry: dict of name → callable
│   ├── router.py           # ModelRouter: classifies tasks, returns configured LLM
│   └── persistence.py      # NEW: ORCH-07 persistence — store final blackboard to TimescaleDB
├── data/
│   ├── storage/
│   │   └── repository.py   # Existing — ingest node reads market data via these
│   └── models/
│       ├── ohlcv.py
│       ├── indicators.py
│       └── base.py
│   ...
```

### Pattern 1: Flat StateGraph with Pydantic State Schema
**What:** Define the PredictionBlackboard as a Pydantic BaseModel and use it as LangGraph's state_schema. Each node receives the typed blackboard and returns dict updates.
**Source:** [CITED: docs.langchain.com/oss/python/langgraph/use-graph-api — Pydantic Models section]
**When to use:** Always — this is the fundamental pattern for this phase.
**Example:**
```python
from pydantic import BaseModel
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from typing import Annotated, operator

class AgentReport(BaseModel):
    agent_id: str
    direction: str  # "bullish" | "bearish" | "neutral"
    confidence: float  # 0.0 - 1.0
    reasoning: str

class PredictionBlackboard(BaseModel):
    ticker: str
    agent_reports: Annotated[list[AgentReport], operator.add] = []  # reducer: append
    ensemble_result: str = ""
    risk_score: float = 0.0
    error: str | None = None

def ingest_node(state: PredictionBlackboard) -> dict:
    # Read market data from repository, return state updates
    return {"ticker": state.ticker}

def analysis_node(state: PredictionBlackboard) -> dict:
    # Fan-out to agents (see Pattern 2)
    pass

# Build graph
builder = StateGraph(PredictionBlackboard)
builder.add_node("ingest", ingest_node)
builder.add_node("parallel_agent_analysis", analysis_node)
# ... add remaining nodes and edges

# Compile with checkpointing
with SqliteSaver.from_conn_string("checkpoints.db") as checkpointer:
    graph = builder.compile(checkpointer=checkpointer)
    result = graph.invoke(
        PredictionBlackboard(ticker="AAPL"),
        config={"configurable": {"thread_id": "pred-cycle-001"}}
    )
```

### Pattern 2: Dynamic Fan-Out with Send API
**What:** Use LangGraph's Send API to dispatch parallel agent analyses. A routing function creates one Send per registered agent, which LangGraph executes in a single superstep.
**Source:** [CITED: docs.langchain.com/oss/python/langgraph/use-graph-api — Map-Reduce and the Send API]
**When to use:** Parallel_agent_analysis node — D-05 mandates dynamic fan-out from a registered agent list.
**Example:**
```python
from langgraph.types import Send
from langgraph.graph import StateGraph, START, END

# Agent registry: populated by downstream phases
AGENT_REGISTRY: dict[str, callable] = {}

class AnalysisState(BaseModel):
    ticker: str
    agent_reports: Annotated[list[AgentReport], operator.add] = []

def route_to_agents(state: AnalysisState) -> list[Send]:
    """Create one Send per registered agent — all run in parallel."""
    return [
        Send("run_agent", {"ticker": state.ticker, "agent_id": agent_id})
        for agent_id in AGENT_REGISTRY
    ]

def run_agent(state: dict) -> dict:
    """Execute a single agent. Each Send gets its own state copy."""
    agent_id = state["agent_id"]
    agent_fn = AGENT_REGISTRY[agent_id]
    report = agent_fn(state["ticker"])
    return {"agent_reports": [report]}

# Wire up: route_to_agents is a conditional edge returning Sends
builder = StateGraph(AnalysisState)
builder.add_node("run_agent", run_agent)
builder.add_conditional_edges("ingest", route_to_agents, ["run_agent"])
builder.add_edge("run_agent", "ensemble")  # fan-in: waits for all branches
```

### Pattern 3: Graph-Level Error Handling (D-06)
**What:** D-06 specifies abort-on-failure. Do NOT attach per-node error handlers for recovery. Instead, let exceptions propagate and catch at the invoke() level. Set the error field on the blackboard for inspection.
**Source:** [CITED: docs.langchain.com/oss/python/langgraph/fault-tolerance — Exception handling]
**When to use:** All nodes. Simple try/except inside nodes propagates to the graph, which raises at invoke().
**Example:**
```python
import structlog

logger = structlog.get_logger("fin_prediction")

def ingest_node(state: PredictionBlackboard) -> dict:
    try:
        data = fetch_market_data(state.ticker)
        return {"market_data_loaded": True}
    except Exception as e:
        logger.error("ingest_failed", ticker=state.ticker, error=str(e))
        raise  # Propagates → graph.invoke() raises → caught by caller

# Caller handles the error:
try:
    result = graph.invoke(
        PredictionBlackboard(ticker="AAPL"),
        config={"configurable": {"thread_id": "pred-001"}}
    )
except Exception as e:
    logger.error("prediction_cycle_failed", ticker="AAPL", error=str(e))
    # Output error JSON to stdout per D-12
    print(json.dumps({"error": str(e), "ticker": "AAPL"}))
```

### Pattern 4: ModelRouter (ORCH-05 — the agent's Discretion)
**What:** A lightweight router that classifies tasks by type (deterministic computation vs. reasoning/LLM) and returns the appropriate configured LLM. Configuration lives in YAML, loaded via Pydantic settings.
**Source:** [CITED: docs.langchain.com/oss/python/langchain/models — init_chat_model for model initialization]
**When to use:** Any node that needs LLM access (agents, ensemble, risk check). Downstream phases design their own usage.
**Example:**
```python
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel

class ModelConfig(BaseModel):
    fast_model: str = "openai:gpt-4o-mini"    # For deterministic/simple tasks
    reasoning_model: str = "openai:o3"         # For complex reasoning tasks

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

### Anti-Patterns to Avoid
- **Mutating state in-place:** Nodes must return dict updates, not mutate the Pydantic model. LangGraph applies reducers and serializes state at superstep boundaries — in-place mutation is lost.
- **Agents as classes instead of functions:** D-04 specifies agents are LangGraph nodes (functions), not standalone objects called by LangGraph. Keep agents as callables that receive state and return dict.
- **Subgraphs for agent fan-out:** D-02 specifies a single flat graph. Don't use subgraphs for individual agents — use Send API within the flat graph.
- **Custom serialization for checkpointing:** SqliteSaver handles serialization via JsonPlusSerializerCompat. Don't override it unless you need custom encryption.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| State machine with persistence | Custom state machine with manual save/restore | LangGraph StateGraph + SqliteSaver | LangGraph handles superstep boundaries, reducer merging, checkpoint recovery, and time-travel debugging. Hand-rolling would miss edge cases in resume-after-failure, parallel state merging, and checkpoint versioning. |
| Parallel task dispatch | threading.Thread / asyncio.gather with manual result merging | LangGraph Send API | Send API integrates with graph superstep semantics — the graph waits for all branches before fan-in, handles partial failures, and persists checkpoint writes for completed branches. Manual dispatch has none of this. |
| LLM provider abstraction | Custom HTTP clients per provider | LangChain Core `init_chat_model()` + provider packages | `init_chat_model()` standardizes tool calling, structured output, token counting, and streaming across 20+ providers. A hand-rolled abstraction would need to reimplement all of this. |
| Serialization for checkpointing | Custom JSON serialization with type coercions | SqliteSaver's built-in JsonPlusSerializerCompat | Hand-rolled serialization breaks on Pydantic v2 models, enums, datetimes, and nested structures. The built-in serializer handles these correctly. |

**Key insight:** LangGraph version 1.2+ is a mature framework (v1.0.0 released Oct 2025, now at v1.2.5 with 34K+ GitHub stars). The Send API, SqliteSaver, Pydantic state support, and error handler APIs are all production-tested. Building any of these from scratch would introduce subtle concurrency, serialization, and state-merging bugs.

## Common Pitfalls

### Pitfall 1: Pydantic State Output is a Dict, Not a Pydantic Instance
**What goes wrong:** After `graph.invoke()`, the result is a plain dict, not a `PredictionBlackboard` instance. Code that expects attribute access (`result.agent_reports`) crashes with `KeyError`.
**Why it happens:** LangGraph's current serialization behavior returns dict outputs even when using Pydantic state schemas. This is documented behavior.
**How to avoid:** Convert the output dict back to Pydantic: `blackboard = PredictionBlackboard(**result)`. Write a helper function `run_prediction_cycle(...) -> PredictionBlackboard` that wraps invoke() and does the conversion.
**Warning signs:** `AttributeError` or unexpected `dict` type on graph output.

### Pitfall 2: Reducer-Free Fields Get Overwritten in Parallel Branches
**What goes wrong:** When multiple Send branches return updates for the same state key without a reducer, only the last branch's value is kept — other branches' data is silently lost.
**Why it happens:** The default reducer is "overwrite". Parallel branches writing to the same key without a list-reducer collide.
**How to avoid:** Use `Annotated[list[T], operator.add]` for any field that parallel branches write to (`agent_reports`, `debate_history`). For single-writer fields (like each agent's private state), each Send gets its own state copy — no reducer needed.
**Warning signs:** Missing agent reports in the final blackboard despite agents completing successfully.

### Pitfall 3: SqliteSaver thread_id Collisions
**What goes wrong:** Two prediction cycles with the same thread_id resume each other's state instead of starting fresh.
**Why it happens:** SqliteSaver keys checkpoints by thread_id. Reusing the same thread_id across independent predictions causes state leakage.
**How to avoid:** Generate unique thread_ids per prediction cycle (e.g., `f"pred-{ticker}-{datetime.now().isoformat()}"` or a UUID). Document that thread_id is the lookup key for resuming a specific cycle.
**Warning signs:** A new prediction cycle unexpectedly continues a previous cycle's state.

### Pitfall 4: Mixing Sync and Async in LangGraph
**What goes wrong:** `SqliteSaver` is synchronous. `AsyncSqliteSaver` requires `aiosqlite`. Using the wrong saver with `ainvoke()` raises errors or blocks the event loop.
**Why it happens:** The two savers have different APIs but similar names.
**How to avoid:** Decide upfront: use `SqliteSaver` with sync `invoke()` for simplicity (recommended for Phase 2 since the CLI is sync-based). Use `AsyncSqliteSaver` with `ainvoke()` only if async is needed.
**Warning signs:** `RuntimeError: This event loop is already running` or `TypeError` from sync/async mismatch.

### Pitfall 5: LangGraph Pydantic State Caching Non-Determinism
**What goes wrong:** If CachePolicy is used, Pydantic model instances produce non-deterministic cache keys due to memory-address-based internal metadata.
**Why it happens:** Python's pickle serialization of Pydantic models includes non-deterministic internal references.
**How to avoid:** This phase does not use CachePolicy. If caching is needed later, pass state as dicts or use `model_dump(mode='python')` for deterministic serialization. For now, skip caching entirely.
**Warning signs:** Cache misses despite identical state values.

## Code Examples

### Example 1: PredictionCycle Runner — Full Graph Invocation
```python
# src/fin_prediction/orchestration/graph.py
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
from fin_prediction.orchestration.nodes.analysis import (
    route_to_agents,
    run_agent,
    aggregate_agent_results,
)
from fin_prediction.orchestration.nodes.ensemble import ensemble_node
from fin_prediction.orchestration.nodes.risk_check import risk_check_node
from fin_prediction.orchestration.nodes.output import output_node

logger = structlog.get_logger("fin_prediction")


def build_prediction_graph() -> StateGraph:
    """Build the flat prediction state graph per D-02."""
    builder = StateGraph(PredictionBlackboard)

    # Register nodes
    builder.add_node("ingest", ingest_node)
    builder.add_node("run_agent", run_agent)
    builder.add_node("aggregate", aggregate_agent_results)
    builder.add_node("ensemble", ensemble_node)
    builder.add_node("risk_check", risk_check_node)
    builder.add_node("output", output_node)

    # Wire edges per D-02 flow
    builder.add_edge(START, "ingest")
    builder.add_conditional_edges("ingest", route_to_agents, ["run_agent"])
    builder.add_edge("run_agent", "aggregate")
    builder.add_edge("aggregate", "ensemble")
    builder.add_edge("ensemble", "risk_check")
    builder.add_edge("risk_check", "output")
    builder.add_edge("output", END)

    return builder


def run_prediction_cycle(ticker: str, db_path: str = "checkpoints.db") -> PredictionBlackboard:
    """Execute a prediction cycle for the given ticker.
    
    Args:
        ticker: Stock ticker symbol (e.g., "AAPL").
        db_path: Path to SQLite checkpoint database.
    
    Returns:
        PredictionBlackboard with full cycle results.
    
    Raises:
        Exception: If any node fails (per D-06 abort semantics).
    """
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
        
        blackboard = PredictionBlackboard(**result)
        logger.info("prediction_cycle_complete", ticker=ticker, cycle_id=cycle_id)
        return blackboard
    
    except Exception:
        logger.error("prediction_cycle_failed", ticker=ticker, cycle_id=cycle_id)
        raise
```
Source: [CITED: docs.langchain.com/oss/python/langgraph/use-graph-api — patterns synthesized from Pydantic State, Send API, and SqliteSaver documentation]

### Example 2: PredictionBlackboard Schema
```python
# src/fin_prediction/orchestration/blackboard.py
"""PredictionBlackboard: shared graph state for prediction cycles."""
from typing import Annotated, Literal, operator
from pydantic import BaseModel, Field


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
    """Graph state for prediction cycles.
    
    Serves as both the LangGraph state schema and the shared
    communication bus between nodes (hub-and-spoke, D-10).
    """
    ticker: str
    market_data_loaded: bool = False
    
    # Agent reports collected via fan-out
    agent_reports: Annotated[list[AgentReport], operator.add] = Field(
        default_factory=list,
        description="Reports from all analyst agents in this cycle",
    )
    
    # Debate history (V1: simple list, D-09)
    debate_history: Annotated[list[str], operator.add] = Field(
        default_factory=list,
    )
    
    # Downstream results
    ensemble_result: EnsembleResult = Field(default_factory=EnsembleResult)
    risk_assessment: RiskAssessment = Field(default_factory=RiskAssessment)
    
    # Error handling
    error: str | None = None
```
Source: [CITED: docs.langchain.com/oss/python/langgraph/use-graph-api — Pydantic Models section patterns]

### Example 3: Agent Registry and Fan-Out
```python
# src/fin_prediction/orchestration/registry.py
"""Agent registry — auto-discovered by the fan-out node (D-15)."""
from collections.abc import Callable

# Agent registry: agent_id → node function
# Populated by downstream phases via register_agent()
_AGENT_REGISTRY: dict[str, Callable] = {}


def register_agent(agent_id: str, node_fn: Callable) -> None:
    """Register an agent for inclusion in prediction cycles.
    
    Args:
        agent_id: Unique identifier (e.g., "technical_analyst").
        node_fn: Callable matching LangGraph node signature.
    """
    _AGENT_REGISTRY[agent_id] = node_fn


def get_registered_agents() -> dict[str, Callable]:
    """Return all registered agents for the fan-out node."""
    return dict(_AGENT_REGISTRY)


def clear_agents() -> None:
    """Clear all registered agents (for testing)."""
    _AGENT_REGISTRY.clear()


# src/fin_prediction/orchestration/nodes/analysis.py
"""Parallel agent analysis node — dynamic fan-out (D-05)."""
from langgraph.types import Send


def route_to_agents(state: PredictionBlackboard) -> list[Send]:
    """Route to all registered agents in parallel via Send API.
    
    Each Send carries only the fields the agent needs.
    Agent writes back to agent_reports via the add reducer.
    """
    from fin_prediction.orchestration.registry import get_registered_agents
    
    agents = get_registered_agents()
    if not agents:
        return [Send("aggregate", {"agent_reports": []})]
    
    return [
        Send("run_agent", {"ticker": state.ticker, "agent_id": agent_id})
        for agent_id in agents
    ]


def run_agent(state: dict) -> dict:
    """Execute a single agent's analysis (invoked via Send)."""
    from fin_prediction.orchestration.registry import get_registered_agents
    
    agents = get_registered_agents()
    agent_fn = agents[state["agent_id"]]
    
    # Agent receives ticker, returns AgentReport
    report = agent_fn(state["ticker"])
    return {"agent_reports": [report]}
```
Source: [CITED: docs.langchain.com/oss/python/langgraph/use-graph-api — Send API section]

### Example 4: CLI Predict Command
```python
# src/fin_prediction/cli/predict_cmd.py
"""`fin-prediction predict <ticker>` CLI command (D-11)."""
import json
import typer
import structlog

from fin_prediction.orchestration.graph import run_prediction_cycle

logger = structlog.get_logger("fin_prediction")


def predict_cmd(
    ticker: str = typer.Argument(..., help="Stock ticker symbol (e.g., AAPL)"),
    db_path: str = typer.Option("checkpoints.db", "--db-path", help="Checkpoint database path"),
) -> None:
    """Run a full prediction cycle for a ticker.
    
    Outputs machine-readable JSON to stdout per D-12.
    """
    try:
        blackboard = run_prediction_cycle(ticker=ticker, db_path=db_path)
        # Serialize to JSON (Pydantic model_dump_json handles nested models)
        output = blackboard.model_dump_json(indent=2)
        print(output)
    
    except Exception as e:
        logger.error("predict_command_failed", ticker=ticker, error=str(e))
        error_output = json.dumps({"error": str(e), "ticker": ticker})
        print(error_output)
        raise typer.Exit(code=1)


# Register in app.py _add_commands():
# from fin_prediction.cli.predict_cmd import predict_cmd
# app.command(name="predict")(predict_cmd)
```
Source: [CITED: Existing project pattern from src/fin_prediction/cli/app.py and ingest_cmd.py]

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| LangGraph v0.x (TypedDict-only state) | LangGraph v1.x (Pydantic BaseModel state, Send API, error handlers) | v1.0.0 (Oct 2025) | Pydantic state schemas are now officially supported (with caveats). Send API stable. Node-level error handlers added in v1.2. |
| LangGraph v0.x (subgraphs for multi-agent) | LangGraph v1.x (Send API for dynamic fan-out) | v0.5+ | Send API is the standard pattern for map-reduce/fan-out. Subgraphs now recommended only when child/parent have DIFFERENT state schemas. |
| SQLite as separate dependency | `langgraph-checkpoint-sqlite` as standalone package | v2.0.0 (Oct 2024) | Checkpoint saver split into own package. v3.x requires `aiosqlite>=0.20`. |

**Deprecated/outdated:**
- `langgraph.checkpoint.sqlite.SqliteSaver` direct constructor: Use `SqliteSaver.from_conn_string()` instead (handles setup/teardown).
- `langchain` full package: Use `langchain-core` for minimal dependencies (chat model abstractions). Provider packages (`langchain-openai`, `langchain-anthropic`) are separate.
- `LLMRouterChain`: [CITED: deprecation notice in langchain source — deprecated since 0.2.12, removed in 2.0.0]. Use `init_chat_model()` with `configurable_fields` instead.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | LangGraph v1.2.5 is stable and appropriate for production use | Standard Stack | Low — 34K stars, v1.0.0 shipped Oct 2025, latest release Jun 2026. Regular releases indicate active maintenance. |
| A2 | `langgraph-checkpoint-sqlite` v3.1.0 works with langgraph v1.2.5 | Standard Stack | Low — same GitHub repo, coordinated releases, documented dependency constraint `langgraph-checkpoint >=4.1.0,<5.0.0`. |
| A3 | `aiosqlite` v0.20 is the correct async SQLite driver for AsyncSqliteSaver | Standard Stack | Low — documented dependency of langgraph-checkpoint-sqlite v3.x. |
| A4 | Pydantic BaseModel as state_schema returns dict output (not Pydantic instance) | Standard Stack | Medium — [CITED: official docs confirm this]. A version change could alter this behavior. |
| A5 | `init_chat_model()` is the correct API for LLM initialization in langchain-core | Code Examples | Low — [CITED: official docs show this]. Stable API across langchain-core versions. |
| A6 | Thread_id format `pred-{ticker}-{timestamp}` is a valid uniqueness strategy | Code Examples | Low — thread_id is an arbitrary string. Any unique format works. Risk is collision if timestamp granularity is too coarse, mitigated by using `time.time()`. |
| A7 | All four packages are legitimate and not slopsquatted | Package Audit | Low — verified on PyPI, linked to github.com/langchain-ai organization, well-known in the AI/ML ecosystem. |

**If this table is empty:** N/A — assumptions are documented above for user confirmation.

## Open Questions

1. **How should the output node serialize the blackboard to JSON?**
   - What we know: D-12 says machine-readable JSON to stdout. `Pydantic.model_dump_json()` handles nested models.
   - What's unclear: Should the JSON be minified (one line for pipe consumption) or pretty-printed (for human readability)?
   - Recommendation: Default to pretty-printed (`indent=2`), add `--compact` flag for pipe-friendly output.

2. **What model provider should be used as the default for ModelRouter?**
   - What we know: The config pattern supports any provider via `init_chat_model("provider:model")`.
   - What's unclear: No API keys for OpenAI/Anthropic are configured. Ollama can be used locally.
   - Recommendation: Default to `ollama:llama3` or `ollama:phi3` in config for zero-config local development. Users can override via YAML config.

3. **How should ORCH-07 persistence work beyond SqliteSaver checkpointing?**
   - What we know: SqliteSaver saves state at superstep boundaries in a binary format. This provides runtime resume capability but not queryable audit.
   - What's unclear: The exact schema for the audit table in TimescaleDB. The blackboard is complex JSON — should it be a JSONB column or normalized into related tables?
   - Recommendation: Use a single `prediction_cycles` table with a JSONB `blackboard_snapshot` column in TimescaleDB. The schema design is the agent's Discretion in CONTEXT.md — leave to the planner.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest-asyncio (matching existing project — conftest.py already provides event_loop, db_engine, db_session fixtures) |
| Config file | pyproject.toml (existing — `[tool.pytest.ini_options]` with `asyncio_mode = "auto"`) |
| Quick run command | `pytest tests/test_orchestration.py -x -v` |
| Full suite command | `pytest tests/ -x -v` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ORCH-01 | State machine executes nodes in correct order | unit | `pytest tests/test_orchestration.py::test_graph_node_order -x` | ❌ Wave 0 |
| ORCH-02 | Parallel agent execution via Send API | unit | `pytest tests/test_orchestration.py::test_parallel_agent_fanout -x` | ❌ Wave 0 |
| ORCH-03 | Hub-and-spoke via blackboard state | unit | `pytest tests/test_orchestration.py::test_blackboard_isolation -x` | ❌ Wave 0 |
| ORCH-04 | PredictionBlackboard schema validation | unit | `pytest tests/test_orchestration.py::test_blackboard_schema -x` | ❌ Wave 0 |
| ORCH-05 | ModelRouter selects correct model by task type | unit | `pytest tests/test_orchestration.py::test_model_router_routing -x` | ❌ Wave 0 |
| ORCH-06 | Agent registration and discovery | unit | `pytest tests/test_orchestration.py::test_agent_registration -x` | ❌ Wave 0 |
| ORCH-07 | Cycle state persistence to database | integration | `pytest tests/test_orchestration.py::test_cycle_persistence -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_orchestration.py -x -v` (quick: <30s for unit tests)
- **Per wave merge:** `pytest tests/ -x -v` (full suite)
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_orchestration.py` — covers all ORCH-01 through ORCH-07
- [ ] `tests/conftest.py` — may need SqliteSaver in-memory fixture for checkpointing tests
- [ ] `sqlite3` is stdlib — no additional install needed

## Security Domain

> Security enforcement is enabled (`workflow.nyquist_validation: true` in config.json).

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V5 Input Validation | yes | Pydantic BaseModel validation on Blackboard fields (AgentReport confidence range, direction enum, string lengths) |
| V6 Cryptography | no | No secrets stored or transmitted by this phase. API keys for LLM providers are managed by Phase 1's config pattern. |
| V8 Data Protection | no | Prediction data is not PII. No encryption requirements for market data or agent reports. |

### Known Threat Patterns for Python/LangGraph Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| LLM prompt injection via ticker symbol | Tampering | Validate ticker is a known symbol from the configured universe. Do not pass raw user input as system prompts. |
| SqliteSaver file tampering | Tampering | SqliteSaver file is local-only (D-03). No network exposure. Risk is local file corruption — mitigated by checkpointing at every superstep. |
| Unvalidated agent registration | Elevation of Privilege | Agent registry is in-process memory only. Only code within the Python process can register agents. Attack surface is limited to supply-chain (malicious dependency). |

## Sources

### Primary (HIGH confidence)
- [CITED: docs.langchain.com/oss/python/langgraph/use-graph-api] — Pydantic state schemas, Send API, Command API, error handling, reducers
- [CITED: docs.langchain.com/oss/python/langgraph/fault-tolerance] — RetryPolicy, TimeoutPolicy, error_handler, NodeError
- [CITED: reference.langchain.com/python/langgraph] — SqliteSaver, StateGraph, Command, Send API reference
- [CITED: docs.langchain.com/oss/python/langchain/models] — init_chat_model, model configuration
- [CITED: docs.langchain.com/oss/python/integrations/chat] — Chat model integrations (OpenAI, Anthropic, Ollama, etc.)
- [VERIFIED: PyPI] — langgraph v1.2.5, langgraph-checkpoint-sqlite v3.1.0, langchain-core v1.4.7, aiosqlite v0.20

### Secondary (MEDIUM confidence)
- [CITED: pypi.org/project/langgraph/] — Version history confirms v1.2.5 published 2026-06-12, Python 3.14 support since v1.0.0
- [CITED: github.com/langchain-ai/langgraph] — Repository with 34K stars, 280 contributors, active development
- [CITED: github.com/langchain-ai/langgraph/pull/6298] — Python 3.14 support merged Oct 2025

### Tertiary (LOW confidence)
- [ASSUMED] Theneuralbase.com, machinelearningplus.com tutorials — cross-referenced against official docs for correctness
- [ASSUMED] markaicode.com LangGraph parallel patterns — consistent with official Send API documentation

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions verified via PyPI, documentation confirmed via official docs
- Architecture: HIGH — patterns directly from LangGraph official documentation and CONTEXT.md locked decisions
- Pitfalls: HIGH — documented in LangGraph GitHub issues and official docs
- Code examples: MEDIUM — synthesized from multiple official doc sections, not tested in this project's context
- Package legitimacy: MEDIUM — SUS verdict from scanner but all packages are from langchain-ai GitHub org

**Research date:** 2026-06-13
**Valid until:** 2026-07-13 (30 days — LangGraph releases multiple minor versions per month)
