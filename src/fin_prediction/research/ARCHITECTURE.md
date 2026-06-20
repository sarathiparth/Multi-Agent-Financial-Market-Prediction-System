# Architecture Research — Multi-Agent Financial Market Prediction System

**Domain:** Multi-Agent Financial Market Prediction
**Researched:** 2026-06-13
**Confidence:** HIGH (based on published papers, frameworks, and production references with consistent patterns)

## Standard Architecture

### System Overview

The dominant architecture for multi-agent financial prediction systems follows a **layered pipeline with specialized agent roles, hybrid communication (structured state + debate), and ensemble prediction**. This pattern is validated by three major reference implementations: TradingAgents (80k+ GitHub stars, AAAI 2025), the Agentic Financial Market Model (Gong 2026, UCL), and the Orchestration Framework for Financial Agents (NeurIPS 2025).

```
┌─────────────────────────────────────────────────────────────────────┐
│                        DATA INGESTION LAYER                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │
│  │ Market Data  │  │ News/Social  │  │  Economic    │               │
│  │  Connectors  │  │  Feed API    │  │  Indicators  │               │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘               │
│         │                 │                 │                       │
├─────────┴─────────────────┴─────────────────┴───────────────────────┤
│                        DATA PIPELINE LAYER                           │
│  ┌──────────────────────────────────────────────────────────────┐    │
│  │  Normalization → Validation → Enrichment → Feature Creation  │    │
│  └──────────────────────────────────────────────────────────────┘    │
│         │                 │                 │                       │
├─────────┴─────────────────┴─────────────────┴───────────────────────┤
│                        STORAGE LAYER                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │ Time-    │  │  Agent   │  │ Predic-  │  │ Feature  │            │
│  │ Series DB│  │  Memory  │  │ tions DB │  │  Store   │            │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │
│         │                 │                 │                       │
├─────────┴─────────────────┴─────────────────┴───────────────────────┤
│                      ORCHESTRATION LAYER                             │
│  ┌──────────────────────────────────────────────────────────────┐    │
│  │    Scheduler → Workflow Engine → State Manager → Router      │    │
│  └──────────┬────────────────────────────────────────┬───────────┘    │
│             │          (shared blackboard/state)      │               │
├─────────────┴────────────────────────────────────────┴───────────────┤
│                      AGENT EXECUTION LAYER                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐             │
│  │Technical │  │Fundamental│  │Sentiment │  │Macro-    │             │
│  │ Analyst  │  │ Analyst   │  │ Analyst  │  │economic  │             │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘             │
│       │              │             │             │                   │
│       └──────────────┴─────────────┴─────────────┘                   │
│                            │                                         │
│  ┌─────────────────────────┴──────────────────────────────┐          │
│  │          Research Team (Bull vs Bear Debate)            │          │
│  └─────────────────────────┬──────────────────────────────┘          │
│                            │                                         │
│  ┌─────────────────────────┴──────────────────────────────┐          │
│  │          Ensemble Prediction Engine                     │          │
│  └─────────────────────────┬──────────────────────────────┘          │
│                            │                                         │
│  ┌─────────────────────────┴──────────────────────────────┐          │
│  │          Risk Management / Validation                   │          │
│  └─────────────────────────┬──────────────────────────────┘          │
│                            │                                         │
├────────────────────────────┴────────────────────────────────────────┤
│                      OUTPUT LAYER                                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │Prediction│  │Backtest  │  │ Dashboard│  │  API     │            │
│  │  Engine  │  │ Results  │  │          │  │  Gateway │            │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │
└─────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| **Data Connectors** | Ingest market data (price, volume), news feeds, social media, economic indicators | yfinance, Alpha Vantage, Polygon.io, Bloomberg API, NewsAPI |
| **Data Pipeline** | Normalize, validate, clean, and enrich raw data; create technical indicators and features | Apache Kafka/Redpanda streams → Pandas/Polars transforms |
| **Time-Series DB** | Store normalized market data with fast range queries | TimescaleDB (PostgreSQL-based), QuestDB, or InfluxDB |
| **Agent Memory** | Store agent context, intermediate reasoning, and conversation history | SQLite/PostgreSQL for structured state; vector DB (pgvector, Qdrant) for semantic retrieval |
| **Predictions DB** | Store prediction outputs, confidence scores, and evaluation results | PostgreSQL with JSONB for flexible prediction schemas |
| **Feature Store** | Store computed features and indicators for reuse | PostgreSQL or dedicated feature store (Feast) |
| **Orchestrator** | Schedule agent runs, manage workflow state, route messages, coordinate execution | LangGraph, CrewAI, or custom state machine |
| **State Manager** | Maintain shared blackboard with agent contributions, intermediate results, and consensus state | In-memory dict (coordinator) backed by DB for persistence |
| **Technical Analyst** | Compute indicators (SMA, RSI, MACD, Bollinger Bands), identify chart patterns | TA-Lib, pandas-ta, custom indicator library |
| **Fundamental Analyst** | Evaluate financial statements, earnings, valuation ratios, industry position | LLM + SEC filings API (Edgar), financial statements data |
| **Sentiment Analyst** | Process news articles, social media posts, earnings call transcripts for market sentiment | LLM + VADER/FinBERT → LLM synthesis |
| **Macroeconomic Agent** | Analyze interest rates, inflation, GDP, employment data, central bank policy | LLM + FRED API, World Bank data, economic calendars |
| **Research Team** | Conduct dialectical analysis (bull vs bear debate) to stress-test assumptions | LLM agents with configurable debate rounds |
| **Ensemble Engine** | Combine weighted agent predictions into unified output with confidence scoring | Weighted voting, Bayesian averaging, or learned ensemble weights |
| **Risk Manager** | Validate predictions against risk limits, assess drawdown/volatility exposure | Rule engine + LLM for qualitative risk assessment |
| **Backtesting Engine** | Evaluate prediction accuracy against historical data | Custom framework with pandas/zarr for historical replay |
| **API Gateway** | Expose predictions and system status via REST/WebSocket | FastAPI, Express.js, or GraphQL |

## Recommended Project Structure

```
src/
├── core/                      # Core domain models and shared types
│   ├── models/                # Prediction, Signal, MarketData, AgentMessage types
│   ├── config/                # Configuration management (agents, data sources, LLM providers)
│   └── errors/                # Domain-specific error types
│
├── data/                      # Data ingestion and pipeline
│   ├── connectors/            # Source-specific fetchers (yfinance, Alpha Vantage, SEC, NewsAPI)
│   ├── pipeline/              # Normalization, validation, enrichment transforms
│   ├── features/              # Technical indicator computation, feature engineering
│   └── storage/               # Repository implementations for DB access
│
├── orchestration/             # Agent coordination and workflow management
│   ├── engine/                # Workflow runtime (LangGraph graph definitions)
│   ├── state/                 # Shared state/blackboard management
│   ├── scheduler/             # Run scheduling (cron, event-triggered, manual)
│   └── router/                # Message routing between agents
│
├── agents/                    # Individual agent implementations
│   ├── base.py                # Abstract base agent with common interface
│   ├── technical/             # Technical analysis agent
│   ├── fundamental/           # Fundamental analysis agent
│   ├── sentiment/             # Sentiment analysis agent
│   ├── macroeconomic/         # Macroeconomic analysis agent
│   ├── research/              # Bull/bear research debate agents
│   └── risk/                  # Risk management agent
│
├── prediction/                # Ensemble prediction and output
│   ├── ensemble/              # Weighted aggregation, confidence calibration
│   ├── backtesting/           # Historical evaluation framework
│   └── output/                # Prediction formatting, export, API serialization
│
├── api/                       # External interface
│   ├── routes/                # REST/WebSocket endpoints
│   └── schemas/               # Request/response validation
│
├── store/                     # Database access layer
│   ├── timeseries/            # Time-series repository
│   ├── predictions/           # Prediction repository
│   └── memory/                # Agent memory/storage repository
│
├── config/                    # Configuration files
│   ├── agents.yaml            # Agent definitions, tools, models
│   ├── data_sources.yaml      # Data source connection details
│   └── workflow.yaml          # Orchestration workflow definitions
│
└── main.py                    # Entry point, dependency injection, startup
```

### Structure Rationale

- **`core/`:** Shared models prevent circular dependencies — every agent needs `MarketData`, `Signal`, `Prediction` types. Putting them in core avoids agents importing from each other.
- **`data/`:** Separated from agents because data pipeline runs on a different cadence (continuous polling/batch) than agent analysis (on-demand or cycle-triggered).
- **`orchestration/`:** The orchestrator is the "brain" — it knows which agents to call and when. Isolating it makes workflow changes independent of agent logic.
- **`agents/`:** Each agent is a standalone class with a standard interface (`analyze(context) → Signal`). New agent types slot in without touching orchestration.
- **`prediction/`:** Ensemble logic lives separately from individual agents because it operates on agent *outputs*, not data. This is the "synthesis" step after all agents report.
- **`store/`:** Repository pattern abstracts DB choice. TimescaleDB for raw data, PostgreSQL for predictions — callers don't need to know.

## Architectural Patterns

### Pattern 1: Hybrid Communication — Structured State + Debate

**What:** Instead of agents communicating only through free-form natural language (which degrades as conversation length grows), use a structured shared state for factual information and reserve natural language for debate/negotiation where deep reasoning is valuable.

**When to use:** Any multi-agent system where agents need to build on each other's work, the conversation could span many rounds, and auditability matters.

**Trade-offs:**
- **Pro:** Eliminates the "telephone game" problem where facts degrade across agent conversations. Reports are queryable directly from state instead of re-asking through long dialogue. Improves auditability.
- **Pro:** Structured outputs (JSON schemas for agent reports) make testing and validation straightforward.
- **Con:** Requires upfront schema design for each agent's output. Less flexible than free-form dialogue for unexpected scenarios.

**Example:**
```python
# Structured state schema for an agent's contribution
class AnalystReport(BaseModel):
    agent_id: str
    timestamp: datetime
    ticker: str
    analysis_type: Literal["technical", "fundamental", "sentiment", "macro"]
    signal: Literal["bullish", "bearish", "neutral"]
    confidence: float  # 0.0 to 1.0
    reasoning: str      # natural language for human/AI review
    supporting_data: dict  # indicators, metrics, evidence
    risk_factors: list[str]

