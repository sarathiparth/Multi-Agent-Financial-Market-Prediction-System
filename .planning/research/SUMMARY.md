# Project Research Summary

**Project:** Multi-Agent Financial Market Prediction System
**Domain:** Multi-agent AI financial market prediction
**Researched:** 2026-06-13
**Confidence:** HIGH

## Executive Summary

This project builds a multi-agent AI system that generates structured market predictions by coordinating specialized analyst agents (technical, sentiment, fundamental, macro) through a LangGraph-based orchestration layer, combined into an ensemble prediction with confidence scoring. Based on extensive research of 15+ published papers (TradingAgents, MarketSenseAI, HedgeAgents) and production systems, the dominant architecture is a layered pipeline with specialized agent roles, hybrid structured+debate communication, and ensemble consensus — all orchestrated via LangGraph's state-machine pattern.

**The recommended approach:** Start with the data pipeline, then orchestration, then two agents (technical + sentiment), then ensemble/prediction, then backtesting/risk, and finally API/dashboard. Build in this order because each phase depends on the previous: data is the root dependency, agents need orchestration, ensemble needs agents, backtesting needs predictions, and users need an interface. Use LangGraph as the orchestrator, Nixtla ecosystem for time-series models, FinBERT for sentiment, and NautilusTrader for backtesting. Keep the system prediction-only (no execution) to avoid regulatory and infrastructure complexity.

