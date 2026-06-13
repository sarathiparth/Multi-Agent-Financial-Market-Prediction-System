# Pitfalls Research

**Domain:** Multi-Agent Financial Market Prediction System
**Researched:** 2026-06-13
**Confidence:** HIGH

## Critical Pitfalls

### Pitfall 1: Backtest Overfitting — The "Too Good to Be True" Trap

**What goes wrong:**
The system appears to generate exceptional predictive performance during historical backtesting but delivers random or negative performance in live deployment. The ensemble of agents collectively overfits to historical noise patterns, not true market signals. Bailey et al. demonstrated that with enough parameter trials, you can "discover" profitable strategies even against random walk data. In multi-agent systems, the risk multiplies because each agent can independently overfit, and the ensemble layer compounds the problem by learning to weight overfit signals.

**Why it happens:**
- Each agent (technical, fundamental, sentiment, macro) has its own parameter space — the combinatorial explosion of hyperparameters across all agents plus the ensemble weighting creates enormous degrees of freedom
- Researchers test hundreds of prompt variations, indicator parameters, and model architectures, then select the combination that maximizes backtest Sharpe ratio
- The Probability of Backtest Overfitting (PBO) framework shows that the more trials you run, the higher the chance of false discovery — multi-agent systems dramatically inflate trial counts
- Backtest frameworks often use vectorized computation that implicitly leaks future information (e.g., `.rolling().mean()` without `.shift(1)`)

**How to avoid:**
- Implement Combinatorial Purged Cross-Validation (CPCV) instead of simple train/test splits — CPCV explicitly prevents information leakage and provides a Deflated Sharpe Ratio (DSR) test statistic
- Track the total number of trials (model configs, prompts, parameters tested) — use the Deflated Sharpe Ratio to adjust for multiple testing
- Require out-of-sample walk-forward validation with a minimum of 3-5 distinct time periods
- Set a hard limit on parameter search permutations before reviewing results
- Never optimize ensemble weights on the same data used to train individual agents
- Include transaction costs, slippage, and market impact in all backtests

**Warning signs:**
- Sharpe ratios above 3.0 in backtest (in live markets, >2.0 is extremely rare for non-HFT strategies)
- Backtest performance is _better_ during crisis periods than calm periods (counterintuitive — real strategies usually degrade in crises)
- Small changes to the backtest time window produce wild swings in performance metrics
- Ensemble weights heavily favor one agent type (the ensemble is a de facto single-agent system)
- Performance begins degrading immediately after deployment (detect within 2-4 weeks)

**Phase to address:**
- **Backtesting Framework phase** — must enforce CPCV or equivalent rigorous validation from day one
- **Ensemble Engine phase** — ensemble weighting must use separate validation data, not training data
- **All Agent phases** — each agent's parameter count and search space must be gated by a complexity budget

---

### Pitfall 2: Temporal Data Leakage Between Agents

**What goes wrong:**
Information from the future (relative to a prediction point) flows backward in time through the multi-agent pipeline, invalidating backtest results. This manifests in several ways: one agent's output incorporates data that another agent shouldn't have access to yet, data revision histories are ignored, or model training uses data from overlapping time periods.

**Why it happens:**
- Agents operate asynchronously but share a common data store — if one agent ingests and processes data faster, its outputs may be timestamped earlier than they should be, and downstream agents use them as features
- Financial databases often contain revised data (e.g., GDP numbers get revised months later) — naive ingestion uses the most recent revision, not the "point-in-time" value available at the prediction date
- LLM-based agents have training cutoffs that create subtle look-ahead: a sentiment agent running GPT-4o (trained through early 2026) asked to analyze a 2025 news headline may "know" what happened after that headline because it was in training data
- The classic `.rolling(window=20).mean().shift(0)` mistake — forgetting to shift by at least the forecast horizon

**How to avoid:**
- Implement a strict "point-in-time" data layer: every datum is stored with the timestamp of when it became available, not when it occurred
- Use an event-sourced data pipeline where each agent's input is a deterministic snapshot as of the prediction time
- For all rolling computations, enforce `.shift(forecast_horizon)` — never allow `.shift(0)`
- For LLM agents, use entity anonymization (replace company names with placeholders) when doing sentiment analysis on historical news to prevent the LLM from using its training-data knowledge of outcomes
- Establish a strict temporal ordering protocol: Agent A's output at time T can only feed Agent B's input at time T+1 — never the same timestamp
- Log every data access with wall-clock time and "data-as-of" time for audit trails