# The blackboard stores structured reports from all agents
class PredictionBlackboard(BaseModel):
    context_id: str
    ticker: str
    analysts: list[AnalystReport]
    debate_history: list[DebateEntry]
    ensemble_result: Prediction | None = None
    risk_assessment: RiskAssessment | None = None
```

### Pattern 2: Orchestrator-Worker with State Machine

**What:** A central orchestrator manages workflow state as a state machine. Each state corresponds to a phase (data collection → parallel analysis → debate → ensemble → risk check → output). The orchestrator decides which agents to invoke and when, based on workflow state.

**When to use:** When the prediction pipeline has a clear sequential structure but with parallel sub-steps (e.g., all analysts run in parallel, then debate is sequential).

**Trade-offs:**
- **Pro:** Clear visibility into system state. Easy to add monitoring and alerting per phase. Straightforward to pause/resume long-running analyses.
- **Pro:** Well-suited for LangGraph (which TradingAgents uses) — the graph nodes are states, edges are transitions.
- **Con:** The orchestrator can become a bottleneck. For very high-frequency predictions (sub-minute), the orchestration overhead may dominate.

**Example (LangGraph-based):**
```python
# State machine stages (LangGraph nodes)
workflow = StateGraph(PredictionState)

# Define stages
workflow.add_node("ingest_data", DataIngestionStage())
workflow.add_node("analyze_parallel", ParallelAnalysisStage())  # fans out to agents
workflow.add_node("research_debate", ResearchDebateStage())     # bull vs bear
workflow.add_node("ensemble", EnsembleStage())                  # weighted prediction
workflow.add_node("risk_check", RiskCheckStage())              # validate output

