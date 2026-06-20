# Phase 2: Orchestration Foundation - Context

**Gathered:** 2026-06-13
**Status:** Ready for planning

<domain>
## Phase Boundary

LangGraph-based multi-agent orchestration framework with a state machine, shared blackboard communication, and configurable model routing. Covers ORCH-01 through ORCH-07. Enables downstream phases (Technical Analysis Agent, Sentiment Analysis Agent) to plug in as agent nodes.

</domain>

<decisions>
## Implementation Decisions

### LangGraph Architecture
- **D-01:** LangGraph is the orchestration framework — locked decision from ROADMAP.md
- **D-02:** Single flat graph with nodes: ingest, parallel_agent_analysis, ensemble, risk_check, output
- **D-03:** LangGraph built-in checkpointing for runtime state persistence using SqliteSaver
- **D-04:** Agents are implemented as LangGraph nodes directly (not standalone objects called by LangGraph)
- **D-05:** Parallel agent analysis uses dynamic fan-out — agents auto-discovered from a registered agent list, not wired as individual nodes
- **D-06:** Graph-level try/except error handling — any node failure aborts the entire cycle with error state

### PredictionBlackboard Schema
- **D-07:** Typed Pydantic sub-models for each section: AgentReport, EnsembleResult, RiskAssessment
- **D-08:** AgentReport contains: agent_id, signal direction (bullish/bearish/neutral), confidence (0.0-1.0), reasoning text — no raw indicator values (those stay in the DB)
- **D-09:** Debate history stored as a list within the Blackboard (no dedicated DebateRound sub-model in V1)
- **D-10:** Blackboard serves as LangGraph's graph state (State subclass/dict)

### Trigger Mechanism
- **D-11:** CLI command extending the existing Typer app: `fin-prediction predict AAPL` — single ticker per invocation
- **D-12:** Output is machine-readable JSON to stdout (not Rich formatted table)
- **D-13:** No automated scheduler in V1 — external cron or scheduler can call the CLI

### Agent Interface
- **D-14:** Agent interface defined by LangGraph node signature: receives typed Blackboard state, returns updated Blackboard
- **D-15:** New agent types registered via a list/module that the fan-out node discovers — no graph changes needed

### the agent's Discretion
- Model routing details (how ModelRouter classifies tasks as deterministic vs reasoning) not discussed — downstream agents design based on ORCH-05
- Persistence model for completed cycles (ORCH-07) beyond LangGraph checkpointing — downstream agents design the schema
- Parallel execution concurrency limits for the dynamic fan-out node
- Specific Pydantic field schemas for AgentReport, EnsembleResult, RiskAssessment sub-models
- Debate history data structure within the Blackboard

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project Definition
- `.planning/ROADMAP.md` — Phase 2 goal, success criteria, and phase boundaries
- `.planning/REQUIREMENTS.md` — ORCH-01 through ORCH-07 requirements with full detail
- `.planning/PROJECT.md` — Project constraints, context, and out-of-scope items

### Phase Context
- `.planning/phases/02-orchestration-foundation/02-CONTEXT.md` — This file (all decisions above)
- `.planning/phases/01-core-cli/01-CONTEXT.md` — Phase 1 decisions (database, project structure, patterns the orchestration layer builds on)

### Existing Code Reference
- `src/fin_prediction/data/storage/repository.py` — Repository functions the ingestion node will call
- `src/fin_prediction/data/models/ohlcv.py` — OhlcvRow model for data access within prediction cycles
- `src/fin_prediction/data/models/indicators.py` — IndicatorRow model for indicator data access
- `src/fin_prediction/cli/app.py` — Existing Typer CLI app to extend with predict command
- `src/fin_prediction/config/settings.py` — Pydantic settings pattern to follow for model routing config
- `pyproject.toml` — Python dependencies (requires adding langgraph, langchain-core, pydantic)

No external specs or ADRs exist yet — requirements are fully captured in the documents above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- Existing Typer CLI app (`cli/app.py`) with `_add_commands()` pattern — new `predict` command follows same registration pattern
- Pydantic settings with YAML config loading (`config/settings.py`) — model routing config shold follow the same pattern
- SQLAlchemy async session + repository pattern for data access during ingestion node

### Established Patterns
- Poetry monorepo with `src/fin_prediction/` layout
- Async SQLAlchemy + asyncpg for database operations
- structlog for structured logging
- Pydantic for configuration and (now) for blackboard schema
- Typer CLI with callback + subcommand registration pattern

### Integration Points
- Phase 1 data layer (`src/fin_prediction/data/`) provides market data and indicators that the ingestion node reads
- Phase 3 (Technical Analysis Agent) and Phase 4 (Sentiment Analysis Agent) will register as LangGraph agent nodes
- Phase 5 (Ensemble Engine) will consume AgentReport outputs from the blackboard
- Phase 6 (Backtesting) will replay prediction cycles from persisted state

</code_context>

<specifics>
## Specific Ideas

No specific references or examples discussed — open to standard LangGraph patterns consistent with the decisions above.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 2-Orchestration Foundation*
*Context gathered: 2026-06-13*