**Key risks:** Backtest overfitting (the multi-agent architecture multiplies degrees of freedom), temporal data leakage between agents (future information flowing backward), hallucination cascades (one agent's fabricated "fact" amplified by others), coordination overhead collapse (N² communication complexity), and ensemble weighting failure (averaging away the multi-agent signal). All are preventable with disciplined architecture: point-in-time data layer, hub-and-spoke orchestration, independent-initial-prediction protocol, correlation-penalized ensemble weighting, and CPCV-based validation.

## Key Findings

### Recommended Stack

The stack is dominated by Python-based tools with strong financial ML ecosystems. LangGraph is the clear winner for multi-agent orchestration (used by TradingAgents, production at Klarna/Lyft/Coinbase, 59M monthly PyPI downloads). Nixtla provides the time-series foundation with 20-500x speed advantages over alternatives. NautilusTrader is the 2026 standard for event-driven backtesting.

**Core technologies:**
- **Python 3.11+**: De facto standard for financial ML and data science. All frameworks require Python >= 3.10.
- **LangGraph 1.2.x**: Multi-agent orchestration with typed state schemas, checkpointing, and LangSmith observability. Used in production by Klarna, Lyft, Coinbase. Graph-based state machine gives explicit control over agent execution order — critical for coordinating specialized financial agents.
- **Nixtla StatsForecast 2.0.x**: Fastest Python AutoARIMA/AutoETS implementation (20x faster than pmdarima, 500x faster than Prophet). Numba-compiled. Essential baseline models.
- **Nixtla NeuralForecast 3.1.x**: SOTA neural forecasting (NBEATS, NHITS, TFT, PatchTST, iTransformer). Probabilistic forecasting with exogenous variables.
- **TA-Lib 0.6.9**: Industry standard for 158+ technical indicators. C-optimized. Used by the Technical Analysis agent. Known Windows installation pain point — pandas-ta is the pure-Python fallback.
- **FinBERT (ProsusAI)**: 88.9% accuracy on Financial PhraseBank vs 54.3% for VADER. Purpose-built for financial sentiment. Used by the Sentiment Analysis agent.
- **LightGBM 4.x + scikit-learn 1.6.x**: For ensemble meta-model stacking and gradient boosting on tabular financial data.
- **NautilusTrader (latest)**: Rust-core event-driven backtesting with trade-level accuracy. 10-20x faster than Backtrader. VectorBT for rapid research iteration, NautilusTrader for production validation.
- **PostgreSQL 16+ + TimescaleDB**: Historical market data storage with native partitioning. Replaced by SQLite for local-only development.
- **Model routing**: Use fast/cheap models (GPT-4o-mini, Claude Haiku) for computation tasks, deep models (GPT-4.1, Claude Opus) for reasoning/debate. Saves 50-80% on LLM costs.
- **Logfire / LangSmith**: Agent observability and debugging — critical for understanding why the system made a particular forecast.

### Expected Features

**Must have (P1 — table stakes):**
- **Data Pipeline + Time-series Storage** — root dependency. yFinance (dev) / Alpaca (prod). Normalize, store incrementally.
- **Technical Analysis Agent** — 15+ indicators (RSI, MACD, Bollinger Bands, SMA/EMA). Pure computation, no LLM needed.
- **Sentiment Analysis Agent** — FinBERT baseline. News API integration. LLM enhancement for nuanced analysis.
- **Ensemble/Consensus Engine** — weighted voting with confidence calibration. Without this, it's separate agents, not a prediction system.
- **Prediction Output with Confidence** — structured JSON, ordinal recommendation (Strong Sell → Strong Buy), confidence 0-100.
- **Basic Backtesting** — walk-forward analysis, Sharpe ratio, max drawdown, win rate. Point-in-time enforced.
- **Prediction Audit Trail** — per-prediction reasoning log showing agent contributions and final synthesis.
- **Risk Assessment** — volatility assessment, position sizing recommendation, VaR/CVaR.

**Should have (P2 — competitive differentiators):**
- **Fundamental Analysis Agent** — DCF, P/E, P/B, PEG, financial statement parsing. Needs structured financial data source (SEC EDGAR).
- **Monte Carlo Simulation** — 10,000+ GARCH(1,1) randomized paths for confidence intervals.
- **Natural Language Explanation** — LLM-generated investment thesis alongside quantitative outputs (MarketSenseAI pattern).
- **Interactive Visualization Dashboard** — Plotly/Streamlit. Candlestick + indicator overlays, radar charts, performance timelines.
- **Paper Trading** — T+1 forward testing in current market conditions. Bridges backtest-to-live gap.
- **Agent Self-Reflection Loop** — agents extract past prediction errors and inject into context without retraining (TradingGroup/FinAgent pattern).

**Defer (P3 — v2+):**
- Regime Detection & Adaptive Weighting — requires 2+ years data to validate; premature optimization for v1.
- Structured Agent Debate Protocol — complex coupling; simple voting works for v1.
- Portfolio-Level Coordination — requires proven multi-asset accuracy first.
- Data-Synthesis Pipeline for Agent Training — requires production usage data to generate training data.
- RLAIF Feedback Loop — requires deep RL infrastructure; only valuable after agent outputs are stable.

**Anti-features (do not build):**
- Real-time automated trading execution — regulatory risk, liability, distracts from prediction quality.
- Brokerage API integration — massive maintenance burden, security risk.
- High-frequency trading support — LLM agents inherently too slow; contradicts batch-processing design.
- Unlimited asset universe — data quality degrades, storage costs explode. Tiered coverage instead.
- "Black box" deep learning without explanation — financial users demand auditability.

### Architecture Approach

The dominant architecture (validated by TradingAgents, NeurIPS 2025 paper, UCL 2026 paper) is a **layered pipeline with a LangGraph-based orchestrator-worker state machine, hybrid communication (structured state for facts + debate for reasoning), and ensemble consensus**. Agents communicate through typed schemas on a shared blackboard rather than free-form chat. The orchestrator manages workflow phases: ingest → analyze (parallel) → debate (sequential) → ensemble → risk check → output. All analyst agents run in parallel (async), the debate phase is sequential, and the ensemble is a single synthesis step. A fast/deep model router sends deterministic tasks to cheap models and reasoning tasks to expensive models, saving 50-80% on LLM costs.

**Major components:**
1. **Data Pipeline** — Connectors (yfinance, Alpaca, SEC, NewsAPI) → Normalization → Validation → Feature Creation → Time-series DB (TimescaleDB/PostgreSQL)
2. **Orchestrator (LangGraph)** — State machine managing phases: data ingestion, parallel analysis, debate, ensemble, risk check, output. Hub-and-spoke topology prevents N² coordination overhead.
3. **Analyst Agents** — Technical (TA-Lib, compute-first), Sentiment (FinBERT + LLM), Fundamental (LLM + SEC filings), Macroeconomic (LLM + FRED data). Each has a standard `analyze(context) → Signal` interface.
4. **Research Debate** — Bull/bear dialectical analysis on a shared argument board. Optional for v1.
5. **Ensemble Engine** — Weighted aggregation with confidence calibration, correlation penalty, and (eventually) regime-conditioned weighting.
6. **Risk Manager** — Rule-based + LLM qualitative assessment. Validates predictions against risk limits.
7. **Backtesting Engine** — Walk-forward with purged cross-validation. NautilusTrader for event-driven, VectorBT for research iteration.
8. **API/Dashboard Layer** — FastAPI REST endpoints → structured JSON output → optional Streamlit dashboard.

### Critical Pitfalls

1. **Backtest Overfitting (P1: Backtesting phase)** — Multi-agent systems have combinatorial parameter explosion: each agent overfits independently, and the ensemble compounds it. **Prevention:** Combinatorial Purged Cross-Validation (CPCV), Deflated Sharpe Ratio, hard limit on parameter search permutations, never optimize ensemble weights on agent training data. **Watch for:** Sharpe > 3.0 in backtest (impossible in live markets), better performance during crises than calm periods.

2. **Temporal Data Leakage (P2: Data Pipeline phase)** — Future information flows backward through the agent pipeline. Agents share a data store but process at different speeds; data revisions overwrite original values; LLM training data knows future outcomes. **Prevention:** Point-in-time data layer (every datum stamped with availability timestamp), enforce `.shift(forecast_horizon)` on all rolling computations, entity anonymization for LLM historical analysis, strict temporal ordering protocol. **Most at risk:** Any backtest run without PIT enforcement is worthless.

3. **Hallucination Cascade (P3: All Agent phases)** — One agent fabricates a fact; downstream agents accept it as ground truth; ensemble produces confidently wrong prediction. Financial domains have 41% documented hallucination rates. **Prevention:** Dedicated Verification Agent, source-grounded output contracts (every number must cite a retrievable source), tool-use computation (not LLM-generated numbers), multi-model consensus across LLM families, confidence calibration with rejection sampling.

4. **Coordination Overhead Collapse (P5: Orchestration phase)** — N² communication complexity as agents scale. With 5 agents, ~25x coordination overhead of single-agent system. **Prevention:** Hub-and-spoke topology (central orchestrator decides communication, not mesh), lazy agent evaluation (only invoke relevant agents), parallel async execution for independent agents, delta context updates (not full history), hard latency budgets with stale-output fallback.

5. **Ensemble Weighting Failure (P6: Ensemble phase)** — Naive averaging destroys multi-agent value; weights converge to one agent; correlation between agents causes double-counting. **Prevention:** Bayesian model averaging with dynamic priors, agent correlation penalty, triple hold-out (train → agent params → ensemble weights → final test), uncertainty-aware weighting, dynamic ensemble selection per market condition.

6. **Point-in-Time Data Integrity Failure (P7: Data Pipeline phase)** — Survivorship bias, data revisions, and corporate actions create data that's cleaner than what was available at prediction time. **Prevention:** Point-in-time databases, survivorship-bias-free datasets (include delisted securities), data provenance chain per agent output, data freshness checks.

7. **Single-LLM Dependency (P10: Infrastructure phase)** — All agents on one provider collapses during outages, pricing changes, or silent model updates. **Prevention:** Model-agnostic agent interface, model routing layer with multi-provider failover, degraded mode (statistical fallback models), LLM regression test suite before provider updates.

## Implications for Roadmap

Based on the combined research, I recommend **6 phases** with a clear dependency chain. The ordering follows the architecture's build order implications (ARCHITECTURE.md §Build Order), the feature dependency graph (FEATURES.md §Feature Dependencies), and the pitfall prevention requirements (PITFALLS.md §Pitfall-to-Phase Mapping).

### Phase 1: Data Foundation
**Rationale:** Data is the root dependency — nothing works without reliable data ingestion. The data pipeline must include point-in-time infrastructure from day one to prevent temporal data leakage (Pitfall 2, 7 — HIGH severity, impossible to retrofit). All subsequent phases depend on this layer being correct.
**Delivers:** Multi-source data connectors (yfinance → Alpaca), normalization pipeline, TimescaleDB schema, feature computation (technical indicators), incremental storage with gap filling.
**Addresses:** Data Pipeline + Time-series Storage (FEATURES P1)
**Avoids:** Temporal Data Leakage (PITFALLS #2), PIT Data Integrity Failure (#7)
**Stack:** Python 3.11+, pandas 2.x, numpy 2.x, TA-Lib 0.6.9, PostgreSQL 16+ / TimescaleDB, SQLAlchemy 2.x, yfinance 0.2.x / Alpaca-py
**Architecture pattern:** Data Pipeline layer + Storage layer
**Research flag:** Standard patterns — well-documented. Skip deep research-phase.

### Phase 2: Orchestration Foundation
**Rationale:** Agents need orchestration to run, and the orchestration topology (hub-and-spoke vs mesh) must be set from day one — it's hard to retrofit. This phase establishes the LangGraph state machine, the shared blackboard schema, the model routing layer, and the abstract agent interface. Getting the orchestration right prevents coordination overhead collapse (Pitfall #5) and enables parallel agent execution.
**Delivers:** LangGraph workflow graph (StateGraph with phases), typed PredictionBlackboard schema, hub-and-spoke orchestrator, Agent base class with standard `analyze(context) → Signal` interface, ModelRouter (fast vs deep), in-memory state management with PostgreSQL persistence.
**Addresses:** Technical foundation required by all agents
**Avoids:** Coordination Overhead Collapse (PITFALLS #5), Single-LLM Dependency (#10), Agent Consensus Collapse (#8)
**Stack:** LangGraph 1.2.x, Pydantic 2.x (for typed schemas), Logfire/LangSmith
**Architecture pattern:** Orchestrator-worker with state machine (Pattern 2) — primary pattern
**Research flag:** Needs research into LangGraph checkpointing, async parallel execution patterns, and per-agent error handling strategies.

### Phase 3: Technical + Sentiment Agents
**Rationale:** These are the first two analyst agents — independent, buildable in parallel. Technical is the lowest complexity (pure computation, no LLM). Sentiment adds multi-perspective value with FinBERT. Both are P1 priority. They demonstrate the agent→orchestrator→blackboard communication pattern before we build the ensemble.
**Delivers:** Technical Analyst Agent (15+ indicators, chart pattern recognition, pure computation), Sentiment Analyst Agent (FinBERT baseline, news API integration, LLM-enhanced analysis), structured report schemas per agent type, agent output caching.
**Addresses:** Technical Agent (FEATURES P1), Sentiment Agent (FEATURES P1)
**Avoids:** Hallucination Cascade (PITFALLS #3) — sentiment agent must source-ground all claims
**Stack:** TA-Lib 0.6.9, pandas-ta (fallback), FinBERT (ProsusAI, transformers 4.x), newspaper3k, VADER (lightweight fallback)
**Architecture pattern:** Agent Execution layer — structured blackboard reports (Pattern 1: hybrid communication)
**Research flag:** Standard patterns. Technical agent is well-documented. Sentiment agent needs news API integration details (NewsAPI rate limits, free tier constraints).

### Phase 4: Ensemble + Prediction Output
**Rationale:** Needs at least two agents (from Phase 3) to ensemble. This phase transforms the system from "separate agent opinions" into "a prediction system." The ensemble must include correlation penalty and double hold-out from the start (Pitfall #6). The audit trail must record every agent's contribution for debugging.
**Delivers:** Ensemble engine (weighted voting + confidence calibration + correlation penalty), Prediction output format (JSON schema, ordinal recommendation, confidence 0-100), Prediction audit trail (per-agent reasoning log + final synthesis), Predictions DB schema, Confidence calibration verification.
**Addresses:** Ensemble/Consensus Engine (FEATURES P1), Prediction Output (P1), Prediction Audit Trail (P1)
**Avoids:** Ensemble Weighting Failure (PITFALLS #6), Agent Consensus Collapse (#8), Evaluation Metric Gaming (#9)
**Stack:** scikit-learn 1.6.x (for ensemble meta-model), LightGBM 4.x (if using learned weights), PostgreSQL with JSONB (predictions schema)
**Architecture pattern:** Ensemble Prediction Engine + Output Layer
**Research flag:** HIGH — needs research into ensemble weighting strategies for financial predictions (Bayesian averaging, dynamic ensemble selection, correlation penalties). This is where system quality lives or dies.

### Phase 5: Backtesting + Risk Assessment
**Rationale:** Needs predictions (Phase 4) to backtest and agents (Phase 3) to assess risk. Backtesting must include CPCV, point-in-time enforcement, and survivorship-bias-free data from day one (Pitfall #1, #2). Without rigorous validation, the system has no credibility. Risk assessment adds the context needed for users to act on predictions.
**Delivers:** Walk-forward backtesting framework (CPCV enforced, point-in-time, survivorship-bias-free), Risk Assessment Agent (volatility, VaR/CVaR, position sizing), Backtest metrics (Sharpe, Calmar, Profit Factor, win rate conditioned on confidence), Prediction tracking record (compare vs actual outcomes), Regime-stratified validation sets.
**Addresses:** Backtesting (FEATURES P1), Risk Assessment (P1)
**Avoids:** Backtest Overfitting (PITFALLS #1), Evaluation Metric Gaming (#9), Market Regime Invalidation (#4)
**Stack:** NautilusTrader (event-driven backtesting), VectorBT (research iteration), scikit-learn (CPCV implementation), NumPy (performance calculations)
**Architecture pattern:** Validation & Backtesting layer + Risk Management component
**Research flag:** HIGH — NautilusTrader integration specifics, CPCV implementation for multi-agent evaluation, regime-stratified cross-validation methods. This is the most technically complex phase.

### Phase 6: Interface + Enhancement
**Rationale:** Users need to consume predictions. This phase builds the API, optional dashboard, and paper trading. It also adds the most valuable P2 features: fundamental agent, Monte Carlo simulation, and natural language explanations. By this point, the system has validated predictions (Phase 5) and is ready for user feedback.
**Delivers:** FastAPI REST endpoints (predictions, audit trails, backtest results), structured JSON output with confidence, Natural Language Explanation (LLM-generated investment thesis), Interactive Visualization Dashboard (Streamlit/Plotly), Paper Trading engine (T+1 forward testing), Monte Carlo Simulation agent.
**Addresses:** API (FEATURES P2), NL Explanation (P2), Dashboard (P2), Paper Trading (P2), Fundamental Agent (P2), Monte Carlo (P2)
**Avoids:** UX Pitfalls (PITFALLS UX section — false precision, black-box predictions, info overload)
**Stack:** FastAPI, Streamlit, Plotly, SQLAlchemy 2.x (API reads)
**Architecture pattern:** Output Layer + API Gateway
**Research flag:** LOW — standard patterns for FastAPI and Streamlit. Fundamental agent needs SEC EDGAR API research. Paper trading needs exchange-specific research for simulated fills.

### Phase Ordering Rationale

- **Data before agents:** Reliable data ingestion is the root dependency. Building agent analysis without a data pipeline produces predictions with no foundation. (ARCHITECTURE.md §Build Order)
- **Orchestration before agents:** The hub-and-spoke topology and LangGraph state machine must exist before agents can run. Retrofitting orchestration is impossible once agents are built. (PITFALLS #5)
- **Agents before ensemble:** The ensemble needs at least two diverse signal sources. Building ensemble first would optimize on nothing. (FEATURES.md §Feature Dependencies)
- **Ensemble before backtesting:** Backtesting measures prediction accuracy; predictions come from the ensemble. You can't test what you haven't built. (FEATURES.md §Feature Dependencies)
- **Backtesting before user interface:** The system must have validated predictions before exposing them to users. Premature UI leads to untrustworthy outputs. (PITFALLS UX section)
- **P2 features after validation:** Fundamental analysis, Monte Carlo, NL explanations, and paper trading all depend on a validated core. Adding them too early introduces scope creep. (FEATURES.md §MVP Definition)

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 4 (Ensemble + Prediction):** Ensemble weighting strategy is the single most impactful design decision for prediction quality. Needs research into Bayesian model averaging, dynamic ensemble selection, and correlation-penalized weighting specific to financial multi-agent systems.
- **Phase 5 (Backtesting + Risk):** CPCV implementation for multi-agent evaluation, NautilusTrader integration for prediction validation (not trading execution), and regime-stratified cross-validation methods. This is the most architecturally complex phase.
- **Phase 6 (Fundamental Agent):** SEC EDGAR API specifics, financial statement parsing libraries (if not using an LLM), and DCF/P/E valuation formula availability.

Phases with standard patterns (skip research-phase):
- **Phase 1 (Data Foundation):** yfinance, Alpaca, TimescaleDB, and pandas data pipelines are well-documented with established patterns.
- **Phase 3 (Technical Agent):** TA-Lib indicators and pandas-ta are thoroughly documented. The agent wrapper around these libraries is a simple adapter pattern.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | Verified via PyPI downloads, official docs, and multiple peer-reviewed sources. LangGraph dominance confirmed by 59M downloads. All version requirements cross-checked. |
| Features | HIGH | Based on 15+ published papers (MarketSenseAI, TradingAgents, HedgeAgents, etc.) and 10+ GitHub reference implementations. Competitor analysis provides clear differentiation. |
| Architecture | HIGH | Validated by TradingAgents (80k+ GitHub stars, AAAI 2025), NeurIPS 2025 paper, UCL 2026 paper, and Microsoft Azure architecture guidance. Pattern convergence across all major references. |
| Pitfalls | HIGH | Grounded in peer-reviewed research (Bailey/Lopez de Prado on overfitting), academic studies (Glasserman & Lin on look-ahead bias), and industry standards (SBAI, OWASP MAESTRO, SIFMA). Recovery strategies provided per pitfall. |

**Overall confidence:** HIGH

### Gaps to Address

- **Fundamental analysis data sources:** SEC EDGAR API integration needs deeper investigation — CIK ticker mappings, filing type codes, rate limiting specifics. The fundamental agent is deferred to Phase 6, so this is not blocking.
- **NautilusTrader integration for prediction validation:** NautilusTrader is designed for trading execution backtesting, not prediction validation. Custom adapter may be needed to use it for evaluating prediction accuracy against actual outcomes.
- **LLM cost modeling per agent type:** Cost estimates for fast vs deep model routing per agent are based on general industry knowledge, not specific pricing for each agent's typical token usage. Needs benchmarking during Phase 2-3.
- **Point-in-time data library support:** No dedicated Python PIT library identified. May require custom implementation or adaptation of existing tools (Zipline-Reloaded's data bundle system could serve as reference).
- **Ensemble weighting algorithm choice:** Multiple viable approaches (Bayesian averaging, dynamic ensemble selection, learned weights with LightGBM). Needs prototyping to determine which works best for financial prediction.

## Sources

### Primary (HIGH confidence)
- **TradingAgents** (arXiv 2412.20138, AAAI 2025) — Multi-agent framework, hybrid communication protocol, 60 indicators — https://arxiv.org/abs/2412.20138
- **MarketSenseAI** (arXiv 2604.17327) — Deployed multi-agent LLM system, S&P 500 coverage, portfolio-level validation
- **HedgeAgents** (arXiv 2502.13165) — Multi-agent hedging system, fund manager + expert agents
- **FinDeepForecast** (arXiv 2601.05039) — Live multi-agent forecasting evaluation, dual-track taxonomy
- **Market Regime Council** (arXiv 2605.24490) — Shapley-value agent weighting with regime-dependent multipliers
- **AI Agents in Financial Markets** (Gong, UCL, arXiv 2603.13942) — Four-layer architecture (perception, reasoning, strategy, execution)
- **Orchestration Framework for Financial Agents** (arXiv 2512.02227, NeurIPS 2025) — Financial agent orchestration with planner/orchestrator pattern
- **LangGraph vs CrewAI comparison** (agent.nexus/blog, Nov 2025) — Agent framework evaluation
- **Nixtla funding + TimeGPT** (pulse2.com, Feb 2026) — Ecosystem confidence
- **NautilusTrader vs Backtrader** (bullalert.ai, May 2026) — Backtesting landscape 2026
- **Bailey et al. "Statistical Overfitting and Backtest Performance"** — SSRN 2507040 — PBO framework
- **Lopez de Prado "Advances in Financial Machine Learning"** (Wiley, 2018) — CPCV framework
- **Glasserman & Lin "Assessing Look-Ahead Bias in GPT Sentiment"** (Columbia University) — Entity anonymization
- **OWASP MAESTRO Framework** — Cascading hallucination attacks, memory poisoning
- **FinThink "LLM Multi-agent System for Financial Reasoning"** (ICLR 2026) — Adaptive Markets Hypothesis, STL prompt protocol

### Secondary (MEDIUM confidence)
- **Pydantic AI vs LangGraph** (zenml.io, Sep 2025) — Framework comparison
- **TradingGroup** (arXiv 2508.17565) — Self-reflection + data-synthesis pipeline
- **RMATS** (arXiv 2605.25311) — Recursive multi-agent with CVaR risk, geopolitical stress testing
- **MOSAIC-Agents** (GitHub, 25-agent LangGraph system) — Practical reference implementation
- **QuantAgent** (arXiv 2509.09995) — HFT-focused multi-agent on LangGraph
- **NVIDIA NeMo Signal Discovery** (NVIDIA Tech Blog, 2026) — Signal/code/evaluation agent pattern
- **Multi-Agent System Layers** (Quantiphi, 2026) — Industry architecture guidance
- **Chaos Labs / LangChain** — Multi-agent prediction market resolution (alpha stage)

### Tertiary (LOW confidence)
- **Event-Driven MAS Design Patterns** (Confluent, 2026) — Patterns reference
- **Colorcon Ventures** — "Agentic AI: Common Failure Patterns" (industry report)
- **PrimoAgent** (ScriptByAI) — 4-agent LangGraph system (single vendor case study)

---

*Research completed: 2026-06-13*
*Ready for roadmap: yes*