# Define edges (transitions)
workflow.add_edge("ingest_data", "analyze_parallel")
workflow.add_edge("analyze_parallel", "research_debate")
workflow.add_edge("research_debate", "ensemble")
workflow.add_edge("ensemble", "risk_check")

# Conditional: if risk check fails, re-run debate with constraints
workflow.add_conditional_edges(
    "risk_check",
    router=lambda state: "research_debate" if state.risk_flag else END,
    path_map={"research_debate": "research_debate", END: END}
)
```

### Pattern 3: Blackboard for Incremental Problem-Solving

**What:** Agents share a common "blackboard" data structure. Each agent reads from and writes to the blackboard independently. The orchestrator (or control component) monitors the blackboard and triggers agents when relevant data appears.

**When to use:** When analysis is incremental — e.g., the technical analyst's findings might cause the fundamental analyst to re-evaluate. When the solution path isn't predetermined.

**Trade-offs:**
- **Pro:** Maximum flexibility — agents can react opportunistically. No rigid pipeline. Well-suited for research-oriented analysis where new questions arise during analysis.
- **Con:** Hard to reason about system behavior. Read-write conflicts need careful handling. Not ideal when the workflow IS well-defined (most financial prediction pipelines are well-defined).

**Recommendation for this project:** Use the **orchestrator-worker with state machine** (Pattern 2) as the primary pattern, since the prediction pipeline is well-defined. Reserve a **limited blackboard** for the debate phase only, where the bull/bear researchers iterate on a shared argument board.

### Pattern 4: Fast vs Deep Model Routing

**What:** Route simple tasks (indicator computation, data retrieval, summarization) to fast/cheap models, and complex reasoning tasks (analysis, debate, risk evaluation) to deep/expensive models.

**When to use:** Always, for cost efficiency. Most financial data processing is mechanical (compute RSI, format numbers) and doesn't need LLM reasoning.

**Trade-offs:**
- **Pro:** 50-80% cost reduction. Faster response for data tasks. Keeps deep models focused on what they're good at.
- **Con:** Adds a routing layer. Wrong routing (sending a complex task to a cheap model) produces garbage results silently — needs monitoring.

**Example:**
```python
class ModelRouter:
    FAST_MODELS = ["gpt-4o-mini", "claude-3-haiku", "llama-3.1-8b"]
    DEEP_MODELS = ["gpt-4.1", "claude-4-opus", "gemini-2.5-pro"]

    def route(self, task: AnalysisTask) -> str:
        if task.kind in ("indicator", "retrieval", "formatting", "summarization"):
            return choice(self.FAST_MODELS)  # pick cheapest available
        elif task.kind in ("reasoning", "debate", "risk_assessment"):
            return choice(self.DEEP_MODELS)  # pick most capable
        else:
            return self.DEEP_MODELS[0]  # default safe