**Warning signs:**
- Backtest performance is suspiciously stable across different market regimes (real signals degrade)
- An agent that should use only "public information" performs better on days after major events (it may be "reading" the event outcome)
- Discrepancies between backtest results and paper-trading results of >20%
- The macro agent's outputs correlate too closely with the technical agent's outputs (they're reading the same future data)

**Phase to address:**
- **Data Pipeline phase** — must build point-in-time data infrastructure; this is the foundation
- **Orchestration Framework phase** — must enforce temporal ordering and timestamp verification between agent handoffs
- **Backtesting Framework phase** — must simulate data availability, not just data occurrence

---

### Pitfall 3: Hallucination Cascade — Confident Wrongness Amplification

**What goes wrong:**
One agent generates a plausible but fabricated "fact" — a hallucinated earnings figure, a made-up news event, a confident but incorrect technical pattern interpretation. Downstream agents accept this as ground truth, build further analysis on it, and the ensemble produces a confidently wrong prediction. The OWASP MAESTRO framework identifies this as "Cascading Hallucination Attacks" — and the multi-agent structure actually amplifies the problem because agents validate each other through mutual reinforcement rather than independent verification.

**Why it happens:**
- LLMs have baseline hallucination rates of 15-25% on factual queries without grounding — financial domains with 41% hallucination rates have been documented
- When Agent B sees "Agent A says X with high confidence," Agent B's confirmation bias treats X as established fact
- The "mutual hallucination reinforcement" pattern: Agent A makes a claim, Agent B agrees, Agent A now has higher confidence — both are wrong
- Agents lack access to ground-truth verification tools; they rely on each other's outputs
- In financial markets, there is no immediate feedback signal to detect hallucination (unlike code execution where a syntax error is obvious)

**How to avoid:**
- Implement a dedicated "Verification Agent" or "Devil's Advocate Agent" whose sole job is to check facts, cite sources, and challenge conclusions — separate from the analysis agents
- Ground every numerical claim in a retrievable source: all financial figures must include a document reference, page number, or API query ID
- Deploy "tool-use hallucination prevention": force agents to compute numbers using deterministic tools (e.g., `compute_yoy_change()` ) rather than generating numbers from the LLM
- Use multi-model consensus: require agreement from agents running different LLM families (e.g., GPT-4o + Claude + Llama) before accepting a factual claim
- Add a "confidence calibration" step: agents must output both a prediction AND their internal confidence level; flag predictions where confidence is high but supporting evidence is weak
- Implement rejection sampling: if the verification agent flags >2 issues, the entire analysis chain restarts from the data layer

**Warning signs:**
- Two agents independently "confirm" the same fabricated figure (mutual reinforcement happening)
- Agents use vague attributions like "according to market sources" or "industry estimates show" without specific citations
- Numerical precision that doesn't match the data source (e.g., "EPS grew by 17.32%" when the source only provides rounded figures)
- The reasoning chain becomes longer and more elaborate without adding new data sources
- Multiple agents make the same factual error (hallucination has propagated)

**Phase to address:**
- **Sentiment Agent / Fundamental Agent phases** — each agent must include source-grounded output contracts
- **Orchestration Framework phase** — must include a verification step in the pipeline (not optional)
- **Ensemble Engine phase** — must incorporate confidence calibration and reject predictions with uncited numerical claims

---

### Pitfall 4: Market Regime Invalidation — The Stationarity Assumption

**What goes wrong:**
A multi-agent system trained on 2018-2022 data performs well during similarly structured market conditions but catastrophically fails when the market regime shifts (e.g., from low-volatility bull market to high-volatility bear market, or from quantitative-easing environment to tightening). Because financial markets are fundamentally non-stationary, models that don't account for regime changes are guaranteed to decay.

**Why it happens:**
- Each agent trains on patterns from historical regimes without explicitly modeling regime context
- The technical analysis agent learns patterns that work in trending markets but fail in choppy/range-bound markets
- The sentiment agent learns correlations between news tone and price impact that reverse during crises (e.g., bad news becomes "priced in" during bear markets)
- The fundamental agent's valuation models (P/E, DCF) assume stable discount rates that break during regime shifts
- The ensemble weights become optimized for one regime and don't adapt
- Walk-forward validation uses chronological splits but doesn't ensure each split contains representative samples of ALL regime types

**How to avoid:**
- Build a dedicated Regime Detection Module (using Hidden Markov Models, Gaussian Mixture Models, or change-point detection) that runs BEFORE agent analysis and conditions each agent's behavior
- Train regime-specific model instances: one technical agent for bull markets, one for bear markets, one for high volatility — route to the appropriate instance based on current regime
- Use regime-stratified cross-validation instead of purely chronological splits — ensure each training fold contains samples from all known regime types
- Implement "regime-awareness" in the ensemble: dynamic weighting that shifts based on which regime-specific models are most reliable in the current environment
- Build a "regime-shift early warning system": monitor for divergence between predicted and actual volatility, correlation structure changes, and VIX term structure inversions
- Set automatic model retraining triggers based on regime detection, not calendar schedules

**Warning signs:**
- Model prediction error increases directionally over 4-6 weeks (slow drift, not sudden break)
- Correlation between agent predictions suddenly drops or flips sign (agents disagreeing on regime)
- The VIX or implied volatility moves to a new range and stays there for >10 trading days
- Cross-asset correlations break from historical patterns (e.g., stocks and bonds both falling)
- Ensemble weights that were stable for months begin oscillating wildly

**Phase to address:**
- **Backtesting Framework phase** — must include regime-stratified validation and multi-regime testing
- **Macroeconomic Agent phase** — this agent should own regime detection as a core capability
- **Ensemble Engine phase** — must support dynamic, regime-conditioned weighting
- **All Agent phases** — each agent must document which regimes it was validated for

---

### Pitfall 5: Coordination Overhead Collapse — N² Complexity Trap

**What goes wrong:**
As the number of agents increases, coordination overhead grows superlinearly until the system spends more time on inter-agent communication than on actual analysis. With 5 agents (technical, fundamental, sentiment, macro, ensemble), the problem has ~25x coordination complexity of a single-agent system. Throughput collapses, response latency becomes unusable, and the system cannot keep pace with market event frequency.

**Why it happens:**
- Each agent must share context with every other agent — in a fully connected topology, that's N(N-1)/2 communication channels
- Context passing includes full conversation history, intermediate analysis, and data snapshots — this grows O(N × T) where N is agents and T is tokens per exchange
- Agents waiting for other agents' outputs before proceeding creates cascading blocking delays
- LLM inference is already slow (seconds per response); N agents running sequentially multiplies latency by N
- The "bandwidth bottleneck": writing and reading shared context from a central store becomes the critical path
- Re-running the full pipeline for every new market event is wasteful when most events don't require all agents

**How to avoid:**
- Use a hub-and-spoke orchestration pattern (central orchestrator + specialized agents) instead of fully-connected mesh — the orchestrator decides which agents need to communicate, not every agent talking to every other
- Implement "lazy agent evaluation": only invoke agents whose domain is relevant to the current market signal or prediction context
- Use parallel agent execution where agents' work is independent: technical and sentiment analysis can run simultaneously, while macro may need technical output
- Establish a shared context protocol with delta updates: agents only pass changes since last exchange, not full history
- Set hard latency budgets: if an agent takes >X seconds, use its previous output (stale but available) instead of blocking
- Consider "agent batching": batch market events over a short window and process them together rather than event-by-event

**Warning signs:**
- End-to-end prediction latency increases non-linearly as agents are added (O(N²) growth vs O(N))
- Agents frequently time out or return stale data
- The orchestrator's logs show agents spending more time reading/writing context than performing analysis
- CPU/memory consumption grows faster than agent count suggests it should (context copying overhead)
- A single slow agent (e.g., fundamental analysis requiring web scraping) blocks the entire pipeline

**Phase to address:**
- **Orchestration Framework phase** — must be designed with hub-and-spoke or equivalent efficient topology from day one; this is hard to retrofit
- **Infrastructure/Deployment phase** — must include agent-level monitoring for latency budgets

---

### Pitfall 6: Ensemble Weighting Failure — Averaging Away Signal

**What goes wrong:**
The ensemble layer combines agent outputs into a single prediction, but naive averaging or poorly calibrated weighting destroys the value of the multi-agent approach. The system becomes no better (or worse) than its single best agent, or the ensemble weights converge to a single agent, defeating the purpose of multi-agent architecture.

**Why it happens:**
- Simple averaging (equal weights) assumes all agents have equal predictive power at all times — they don't. In trending markets, the technical agent dominates; during earnings season, the fundamental agent matters more
- Weight optimization by past performance creates a "momentum trap": weights that worked last quarter are applied this quarter, but the market regime may have shifted
- Ensemble weights are optimized on the same data as agent training, causing overfitting to the ensemble level
- Agents that produce more extreme predictions (high conviction) dominate over calibrated agents that express uncertainty properly
- The system doesn't account for agent correlation: two highly correlated agents (e.g., sentiment and macro both heavily influenced by news) get double-counted weight
- Performance-based weighting causes a "rich get richer" cycle: the temporarily best agent gets more weight, makes the ensemble more reliant on it, and when it fails the ensemble fails

**How to avoid:**
- Use Bayesian model averaging with dynamic priors: weights reflect both historical performance AND current regime context
- Implement "agent correlation penalty": reduce combined weight for highly correlated agents
- Train ensemble weights using a completely separate time period from agent training (triple hold-out: train data → agent parameter tuning → ensemble weight tuning → final out-of-sample test)
- Include a "uncertainty-aware" weighting scheme: agents that express low confidence get downweighted automatically
- Use dynamic ensemble selection: for each prediction, select the subset of agents most relevant to the current market conditions rather than weighting all agents
- Periodically recalibrate ensemble weights on a rolling window, but with a "weight change budget" to prevent oscillation

**Warning signs:**
- Ensemble prediction is strongly correlated (>0.9) with a single agent's prediction (the others aren't contributing)
- Ensemble performance is worse than the best individual agent on hold-out data
- Weight distribution is highly skewed (one agent has >70% weight)
- Ensemble weights change dramatically between retraining periods (instability)
- Adding a new agent doesn't improve ensemble performance (it's either ignored or duplicates existing signal)

