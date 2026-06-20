# Phase 2: Orchestration Foundation - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-13
**Phase:** 2-Orchestration Foundation
**Areas discussed:** LangGraph vs alternatives, Blackboard schema, Trigger mechanism

---

## LangGraph vs alternatives

| Option | Description | Selected |
|--------|-------------|----------|
| Locked — LangGraph | Roadmap calls for it explicitly. Use LangGraph's graph-based state machines. | ✓ |
| Open to alternatives | Plain Python state machine, Temporal, Prefect, or custom asyncio | |

**User's choice:** Locked — LangGraph

Follow-up questions:

| Option | Description | Selected |
|--------|-------------|----------|
| Single flat graph | One graph with nodes: ingest, analyze, ensemble, risk_check, output | ✓ |
| Parent + sub-graphs | Each phase as its own sub-graph | |

| Option | Description | Selected |
|--------|-------------|----------|
| LangGraph checkpointing | Use LangGraph's built-in persistence | ✓ |
| Our own DB model | Map Blackboard to TimescaleDB | |
| Both | LangGraph + our own persistence | |

| Option | Description | Selected |
|--------|-------------|----------|
| Agents as LangGraph nodes | Each agent is a LangGraph node | ✓ |
| Orchestration via Agent objects | LangGraph calls standalone Agent.analyze() | |

| Option | Description | Selected |
|--------|-------------|----------|
| SqliteSaver | File-based, simple | ✓ |
| PostgresSaver | Matches existing Postgres stack | |
| You decide | Downstream agents choose | |

| Option | Description | Selected |
|--------|-------------|----------|
| Dynamic fan-out | One node that fans out to N agents | ✓ |
| Fixed agent nodes | Each agent gets its own explicit node | |

| Option | Description | Selected |
|--------|-------------|----------|
| Graph-level try/except | Any node failure aborts cycle | ✓ |
| Per-node error + fallback | Failed nodes produce error report | |

**Notes:** User committed to LangGraph throughout — no wavering. Clear preference for simplicity (flat graph, SqliteSaver, dynamic fan-out).

---

## Blackboard Schema

| Option | Description | Selected |
|--------|-------------|----------|
| Typed Pydantic sub-models | Each section gets its own Pydantic model | ✓ |
| Hybrid approach | Typed top-level, flexible reports | |
| You decide | Downstream agents choose | |

| Option | Description | Selected |
|--------|-------------|----------|
| AgentReport + EnsembleResult + RiskAssessment | Three sub-models | ✓ |
| AgentReport + AgentDebateRound + EnsembleResult + RiskAssessment | Four sub-models with dedicated debate round model | |

| Option | Description | Selected |
|--------|-------------|----------|
| Signal-only | AgentReport: direction, confidence, reasoning, agent_id | ✓ |
| Signal + snapshot | Include raw indicator values in report | |

**Notes:** Clean separation of concerns. Debate history as list on Blackboard, not dedicated sub-model.

---

## Trigger Mechanism

| Option | Description | Selected |
|--------|-------------|----------|
| CLI command (Typer) | Extend existing Typer app | ✓ |
| CLI + config-based scheduling | CLI + cron-friendly mode | |
| You decide | Downstream agents design | |

| Option | Description | Selected |
|--------|-------------|----------|
| Single ticker | fin-prediction predict AAPL | ✓ |
| Configured universe | Uses tickers from config | |
| Both | Default runs universe, --ticker for override | |

| Option | Description | Selected |
|--------|-------------|----------|
| JSON to stdout | Machine-readable output | ✓ |
| Rich formatted table | Human-readable with Rich library | |
| Both | Rich table + --json flag | |

**Notes:** Consistent with Phase 1 CLI patterns. Explicit single-ticker invocation.

---

## the agent's Discretion

- Model routing details (ORCH-05 implementation design)
- Persistence model for completed cycles (ORCH-07 schema)
- Parallel execution concurrency limits
- Specific Pydantic field schemas for sub-models
- Debate history data structure in Blackboard

## Deferred Ideas

None.