```

## Data Flow

### Primary Prediction Flow

```
[Market Data Source]
    ↓ (pull/poll on schedule or event)
[Data Connectors] → normalize & validate
    ↓
[Time-Series DB]   ← raw ticks/OHLCV stored
    ↓
[Feature Pipeline] → compute indicators (RSI, MACD, SMA, etc.)
    ↓
[Orchestrator triggers prediction cycle]
    │
    ├──→ [Technical Analyst]  ← reads price data & indicators
    │       ↓ structured report (signal, confidence, evidence)
    │       → [Blackboard]
    │
    ├──→ [Fundamental Analyst] ← reads financial statements
    │       ↓ structured report
    │       → [Blackboard]
    │
    ├──→ [Sentiment Analyst] ← reads news/social feeds
    │       ↓ structured report
    │       → [Blackboard]
    │
    └──→ [Macroeconomic Agent] ← reads economic indicators
            ↓ structured report
            → [Blackboard]
    │
    [Orchestrator]: all analysts complete → trigger debate
    │
    [Research Debate]: Bull researcher ← blackboard → Bear researcher
    │   (configurable rounds of argument/counter-argument)
    │   ↓ structured debate summary
    │
    [Ensemble Engine]: weight all signals + debate → final prediction
    │   ↓ Prediction(ticker, direction, confidence, rationale)
    │
    [Risk Manager]: validate against risk limits
    │   ↓ passed/failed with flags
    │
    [Predictions DB] ← store final prediction
    │
    [API/Dashboard] ← expose for consumption