**Phase to address:**
- **Ensemble Engine phase** — must support dynamic, regime-aware, correlation-penalized weighting
- **Evaluation/Metrics phase** — must track agent contribution diversity, not just ensemble accuracy

---

### Pitfall 7: Point-in-Time Data Integrity Failure

**What goes wrong:**
The data pipeline feeds agents with "current" data that incorporates look-ahead bias through corporate actions, data revisions, and survivorship bias. Backtests show brilliant performance because the data the agents "saw" was cleaner and more complete than what would have been available at prediction time.

**Why it happens:**
- Stock databases include companies that existed at the time, but modern backtest feeds include all currently-existing tickers (survivorship bias — you only see companies that survived)
- Financial data (earnings, economic indicators) is routinely revised days/weeks/months after initial publication — naive pipelines store only the latest revision
- Corporate actions (splits, dividends, mergers, delistings) are applied retroactively in standard price feeds, creating prices that didn't exist at the time
- LLM training data includes information not known at the backtest date — a sentiment agent running on 2023 news may "know" what happened to the stock in 2024
- Different data vendors have different revision policies; mixing sources creates inconsistency in what "known at time T" means

**How to avoid:**
- Use only point-in-time (PIT) databases that archive data as of its original release timestamp — not as of when it was last revised
- Build a "data-as-of" layer: every query must specify both the instrument AND the timestamp of when the data was available
- Include survivorship-bias-free datasets: include delisted securities in training data
- For LLM agents doing historical analysis, anonymize entity names to prevent the model from using training-data knowledge of outcomes
- Implement "data freshness checks": flag when a data point's revision history shows it changed significantly after initial publication
- Maintain a "data provenance" chain: each agent's output includes the exact data snapshot it used, enabling audit

