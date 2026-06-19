# Architecture

**Analysis Date:** 2026-06-19

## System Overview

```text
┌─────────────────────────────────────────────────────────────────┐
│                         CLI Layer (Typer)                        │
│   `fin-prediction ingest|predict|train|research|backtest|...`    │
│                       `cli/app.py`, `cli/*_cmd.py`               │
└──────────────────────────────┬──────────────────────────────────┘
                               │ invokes
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│              Orchestration — LangGraph State Machine             │
│   `orchestration/graph.py`  (START→ingest→run_agent×N→aggregate │
│           →ensemble→risk_check→output→END)                      │
│                                                                  │
│   PredictionBlackboard (shared state bus, hub-and-spoke D-10)    │
│   `orchestration/blackboard.py`                                  │
└──────┬───────────────────┬───────────────────────┬──────────────┘
       │ fan-out (Send API)│                       │
       ▼                   ▼                       ▼
┌──────────────┐  ┌──────────────────┐   ┌────────────────────┐
│ technical_   │  │ sentiment_       │   │ (future: funda-    │
│ analyst      │  │ analyst          │   │  mental, macro)    │
│ `agents/     │  │ `agents/         │   │ via `register_     │
│ technical_   │  │ sentiment_       │   │  agent()`          │
│ analyst.py`  │  │ analyst.py`      │   │ `orchestration/    │
│              │  │                  │   │  registry.py`      │
│ (rule-based) │  │ (FinBERT+NewsAPI)│   │                    │
└──────┬───────┘  └────────┬─────────┘   └─────────┬──────────┘
       │ AgentReport (frozen Pydantic)            │
       └───────────────────┬──────────────────────┘
                           ▼ (operator.add reducer)
┌─────────────────────────────────────────────────────────────────┐
│       Ensemble + Risk nodes  `orchestration/nodes/*.py`         │
│  weighted vote (correlation-penalized) → recommendation → risk   │
└──────────────────────────────┬──────────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│            Storage Layer — PostgreSQL/TimescaleDB                │
│  OhlcvRow · IndicatorRow · PredictionCycleRow (JSONB audit)      │
│  `data/storage/{engine,repository}.py`, `data/models/*.py`       │
└─────────────────────────────────────────────────────────────────┘
```

## Component Responsibilities

| Component | Responsibility | File |
|-----------|----------------|------|
| CLI app | Typer entry point; wires subcommands | `cli/app.py` |
| Prediction graph | Builds & runs LangGraph cycle | `orchestration/graph.py` |
| Blackboard | Shared typed state + AgentReport schema | `orchestration/blackboard.py` |
| Agent registry | Plugin registry for agent fan-out | `orchestration/registry.py` |
| Model router | LLM provider routing (fast/reasoning) | `orchestration/router.py` |
| Weight optimizer | Triple hold-out weight learning | `orchestration/weight_optimizer.py` |
| Ensemble node | Weighted vote, correlation penalty, audit | `orchestration/nodes/ensemble.py` |
| Technical analyst | 25-indicator rule-based vote | `agents/technical_analyst.py` |
| Sentiment analyst | NewsAPI + FinBERT classification | `agents/sentiment_analyst.py` |
| Ingestion | yfinance fetch + gap detection + indicators | `data/ingest/ingestion.py` |
| Storage engine | Per-scope async SQLAlchemy sessions | `data/storage/engine.py` |
| Persistence | Cycle audit trail to JSONB | `orchestration/persistence.py` |
| Backtest runner | CPCV walk-forward evaluation | `backtest/runner.py` |

## Pattern Overview

**Overall:** Multi-agent orchestration via LangGraph state machine with hub-and-spoke blackboard pattern (design notes referenced as D-02, D-05, D-10 throughout the code).

**Key Characteristics:**
- **Plugin-style agents** — agents self-register at import time via `register_agent()`; the graph fans out to all registered agents without modification (`orchestration/registry.py`, called at bottom of each agent module)
- **Immutable reports** — `AgentReport.model_config = {"frozen": True}`; parallel writes merge via `Annotated[..., operator.add]` reducer on the blackboard (`orchestration/blackboard.py:23,84`)
- **Sync↔async bridge** — LangGraph nodes are sync; agents use `asyncio.run()` (or a thread pool when a loop is already running) to call async DB code (`agents/technical_analyst.py:560-566`)
- **Per-scope DB engines** — each `get_session()` creates & disposes its own engine to survive multiple `asyncio.run()` event loops (`data/storage/engine.py:43-63`)

## Layers

**CLI Layer:**
- Purpose: user-facing command surface
- Location: `cli/`
- Contains: `app.py` (Typer), one `*_cmd.py` per subcommand (ingest, predict, train, research, backtest, portfolio, importance, compare, quality-report)
- Depends on: orchestration, data ingestion, backtest, features, models
- Used by: `__main__.py` entry

**Orchestration Layer:**
- Purpose: define & execute the prediction cycle as a state machine
- Location: `orchestration/` (graph + nodes/ + registry + router + blackboard + persistence)
- Contains: graph builder, 6 node functions, agent registry, model router, weight optimizer
- Depends on: agents (via registry), data storage, config
- Used by: CLI predict command

**Agent Layer:**
- Purpose: specialized domain analysis, each returning an `AgentReport`
- Location: `agents/`
- Contains: `technical_analyst.py` (rules), `sentiment_analyst.py` (ML+API)
- Depends on: data storage, data news, orchestration blackboard/registry, transformers
- Used by: orchestration fan-out node via registry

**Data Layer:**
- Purpose: ingest, store, and serve market data & indicators
- Location: `data/` (ingest/, indicators/, models/, news/, storage/)
- Contains: YahooFinanceSource, NewsApiClient, ORM models, repository, session engine
- Depends on: config, external APIs
- Used by: agents, orchestration nodes, backtest

**Research / ML Layer:**
- Purpose: features, labels, models, validation, backtesting, evaluation
- Location: `features/`, `labels/`, `models/`, `validation/`, `backtest/`, `evaluation/`, `importance/`, `portfolio/`, `research/`, `llm/`
- Depends on: data, numpy/pandas/sklearn/xgboost/lightgbm
- Used by: CLI train/research/backtest/portfolio commands

## Data Flow

### Primary Request Path (prediction cycle)

1. CLI `predict` → `run_prediction_cycle(ticker)` (`orchestration/graph.py:73`)
2. `build_prediction_graph()` assembles nodes; `SqliteSaver` compiles with checkpointing (`graph.py:98-100`)
3. `ingest_node` loads market data into blackboard (`orchestration/nodes/ingest.py`)
4. `route_to_agents()` returns `Send()` objects — one per registered agent — for parallel fan-out (`orchestration/nodes/analysis.py`)
5. `run_agent` executes each agent → writes `AgentReport` via `operator.add` reducer (`graph.py:62`, `blackboard.py:84`)
6. `aggregate_agent_results` collects reports (`orchestration/nodes/analysis.py`)
7. `ensemble_node` computes weighted vote + correlation penalty → `EnsembleResult` (`orchestration/nodes/ensemble.py`)
8. `risk_check_node` → `RiskAssessment` (`orchestration/nodes/risk_check.py`)
9. `output_node` finalizes + `_persist_cycle()` stores JSONB audit (`graph.py:112`, `orchestration/persistence.py`)
10. Blackboard returned to caller (`graph.py:114`)

### Ingestion Flow

1. CLI `ingest <ticker>` → `cli/ingest_cmd.py`
2. `YahooFinanceSource.fetch()` (rate-limited, retrying) → DataFrame (`data/ingest/yahoo_source.py`)
3. `ingestion.py` pipeline: fetch → normalize → upsert OhlcvRow → detect gaps → compute indicators → store (`data/ingest/ingestion.py`)

**State Management:**
- All cycle state in `PredictionBlackboard` (Pydantic) — never in global mutable state
- Exception: `_LAST_BIAS_CACHE` dict in `agents/technical_analyst.py:50` for tie-breaking (documented limitation)
- LangGraph checkpointing via `SqliteSaver` (SQLite file, `checkpoints.db`)

## Key Abstractions

**AgentReport (frozen value object):**
- Purpose: standardized output from every analyst agent
- Examples: produced by `agents/technical_analyst.py:522`, `agents/sentiment_analyst.py`
- Pattern: immutable Pydantic model with `direction`, `confidence` (0–1), `reasoning`, `disabled` flag

**PredictionBlackboard (state object + comm bus):**
- Purpose: LangGraph state schema AND shared communication channel
- Examples: `orchestration/blackboard.py:66`
- Pattern: hub-and-spoke; reducer-annotated lists for parallel agent writes

**Agent Registry (plugin pattern):**
- Purpose: decouple graph definition from concrete agents
- Examples: `register_agent("technical_analyst", technical_analyst)` at module bottom
- Pattern: module-level dict; agents self-register on import; `cli/app.py` & `__main__.py` import `fin_prediction.agents` for side effects

## Entry Points

**CLI:**
- Location: `__main__.py:15` → `cli/app.py:app` (Typer)
- Triggers: `python -m fin_prediction <cmd>` or `fin-prediction <cmd>` (installed via `[project.scripts]`)
- Responsibilities: configure logging, run selected subcommand

**Python API:**
- `run_prediction_cycle(ticker)` — `orchestration/graph.py:73` — programmatic cycle execution

## Architectural Constraints

- **Threading:** Sync LangGraph nodes bridge to async DB via `asyncio.run()`; when a loop is already running, a `ThreadPoolExecutor(max_workers=1)` runs the coroutine on a fresh thread to avoid deadlock (`agents/technical_analyst.py:560-566`)
- **Global state:** `_LAST_BIAS_CACHE` (`agents/technical_analyst.py:50`), `_finbert`/`_router` module singletons (`agents/sentiment_analyst.py:57-58`), `_AGENT_REGISTRY` (`orchestration/registry.py:9`) — all module-level mutable
- **Circular imports:** Mitigated by lazy imports inside functions (e.g. `orchestration/graph.py:145` imports `store_prediction_cycle` inside `_do_persist`) and deferred command registration in `cli/app.py:41-72`
- **Event-loop coupling:** Each `asyncio.run()` scope requires its own SQLAlchemy engine → `get_session()` creates/disposes per call (`data/storage/engine.py:43`)

## Anti-Patterns

### Sync-in-async bridging via thread pool
**What happens:** Sync LangGraph nodes call async agent code through `asyncio.run()`, falling back to `ThreadPoolExecutor` when a loop is already running (`agents/technical_analyst.py:560`).
**Why it's wrong:** Thread-based bridging is fragile and can mask concurrency bugs; per-scope engine churn is the workaround for multi-loop incompatibility.
**Do this instead:** Migrate the graph to async execution (LangGraph supports async nodes) so the sync/async bridge is unnecessary.

### Hardcoded DB password as a default
**What happens:** `config/default.yaml:5` ships `password: finpred_dev` and `DatabaseSettings` defaults embed it (`config/settings.py`).
**Why it's wrong:** Secrets in config files risk accidental commit/deploy with real credentials.
**Do this instead:** Read DB password exclusively from an env var (e.g. `FIN_PRED_DB_PASSWORD`) with no default; document the requirement.

## Error Handling

**Strategy:** Domain exception hierarchy (`exceptions.py`) — `FinPredictionError` base with `DataSourceError`, `DatabaseError`, `ConfigurationError`, `IngestionError`.

**Patterns:**
- Agents **never raise** out of the cycle — they catch all exceptions and return a safe neutral `AgentReport` (`agents/technical_analyst.py:531-533`, `agents/sentiment_analyst.py`)
- Disabled agents set `disabled=True` and return confidence 0.0 so the ensemble ignores them (`orchestration/nodes/ensemble.py` "Disabled / no-signal reports...are ignored")
- Cycle-level failures DO propagate (`orchestration/graph.py:116-118` re-raises after logging)
- Persistence failure is **non-fatal** — logged as warning, cycle result still returned (`orchestration/graph.py:134-140`)

## Cross-Cutting Concerns

**Logging:** structlog with JSON output, single logger name `"fin_prediction"` instantiated per module; `log_config/config.py` configures at startup; level INFO default
**Validation:** Pydantic field constraints everywhere (`max_length`, `ge`, `le`); input validation referenced as V5 in blackboard (`orchestration/blackboard.py:20`)
**Authentication:** None internally; outbound-only `NEWSAPI_KEY`

---

*Architecture analysis: 2026-06-19*