```

### Key Data Flows

1. **Ingestion Flow:** Raw market data → validation → normalization → time-series DB → feature creation (idempotent, scheduled on cron or market events)
2. **Analysis Flow:** Features → agent-specific context assembly → LLM call → structured report → blackboard (parallel across agents)
3. **Debate Flow:** Blackboard reports → bull/bear dialectical analysis → debate summary with consensus points → blackboard (sequential rounds)
4. **Ensemble Flow:** All agent reports + debate summary → weighted aggregation → confidence calibration → final Prediction object (single step)
5. **Backtest Flow:** Historical data snapshot → replay pipeline → compare predictions to actual outcomes → metrics (Sharpe, accuracy, drawdown) (scheduled or on-demand)

### State Management

```
[Orchestrator State Manager]
    │
    ├── Current Phase: "analysis" | "debate" | "ensemble" | "risk_check"
    │
    ├── Agent Status: { agent_id: "pending" | "running" | "complete" | "error" }
    │
    ├── Blackboard: {
    │     context_id, ticker,
    │     analyst_reports: [Report, ...],
    │     debate_entries: [Entry, ...],
    │     ensemble_result: Prediction | None,
    │     risk_assessment: dict | None
    │   }
    │
    └── Errors: [Error, ...]  (non-fatal errors collected during cycle)