**Warning signs:**
- Backtest performance is significantly better on stocks that are still listed vs. those that later delisted
- Economic indicators used in backtests perfectly match final revised numbers rather than initial releases
- The fundamental analysis agent's financial ratios are suspiciously clean (real-world data has gaps, restatements, errors)
- Adding more historical years of data improves backtest performance (usually indicates overfitting, not genuine signal discovery)

**Phase to address:**
- **Data Pipeline phase** — this is the most critical phase; it must implement PIT infrastructure or the entire system is built on sand
- **Fundamental Agent phase** — must include data revision checks in its processing
- **Backtesting Framework phase** — must simulate data revision lags, not just use pristine data

---

### Pitfall 8: Agent Consensus Collapse — Herding Behavior

**What goes wrong:**
The multi-agent system exhibits emergent herding behavior where all agents converge to the same prediction, eliminating the diversity that made multi-agent useful. Instead of ensemble benefit, the system behaves like a single overconfident model. This is the "groupthink" problem in AI form.

**Why it happens:**
- Agents share a common data store and overlapping training data — they learn the same biases
- The orchestration pattern encourages consensus (agents are asked to "agree on a prediction" rather than "defend their independent analysis")
- Agents see each other's intermediate outputs before finalizing their own predictions, creating anchoring bias
- The ensemble weighting mechanism gives more weight to predictions that agree with the current consensus, creating a reinforcement loop
- If all agents use the same underlying LLM (e.g., all GPT-4o), any model-level bias propagates identically through all agents
- Agents optimized for "being correct" learn that deviating from consensus is penalized (accuracy-wise) while conforming is safe

**How to avoid:**
- Force independent analysis: agents must produce their initial prediction BEFORE seeing any other agent's output
- Use multi-model diversity: run different agent types on different LLM families (e.g., Claude for fundamental, Gemini for macro, GPT-4o for sentiment)
- Implement a "devil's advocate" agent whose output is excluded from the ensemble but whose disagreement triggers review
- Track "prediction entropy" over time: if entropy drops below a threshold, it signals herding and should trigger rebalancing
- Ensemble should penalize redundant predictions: if two agents produce identical outputs, their combined weight should be less than the sum of their individual weights
- Require agents to submit "dissenting opinions" when they disagree with the consensus — this preserves independent analysis in the record

**Warning signs:**
- Prediction variance across agents decreases steadily over time without a corresponding increase in accuracy
- Agent outputs cluster tightly around the ensemble mean (low standard deviation)
- The system is suddenly surprised by market events it "should have seen coming" (herding suppressed outlier signals)
- Retraining the ensemble doesn't change weight distribution much (weights ossified)
- Adding a new agent type doesn't increase prediction diversity

**Phase to address:**
- **Orchestration Framework phase** — must enforce independent-initial-prediction protocol
- **Ensemble Engine phase** — must track and penalize redundancy
- **All Agent phases** — must specify their underlying models to enable multi-model diversity strategy

---

### Pitfall 9: Evaluation Metric Gaming — Optimizing the Wrong Target

