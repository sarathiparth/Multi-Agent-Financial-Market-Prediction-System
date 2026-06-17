# Phase 6: Backtesting Framework - Context

**Gathered:** 2026-06-17
**Status:** Ready for planning

<domain>
## Phase Boundary

A backtesting framework that validates prediction accuracy against historical data. Replays the full prediction graph (ingest → agents → ensemble → risk_check) across historical windows with Combinatorial Purged Cross-Validation, computes standard performance metrics (Sharpe, MaxDD, Calmar, Win Rate, Profit Factor), provides point-in-time enforcement, survivorship-bias-aware data access, integrated risk assessment (volatility, VaR, position sizing), and confidence calibration validation. Covers BACK-01 through BACK-06.

</domain>

<decisions>
## Implementation Decisions

### Walk-Forward Execution Model (BACK-01)
- **D-01:** Full graph replay — for each historical window, execute the complete prediction graph (ingest→agents→ensemble→risk_check) with date-appropriate data. Most accurate, uses real execution path.
- **D-02:** Window slicing delegated to planner/researcher — use standard CPCV practice with fixed calendar windows.
- **D-03:** Prerequisites: pre-computed indicators must exist in DB for the backtest date range + at least one agent must be registered. No optimized weights required.
- **D-04:** Results stored in new `backtest_results` and `backtest_cycle_results` TimescaleDB tables — queryable for reports and cross-backtest analysis.

### CPCV Fold Strategy (BACK-01)
- **D-05:** Standard CPCV with ~50-200 combinations (N choose K). Matches López de Prado's recommendations.
- **D-06:** Purge gap = 20 observations — matches ensemble engine warm-up period (Phase 5 D-06).
- **D-07:** Embargo period = 20 observations — same as purge gap for consistency.
- **D-08:** Full CPCV is the default mode. `--quick` flag runs simpler sequential walk-forward for fast iteration (same purge/embargo gaps, no CPCV permutations).

### Risk Assessment Methodology (BACK-05)
- **D-09:** Historical rolling 20-day volatility — standard deviation of log returns over a 20-trading-day window. Uses existing OHLCV data.
- **D-10:** Value-at-Risk via historical simulation — percentile of historical returns distribution (95% VaR = 5th percentile). No distribution assumptions.
- **D-11:** Position sizing via volatility-based sizing — position size inversely proportional to volatility (target 2% daily portfolio risk: position = 2% / volatility).

### CLI Interface Design
- **D-12:** Single `backtest run` command (Typer subcommand, consistent with existing `predict`).
- **D-13:** CLI flags: `--ticker`, `--start`, `--end`, `--quick`, `--folds N`, `--purge N`, `--embargo N`, `--save`.
- **D-14:** Output format: summary table (Sharpe, MaxDD, Calmar, Win Rate, Profit Factor) + per-window breakdown table on CLI. Full detail persisted to DB when `--save` is used.

### Survivorship Bias & Data Sources (BACK-04)
- **D-15:** Defer to researcher — investigate available survivorship-bias-free data sources and feasibility within project constraints.
- **D-16:** Backtest data access abstracted behind a `BacktestDataSource` protocol from day one (same pattern as Phase 1 `DataSource` protocol). Initial implementation wraps yfinance + existing indicators table. Future survivorship-bias-free data sources implement the same protocol.

### Calibration Validation (BACK-06)
- **D-17:** Decile-based confidence bins (10 bins: 0-10, 10-20, ..., 90-100).
- **D-18:** Calibration table integrated into `backtest run` summary output — not a separate command. Shows: confidence bin, prediction count, actual accuracy, calibration error (accuracy - confidence).

### the agent's Discretion
- Window slicing specifics (fixed calendar windows, rolling expansion, etc.) — researcher to determine standard CPCV practice
- Survivorship-bias-free data sourcing approach — researcher to investigate available options
- Internal structure of backtest result tables (schema details)
- Exact CPCV N and K values within the ~50-200 combo range
- Per-window breakdown output formatting details
- Error handling for specific backtest failure modes
- Risk assessment integration with the existing risk_check_node in the graph

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements & Roadmap
- `.planning/ROADMAP.md` §Phase 6 — Goal, success criteria, and phase boundaries
- `.planning/REQUIREMENTS.md` §Backtesting — BACK-01 through BACK-06