```

State is managed by the orchestrator in-memory for the active cycle and persisted to PostgreSQL for audit/history after the cycle completes.

## Scaling Considerations

| Scale | Architecture Adjustments |
|-------|--------------------------|
| **1 ticker, single-user** | Monolith. SQLite or DuckDB for storage. Orchestrator runs on-cron. All agents in same process. |
| **10-100 tickers, small team** | PostgreSQL + TimescaleDB. Orchestrator as a service with async agent calls. Agents can be separate processes. LangGraph-based workflow. |
| **100-1000 tickers, research group** | Separate data pipeline (Kafka for ingestion). Agent instances per ticker or per sector. Caching layer (Redis) for blackboard state. Parallel agent execution with async LLM calls. Dedicated backtesting cluster. |
| **1000+ tickers, institutional** | Full event-driven architecture (Kafka/SQS). Microservices per agent type. Kinesis/Pulsar for streaming data. Horizontal scaling of data pipeline. Agent pools with auto-scaling based on queue depth. Separate read-replica for dashboards. |

### Scaling Priorities

1. **First bottleneck: LLM API rate limits and latency.** When analyzing 100+ tickers, LLM calls become the critical path. Mitigation: parallel async calls, model routing (fast vs deep), caching identical requests, staggering schedules.
2. **Second bottleneck: Data ingestion bandwidth.** With many tickers, real-time data from multiple sources creates a pipeline bottleneck. Mitigation: buffered ingestion (Kafka), batched writes to TimescaleDB, compression.

## Anti-Patterns

### Anti-Pattern 1: Free-Form Chat Between All Agents

**What people do:** Let all agents communicate in open-ended natural language conversations, like a group chat. Each agent sees the full conversation history.

**Why it's wrong:** As conversations grow, information degrades ("telephone game"). Agents lose track of who said what. Token costs explode (conversation history grows quadratically). Debugging is impossible — you can't tell which agent influenced which decision.

**Do this instead:** Use structured state (JSON reports with predefined schema) for factual information. Reserve natural language for scenarios requiring genuine reasoning trade-offs (e.g., debate phase). Cap debate rounds (e.g., max 3 rounds), and have the orchestrator summarize rather than passing raw history.

### Anti-Pattern 2: One LLM For Everything

**What people do:** Route every agent task — even indicator computation and data formatting — through an expensive reasoning model.

**Why it's wrong:** 70-80% of financial analysis work is deterministic (compute SMA, format a table, validate a CSV) or can be done with cheap models. Using GPT-4.1 or Claude 4 Opus to compute RSI values is 100x more expensive and slower than calling TA-Lib, with no quality improvement.

**Do this instead:** Use the fast/deep routing pattern. Deterministic computation → library code. Simple classification → cheaper models. Only deep reasoning, debate, and qualitative risk assessment need the expensive models.

### Anti-Pattern 3: Ignoring Prediction Validation

**What people do:** Build the prediction engine, ensemble, and API — but never validate predictions against actual outcomes. No backtesting infrastructure.

**Why it's wrong:** Financial markets are noisy. Without systematic validation, you have no idea if your multi-agent system is producing signal or noise. Ensemble predictions can look convincing while being consistently wrong. No backtesting means no iterative improvement.

**Do this instead:** Build backtesting as a first-class component from Phase 1. Every prediction cycle should produce not just a prediction, but also a tracking record. Compare against simple baselines (buy-and-hold, previous close). Log all predictions with actual outcomes for post-hoc analysis.

### Anti-Pattern 4: Synchronous Agent Orchestration

**What people do:** Call each agent sequentially, waiting for each to complete before starting the next. All analysts run one-at-a-time.

**Why it's wrong:** The analyst agents are independent — technical analysis doesn't depend on fundamental analysis. Running them sequentially multiplies latency by the number of agents (4x for 4 analysts). With LLM calls taking 5-30 seconds each, a full cycle could take 2+ minutes.

**Do this instead:** Run all analyst agents in parallel (async). The orchestrator fans out, collects results, then proceeds to the next phase (debate, which IS sequential). Use async/await patterns and concurrent LLM calls.

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| Market data (yfinance, Alpha Vantage) | REST API pull on cron schedule | Rate limits: yfinance is unlimited but unofficial; Alpha Vantage 5 calls/min free |
| News feeds (NewsAPI, GDELT) | REST API pull + WebSocket for real-time | NewsAPI has 100 requests/day on free tier |
| SEC EDGAR filings | REST API pull | Rate limit: 10 requests/sec. Check CIK mapping tables |
| Economic indicators (FRED) | REST API pull | Free API key. Batch requests by series ID |
| LLM APIs (OpenAI, Anthropic) | HTTP async with retry | Major cost center. Use model routing to manage costs |
| Social media (Twitter/X, Reddit) | API pull + rate limit handling | Significant rate limits. Consider caching with TTL |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Data pipeline ↔ Time-Series DB | Write-heavy, batch inserts | Use TimescaleDB hypertables. Batch inserts every 60s |
| Time-Series DB ↔ Agents | Read-heavy, by ticker+time range | Agents read indicator windows. Cache recent values |
| Agents ↔ Blackboard (in-memory) | Write structured reports, read others | Orchestrator manages writes; agents only append |
| Orchestrator ↔ Predictions DB | Write per cycle, append-only | Each prediction gets a unique ID. No in-place updates |
| API Gateway ↔ Predictions DB | Read-heavy, filtered by ticker | Cache popular queries. Separate read replica at scale |
| All components ↔ Agent Memory | Read/write agent context | Vector DB for semantic retrieval; relational for structured |

## Sources

- **TradingAgents paper (arXiv 2412.20138, v7 2025):** Primary architecture reference. Hybrid communication protocol (structured + debate), role-based agent decomposition. https://arxiv.org/abs/2412.20138 — Confidence: HIGH
- **Orchestration Framework for Financial Agents (arXiv 2512.02227, NeurIPS 2025):** Financial agent orchestration with planner, orchestrator, alpha/risk/portfolio agents. https://arxiv.org/abs/2512.02227 — Confidence: HIGH
- **AI Agents in Financial Markets (Gong, UCL, arXiv 2603.13942, 2026):** Four-layer architecture (perception, reasoning, strategy, execution). Agentic Financial Market Model (AFMM). https://arxiv.org/abs/2603.13942 — Confidence: HIGH
- **FinDeepForecast (arXiv 2601.05039, 2026):** Live multi-agent system for financial forecasting evaluation. Dual-track taxonomy. https://arxiv.org/abs/2601.05039 — Confidence: HIGH
- **Blackboard Architecture for LLM MAS (arXiv 2507.01701, 2025):** Blackboard pattern applied to LLM agents. Competitive with SOTA, fewer tokens. https://arxiv.org/abs/2507.01701 — Confidence: HIGH
- **NVIDIA NeMo Agent Toolkit — Signal Discovery (NVIDIA Tech Blog, 2026):** Quantitative signal discovery agent pattern with signal/code/evaluation agents. https://developer.nvidia.com/blog/automating-and-optimizing-financial-signal-discovery-with-multi-agent-systems/ — Confidence: MEDIUM
- **Multi-Agent System Layers (Quantiphi, 2026):** Key layers: orchestration, model routing, database, infrastructure. https://cdn.quantiphi.com/2026/02/Intelligent-Multi-Agent-Systems-for-Financial-Services-1.pdf — Confidence: MEDIUM
- **Event-Driven MAS Design Patterns (Confluent, 2026):** Four patterns: orchestrator-worker, hierarchical, blackboard, market-based with Kafka. https://confluent.io/blog/event-driven-multi-agent-systems — Confidence: MEDIUM
- **TimescaleDB vs kdb+ Market Data Guide (sanj.dev, 2026):** Storage choices for financial time series data. https://sanj.dev/post/kdb-vs-timescaledb-market-data-comparison — Confidence: HIGH
- **AI Agent Orchestration Patterns (Microsoft Azure Architecture, 2026):** Direct model call → single agent → multiagent orchestration progression. https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/ai-agent-design-patterns — Confidence: HIGH
- **TradingAgents Implementation (TauricResearch, GitHub, 80k+ stars):** Open-source reference implementation of multi-agent trading framework with LangGraph. https://github.com/TauricResearch/TradingAgents — Confidence: HIGH
- **FinAgent Market Prediction (GitHub):** Multi-agent LLM pipeline with LangChain, CrewAI, AutoGen, time-series DB. https://github.com/aminakhshi/financial_agent — Confidence: MEDIUM

---

## Build Order Implications for Roadmap

Based on the architecture analysis, components have the following dependency chain:

1. **Phase 1 — Core & Data Pipeline:** Time-series DB schema, data connectors, pipeline. *Everything else depends on data.*
2. **Phase 2 — Orchestration Foundation:** Workflow engine, state manager, blackboard. *Agents need orchestration to run.*
3. **Phase 3 — Analyst Agents (Parallel):** Technical, Fundamental, Sentiment, Macro agents. *Can be built in parallel since they're independent.*
4. **Phase 4 — Research Debate & Ensemble:** Bull/bear debate, prediction aggregation, confidence calibration.
5. **Phase 5 — Validation & Backtesting:** Risk manager, backtesting engine, prediction tracking.
6. **Phase 6 — API & Dashboard:** External interface for consuming predictions.

**Key dependency:** The ensemble/debate phase cannot start until at least two analyst agents exist (debate requires multiple perspectives). The backtesting phase cannot start until predictions are being generated consistently.

*Architecture research for: Multi-Agent Financial Market Prediction System*
*Researched: 2026-06-13*