**What goes wrong:**
The system is optimized for metrics that are easy to measure (classification accuracy, mean absolute error, Sharpe ratio) but don't align with actual trading value — generating predictions that are accurate in aggregate but useless for decision-making (e.g., predicting direction correctly but being wrong on magnitude during critical moments).

**Why it happens:**
- Classification accuracy treats all correct predictions equally, but a correct "up" prediction during a crash is not useful nor is an incorrect "up" prediction during a crash catastrophic
- Sharpe ratio can be gamed by strategies that avoid losses (flat during bad times) without generating real alpha
- MSE/MAE penalizes large errors heavily, which causes models to converge to conservative predictions that miss big moves — the exact moves that generate P&L
- Walk-forward optimization often optimizes for "average" performance while ignoring tail-risk events
- Multi-agent systems multiply this problem: each agent optimizes its own proxy metric, and the ensemble optimizes another, creating a chain of misaligned incentives
- The system is evaluated on in-sample/out-of-sample splits that don't represent the market conditions where predictions matter most (volatility spikes, regime transitions)

**How to avoid:**
- Use trading-relevant metrics: Calmar Ratio (return / max drawdown), Profit Factor (gross profit / gross loss), and Win Rate conditioned on prediction confidence bands
- Implement "tail-event hold-out": specifically test the system on the 10% most volatile days, the 5% biggest gap openings, and periods of maximum drawdown
- Use asymmetric loss functions: penalize false positives during bear markets more than false negatives (the cost of being wrong is regime-dependent)
- Track "prediction calibration" not just accuracy: predictions labeled "80% confident" should be correct ~80% of the time across all confidence buckets
- Include a "null model baseline": the system must outperform a simple momentum strategy, not just a random classifier
- Use "realism filters": remove strategies that would have required perfect execution, impossible fills, or unrealistic leverage

**Warning signs:**
- The system has excellent Sharpe ratio (>2) but poor win rate (<45%) — it's benefiting from a few lucky calls that statistical significance testing would flag
- Confidence calibration is poor: high-confidence predictions are not more accurate than low-confidence ones
- The system performs well in "normal" market conditions but fails specifically during periods of high VIX or Fed meeting days
- Backtest metrics improve monotonically with model complexity (the simplest model should be the baseline, not the one that needs the most parameters)
- The system can't be explained in simple terms — "why did it make this prediction?" requires tracing through 50+ model parameters

**Phase to address:**
- **Backtesting Framework phase** — must include tail-event hold-out sets and asymmetric loss evaluation
- **Evaluation/Metrics phase** — must define primary and secondary metrics that align with real-world trading value
- **All Agent phases** — each agent's loss/objective function must be justified relative to the overall system goal

---

### Pitfall 10: Single-LLM Dependency — Model-Level Systemic Risk

**What goes wrong:**
All agents depend on the same underlying LLM provider (e.g., all agents use GPT-4o via API). When that provider has an outage, changes pricing, updates the model with different behavior, or introduces a policy change, the entire system collapses simultaneously. There's no graceful degradation — every agent fails at once.

**Why it happens:**
- It's convenient to use one provider for all agents — one API key, one SDK, one billing relationship
- The LLM itself doesn't signal that it changed; a model update from GPT-4o-0513 to GPT-4o-0820 might silently alter how the sentiment agent interprets financial news
- Provider outages affect all agents simultaneously; there's no hot-swap mechanism
- Pricing changes can make the system economically unviable overnight
- Latency degradation on the provider side affects all agents equally, amplifying coordination overhead

**How to avoid:**
- Design a model-agnostic agent interface from the start: each agent defines its required capabilities (reasoning strength, context window, function calling), not its model provider
- Implement a "model routing" layer that can switch between providers based on availability, cost, or latency
- Use multi-model diversity intentionally: run different agents on different model families so no single outage kills the whole system
- For each agent, designate a primary and fallback model with automated failover
- Implement "degraded mode": if the primary LLM is unavailable or too slow, agents fall back to simpler statistical models (ARIMA, logistic regression) that don't require LLM inference
- Before deploying an LLM update, run a regression test suite comparing the new model's outputs against a gold standard on historical predictions

**Warning signs:**
- All agents simultaneously degrade in accuracy (hints at model update, not individual agent issues)
- Agent latency spikes uniformly (provider-side degradation)
- A/B testing agent output shows systematic biases in all agents at the same time
- Cost per prediction suddenly changes across all agents
- Error rates across all agents increase simultaneously (provider API changes)

**Phase to address:**
- **Orchestration Framework phase** — must abstract model provider behind an adapter/layer
- **Infrastructure/Deployment phase** — must include multi-provider failover and degraded mode
- **All Agent phases** — must be testable with at least two different model providers

---

## Technical Debt Patterns