### Prior Phase Decisions
- `.planning/phases/05-ensemble-engine/05-CONTEXT.md` — Ensemble decisions (warm-up 20 cycles D-06, weight optimization D-02/D-03, audit trail format D-15..D-20)
- `.planning/phases/01-core-cli/01-CONTEXT.md` — Point-in-time data integrity (DATA-06), exchange calendar patterns
- `.planning/phases/02-orchestration-foundation/02-CONTEXT.md` — Graph wiring, blackboard schema, cycle persistence (ORCH-07)

### Existing Code — Graph & State
- `src/fin_prediction/orchestration/graph.py` — Node ordering, edge chain, how cycles execute and persist
- `src/fin_prediction/orchestration/blackboard.py` — `PredictionBlackboard`, `EnsembleResult`, `RiskAssessment` models
- `src/fin_prediction/orchestration/nodes/risk_check.py` — Stub to be replaced by Phase 6 risk assessment
- `src/fin_prediction/orchestration/nodes/ensemble.py` — Ensemble logic producing predictions that backtest evaluates
- `src/fin_prediction/orchestration/persistence.py` — `PredictionCycleRow`, `store_prediction_cycle()` for reference

### Existing Code — Data Access
- `src/fin_prediction/data/storage/engine.py` — `get_session()` async session factory
- `src/fin_prediction/data/models/indicators.py` — `IndicatorRow` model for reading pre-computed indicators
- `src/fin_prediction/config/settings.py` — Pydantic settings pattern (for backtest config extension)

### Existing Code — Patterns & Utilities
- `src/fin_prediction/orchestration/weight_optimizer.py` — `_triple_holdout_split` utility, potential reuse
- `src/fin_prediction/data/datasource.py` — `DataSource` Protocol pattern for backtest data abstraction (D-16)
- `src/fin_prediction/data/storage/repository.py` — Repository pattern for data access

### Existing Code — CLI
- CLI entry point (Typer) — pattern for adding `backtest` subcommand (location TBD — check `src/fin_prediction/cli/`)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `RiskAssessment` model — Already defined in `blackboard.py` with `volatility`, `value_at_risk`, `position_size` fields. Phase 6 replaces the zeroed values with real computations.
- `risk_check_node` stub — Already wired in the graph between `ensemble` and `output`. Phase 6 replaces the stub body with real logic.
- `_triple_holdout_split` in `weight_optimizer.py` — Existing train/val/test splitting logic that can be reused or adapted for CPCV fold generation.
- `DataSource` Protocol in `datasource.py` — Proven abstraction pattern (Phase 1) for `BacktestDataSource` protocol (D-16).
- `PredictionCycleRow` — Existing table with full `blackboard_snapshot` JSONB. Can be queried for historical prediction data.

### Established Patterns
- Graph node signature: `def node_name(state: PredictionBlackboard) -> dict` — risk_check replacement must follow this.
- `asyncio.run()` for sync/async bridge — Used by ingest, analysis, and persistence nodes. Risk assessment DB queries will use this pattern.
- Typer CLI subcommand pattern — Consistent with existing `ingest`, `predict` commands.
- Pydantic settings extension — New backtest settings can follow the `Settings` pattern in `config/settings.py`.

### Integration Points
- `risk_check_node` in graph — Replace stub body; signature and position stay the same.
- CLI — Add `backtest` subcommand alongside existing `ingest`/`predict` subcommands.
- `prediction_cycles` table — Source of historical prediction data for calibration validation (BACK-06).
- `indicators` hypertable — Source of historical OHLCV/indicator data for walk-forward replay.
- Weight optimizer — CPCV fold generation may reuse or adapt `_triple_holdout_split` logic.

</code_context>

<specifics>
## Specific Ideas

No specific references or examples discussed — open to standard approaches consistent with the decisions above.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 6-Backtesting Framework*
*Context gathered: 2026-06-17*