Shortcuts that seem reasonable but create long-term problems.

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Vectorized backtesting without point-in-time enforcement | Fast prototyping, simple code | Systematic look-ahead bias invalidates all backtest results, entire system's validation is worthless | Never — this single shortcut invalidates everything built on top |
| Hardcoded agent routing (Agent A always runs before Agent B) | Simple orchestration logic, no routing overhead | Cannot add new agent types without modifying orchestration; cannot parallelize independent agents | Only during initial prototype (Phase 0) — must be replaced before any validation |
| Single LLM provider for all agents | One API key, simpler dependency management | Single point of failure; model updates silently change all agent behavior simultaneously | Never for production — acceptable only for the first functional prototype |
| Equal-weight ensemble (simple average) | No training needed for ensemble layer | Destroys diversification benefit; underperforms best single agent; masks agent quality issues | Acceptable as baseline comparison, never as final ensemble method |
| No data versioning (overwrite latest data) | Simpler pipeline, less storage | Backtests cannot be reproduced; PIT integrity lost; audit trail nonexistent | Never — financial data pipelines must be reproducible |
| Agent outputs as plain text (no structured schema) | Maximum LLM flexibility, no parsing needed | Downstream agents must parse unstructured text; error-prone; no schema validation; hallucinations harder to detect | Never in production — acceptable during initial prototyping |
| No model versioning (overwrite agent prompts/configs) | Fast iteration, no config management | Cannot reproduce historical predictions; regression detection impossible; A/B testing across versions doesn't exist | Never once any evaluation is done |
| Shared memory with no access controls | Simple implementation, fast setup | Agents can read/write each other's intermediate states; data leakage; hallucination propagation | Acceptable only for single-developer prototyping |

---

## Performance Traps

Patterns that work at small scale but fail as usage grows.

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Synchronous sequential agent execution | Latency = sum of all agent latencies; adding an agent increases latency linearly | Parallel execution for independent agents; async orchestration | Breaks immediately with >2 agents — sequential execution multiplies every agent's latency |
| Full-history context passing | Context size grows O(N × T) unbounded; LLM context windows overflow; cost explodes | Delta updates; sliding window context; summarization of older exchanges | Breaks at ~100 exchanges between agents or when context exceeds 50% of model's context window |
| One agent per prediction call | Every prediction triggers all agents regardless of relevance | Lazy agent selection: only invoke agents relevant to current signal type | Breaks when number of agents exceeds 3-4 or prediction frequency exceeds daily |
| No caching of agent outputs | Same market data triggers recomputation by all agents on every run | Agent output caching with TTL based on data freshness; immutable computation results | Breaks at high-frequency prediction (sub-minute) or large symbol universe (>100 tickers) |
| Monolithic data pipeline (one pipeline for all agents) | All agents delayed by the slowest data source; cannot add new sources independently | Separate data pipelines per agent domain; stream processing for real-time data | Breaks when agent count exceeds 3 or data source count exceeds 3 |
| LLM-per-tick processing | Every market data tick invokes expensive LLM inference; cost linear in tick frequency | Downsample data to meaningful intervals (e.g., 1min OHLCV instead of tick data); batch events | Breaks immediately on any liquid market (thousands of ticks/min) |
| Collecting all agent outputs before first prediction | No partial results available; slowest agent determines overall latency | Streaming ensemble: emit preliminary predictions as each agent finishes; refine as more agents report | Breaks with >2 agents or when any agent takes >1s |

---

## Security Mistakes

Domain-specific security issues beyond general web security.

| Mistake | Risk | Prevention |
|---------|------|------------|
| Exposing raw agent reasoning to users | Adversarial users can reverse-engineer prediction strategies; prompt-injection via shared context | Never expose inter-agent communication or raw LLM outputs directly; expose only finalized predictions with confidence bands |
| Memory poisoning via data store | Attacker injects malicious data into shared vector DB, corrupting ALL agents' future predictions | Input validation on all ingested data; air-gap between external data and agent internal state; anomaly detection on inserted embeddings |
| Tool misuse via deceptive agent prompts | Attacker exploits prompt injection to make an agent misuse trading APIs or data sources | Restrict tool access per agent; implement tool-use logging and anomaly detection; never give agents direct write access to external systems |
| Communication channel attack | Attacker intercepts or manipulates agent-to-agent messages, injecting false signals | Encrypt inter-agent communication; sign all messages; validate message integrity at the orchestrator level |
| Privilege escalation via agent permissions | Weak ACLs let a compromised sentiment agent access the fundamental agent's private data sources | Implement least-privilege agent permissions; agents should only access data sources they need; all data access should be auditable |

---

## Integration Gotchas

Common mistakes when connecting to external services.

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Market data feeds (Yahoo Finance, Polygon, Quandl) | Using most recent data revision instead of point-in-time snapshots; not accounting for splits/dividends | Use PIT-specific endpoints or append `.shift(1)` to all computed features; use adjusted prices only for returns, raw for signals |
| LLM APIs (OpenAI, Anthropic, Gemini) | All agents share one API key and one model; no failover; no cost tracking per agent | Per-agent API keys with cost allocation; model routing with automatic failover; implement "circuit breaker" on cost spikes |
| News/sentiment sources (News API, Reddit, Twitter) | Not filtering for market hours vs. after-hours; news timestamp confusion | Normalize all timestamps to exchange timezone; separate pre-market, during-market, and after-hours analysis |
| Economic indicators (FRED, Bloomberg) | Using revised data as if it were available at prediction time | Use "vintage" data (data as first released); track revision history for every economic series |
| SEC filings (EDGAR) | Parsing only the most recent filing; missing material events between filings | Track filing dates, not just report dates; monitor 8-K filings for material events between quarterly reports |

---

## UX Pitfalls

Common user experience mistakes in this domain.

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Black-box predictions with no explanation | User cannot trust or act on predictions; treats system as unreliable crystal ball | Provide prediction rationale with specific evidence per agent type; show agent agreement/disagreement visually |
| Overconfident single-number predictions | User treats a probabilistic prediction as deterministic; acts on a 60% confidence as if it's 90% | Always display confidence bands, probability distributions, or scenario analysis — never single price targets |
| No prediction freshness indicator | User acts on stale prediction; doesn't know the market has moved | Clear timestamp on every prediction; "as of" labels; degrade prediction confidence over time automatically |
| Information overload with all agent outputs | User overwhelmed by 4+ agent analyses; can't distinguish signal from noise | Show summary (ensemble prediction + confidence) first; drill-down into agents only on demand |
| False precision in outputs | User thinks "AAPL will reach $198.47" is a real prediction when it's just a point estimate from a noisy process | Round all outputs to meaningful precision; show ranges not points; use qualitative as well as quantitative predictions |

---

## "Looks Done But Isn't" Checklist

Things that appear complete but are missing critical pieces.

- [ ] **Data Pipeline:** Often missing point-in-time data integrity. Verify by running a test query that checks whether data "as of Jan 1, 2020" matches the data that would have been available that day (not current revisions of 2020 data).
- [ ] **Backtesting Framework:** Often missing look-ahead bias enforcement. Verify by introducing a known-bad strategy that uses future data — the framework should flag it, not accept it.
- [ ] **Backtesting Framework:** Often missing survivorship bias adjustment. Verify by checking whether delisted securities were included in historical training data.
- [ ] **Agent Output Schema:** Often missing source citations. Verify that every numerical claim includes a document reference, URL, or API query ID — not just a number.
- [ ] **Ensemble Weighting:** Often missing regime awareness. Verify by testing ensemble performance separately on bull, bear, and high-volatility regimes — if weights are fixed, it won't adapt.
- [ ] **Orchestration:** Often missing model-agnostic routing. Verify by swapping one agent's underlying LLM — the system should handle it without code changes.
- [ ] **Evaluation Metrics:** Often missing tail-event hold-out testing. Verify by running the system on the 10% most volatile trading days — performance should not degrade catastrophically.
- [ ] **Data Freshness:** Often missing "data-as-of" tracking in agent outputs. Verify each prediction is stamped with the most recent data timestamp used.
- [ ] **Confidence Calibration:** Often missing. Verify by binning predictions by confidence level (e.g., 60-70%, 70-80%, etc.) and checking that actual accuracy matches each bin's midpoint.
- [ ] **Regime Detection:** Often missing from early system versions. Verify no training/simulation is done without at least a basic regime classifier running alongside.

---

## Recovery Strategies

When pitfalls occur despite prevention, how to recover.

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Backtest overfitting discovered | MEDIUM | (1) Freeze all parameter tuning; (2) Implement CPCV or stricter validation; (3) Walk-forward retrain from scratch with new validation protocol; (4) Compare old vs new predictions, discard overfit models |
| Temporal data leakage detected | HIGH | (1) Audit all data pipeline timestamps; (2) Implement PIT data layer; (3) Re-run all backtests; (4) Re-validate all agent training — may invalidate months of work |
| Hallucination cascade identified | MEDIUM | (1) Trace propagation path to identify source agent; (2) Add verification agent or tool-use contracts to that agent; (3) Re-run affected analyses; (4) Audit other agents for acceptance of the hallucinated fact |
| Market regime shift degrades system | LOW (if planned) / HIGH (if not) | (1) Execute regime shift procedure: retrain regime-specific models on post-shift data; (2) If no procedure exists: retrain all agents on rolling window that excludes pre-shift data; (3) Implement regime detection if not already present |
| Single LLM provider outage | LOW (with failover) / HIGH (without) | (1) Fail over to secondary provider; (2) If no failover: switch to degraded mode (statistical fallback models); (3) Implement model routing layer post-recovery |
| Ensemble weighting ossification | LOW | (1) Force weight reset to equal weighting; (2) Re-train ensemble with new weight change budget and diversity penalty; (3) Verify diversity metrics are within healthy range |
| Evaluation metric gaming discovered | MEDIUM | (1) Add tail-event hold-out and asymmetric loss to evaluation; (2) Re-score all models on new metrics; (3) Adjust agent training objectives if needed |

---

## Pitfall-to-Phase Mapping

How roadmap phases should address these pitfalls.

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Backtest Overfitting | Backtesting Framework phase must enforce CPCV; Ensemble Engine phase must use separate validation data | Run PBO test on ensemble; verify Deflated Sharpe Ratio < 0.05 probability of false discovery |
| Temporal Data Leakage | Data Pipeline phase must implement PIT layer; Orchestration phase must enforce temporal ordering | Inject known-future data into pipeline; verify system rejects it; use Freqtrade lookahead-analysis or equivalent |
| Hallucination Cascade | Orchestration Framework must include verification agent; each agent must have structured output contracts with source citations | Run adversarial test: feed system a document with known fabricated numbers; verify downstream agents do not amplify them |
| Market Regime Invalidation | Macroeconomic Agent must include regime detection; Ensemble Engine must support dynamic weighting | Test on three distinct market regimes (bull, bear, high-vol); verify performance metrics do not collapse in any regime |
| Coordination Overhead | Orchestration Framework must use hub-and-spoke topology with lazy agent evaluation | Measure end-to-end latency with 2 agents, then 5 agents; verify growth is sub-linear (not O(N²)) |
| Ensemble Weighting Failure | Ensemble Engine must include correlation penalty and regime-aware weighting | Compare ensemble accuracy vs best single agent; verify ensemble beats best agent by statistically significant margin |
| PIT Data Integrity Failure | Data Pipeline phase must implement PIT storage and data-as-of queries | Query data as-of Jan 2020; verify it does NOT include Apr 2020 corporate actions or earnings revisions |
| Agent Consensus Collapse | Orchestration Framework must enforce independent-initial-prediction protocol | Measure prediction entropy (variance across agents); verify it stays above a minimum threshold over rolling 30-day window |
| Evaluation Metric Gaming | Backtesting Framework must include tail-event hold-out and asymmetric loss functions | Run system on volatile-period subset; verify performance degradation is within tolerance (not catastrophic) |
| Single-LLM Dependency | Orchestration Framework must abstract model provider behind adapter | Swap every agent's model provider; verify no code changes are needed and predictions maintain quality within tolerance |

---

## Sources

- Bailey, D.H., et al. "Statistical Overfitting and Backtest Performance" — SSRN 2507040. PBO framework and Deflated Sharpe Ratio. Confidence: HIGH (peer-reviewed).
- Arian, H.R., et al. "Backtest Overfitting in the Machine Learning Era" (2024) — SSRN 4686376. CPCV comparison, walk-forward vs CPCV, synthetic controlled environment. Confidence: HIGH (peer-reviewed).
- SBAI (Standards Board for Alternative Investments) — "Backtesting: Key Questions for Investors to Ask" (2020). Overfitting bias, data mining bias. Confidence: HIGH (industry standard body).
- Lopez de Prado, M. "Advances in Financial Machine Learning" (Wiley, 2018). Framework for backtest overfitting prevention, combinatorial purged CV. Confidence: HIGH.
- Joshi, S. "Architectures and Challenges of AI Multi-Agent Frameworks for Financial Services" (2025). Challenges of multi-agent AI in finance. Confidence: HIGH (peer-reviewed journal).
- OWASP Agentic Security Initiative — MAESTRO Framework. Cascading hallucination attacks, memory poisoning, tool misuse. Confidence: HIGH.
- Glasserman, P. & Lin, C. "Assessing Look-Ahead Bias in Stock Return Predictions Generated By GPT Sentiment Analysis" — Columbia University. Entity anonymization for LLM look-ahead detection. Confidence: HIGH (academic).
- Chaos Labs / LangChain — "Multi-Agent System for Prediction Market Resolution." AI Oracle Council architecture. Confidence: MEDIUM (vendor case study, alpha stage).
- FinThink — "An LLM-based Multi-agent System for Financial Reasoning" (ICLR 2026). Adaptive Markets Hypothesis grounding, STL prompt protocol. Confidence: HIGH (peer-reviewed).
- ProCap Financial / Kalshi — Partnership for prediction market data in AI-agent research. Confidence: MEDIUM (press release).
- Bhaumik, S. (Databricks) — "Multi-Agent Orchestration Patterns." Complexity curve, race conditions in credit scoring. Confidence: HIGH (industry presentation).
- ReputAgent — "Hallucination Propagation" failure mode analysis. Mutual reinforcement, elaboration, citation chains. Confidence: HIGH (industry research).
- Colorcon Ventures — "Agentic AI: Common Failure Patterns." Coordination breakdown, context loss. Confidence: HIGH.

---

*Pitfalls research for: Multi-Agent Financial Market Prediction System*
*Researched: 2026-06-13*
