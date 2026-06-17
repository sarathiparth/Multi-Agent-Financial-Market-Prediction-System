# Phase 6: Backtesting Framework - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-17
**Phase:** 6-Backtesting Framework
**Areas discussed:** Walk-forward execution model, CPCV fold strategy, Risk assessment methodology, CLI interface design, Survivorship bias & data sources, Calibration validation format

---

## Walk-Forward Execution Model

| Option | Description | Selected |
|--------|-------------|----------|
| Full graph replay (Recommended) | For each historical window, build a date-appropriate blackboard, run ingest→agents→ensemble→risk_check. Most accurate — real execution path. Slower but trustworthy. | ✓ |
| Ensemble-only replay | Skip ingest and agent phases — reuse pre-computed indicators from DB, run only ensemble+risk_check. Faster, assumes indicators already exist for all dates. | |
| Sampling approach | Run full cycles for a representative sample of dates rather than every date. Fastest but approximate — confidence bands become less reliable. | |

**User's choice:** Full graph replay (Recommended)

| Option | Description | Selected |
|--------|-------------|----------|
| Fixed calendar windows | N trading days per window (e.g., 63 ≈ 3 months), roll forward by M days (e.g., 21 ≈ 1 month). Predict held-out period, then advance. Matches standard walk-forward practice. | |
| Rolling expanding window | Start with minimum data (e.g., 2 years), predict next N days, then expand training set by N days and repeat. More data per iteration, slower as backtest progresses. | |
| You decide | Let the planner/researcher choose based on standard CPCV practice | ✓ |

**User's choice:** You decide — window slicing delegated to planner/researcher.

| Option | Description | Selected |
|--------|-------------|----------|
| Valid indicators + ≥1 agent registered | At minimum: pre-computed indicators must exist in DB for the backtest date range, and at least one agent must be registered (technical analyst). Backtest runs whatever prediction graph is live. | ✓ |
| Ensemble weights must have been optimized | Require an optimized weight set (from weight_optimizer.py) before backtesting — ensures the ensemble configuration being tested is the same one used in production. | |
| Completed production prediction cycles required | Backtest only runs on date ranges where production predictions already exist — purely evaluation, no replay. | |

**User's choice:** Valid indicators + ≥1 agent registered

| Option | Description | Selected |
|--------|-------------|----------|
| Backtest-specific DB table (Recommended) | New `backtest_results` and `backtest_cycle_results` tables in TimescaleDB. Stores the overall run config, per-window metrics, and individual prediction results. Queryable for reports and trend analysis. | ✓ |
| Filesystem artifact (JSON/Parquet) | Write results to a file in a backtest output directory. Simpler — no schema migrations. But not queryable for cross-backtest analysis. | |

**User's choice:** Backtest-specific DB table (Recommended)

---

## CPCV Fold Strategy

| Option | Description | Selected |
|--------|-------------|----------|
| Standard: (N choose K) with ~50-200 combos | Matches López de Prado's paper recommendations. Rigorous but computationally tractable. N=5 choose K=3 = 10 combos on the low end, N=8 choose K=4 = 70 combos. | ✓ |
| Heavy: 200-500 combos | More thorough but significantly slower. Useful for research papers or when compute isn't a constraint. | |
| You decide | Let the researcher determine appropriate N and K based on data frequency and expected observation count | |

**User's choice:** Standard: (N choose K) with ~50-200 combos

| Option | Description | Selected |
|--------|-------------|----------|
| 20 observations (Recommended) | Matches the ensemble engine's warm-up period (D-06 from Phase 5). Consistent — correlation matrix needs 20 cycles to stabilize, so purging 20 observations ensures clean separation. | ✓ |
| 63 observations (~3 months) | Conservative — covers most serial correlation in daily financial data. Safer but reduces available test data by ~3 months per fold. | |
| You decide | Let researcher determine based on data frequency and serial correlation estimates | |

**User's choice:** 20 observations (Recommended)

| Option | Description | Selected |
|--------|-------------|----------|
| Same as purge gap: 20 observations | Simpler — single constant for both. Maintains consistency and is easy to reason about. | ✓ |
| 0 — no embargo | With sequential walk-forward (non-CPCV overlapping), embargo is less critical. | |
| You decide | Let the researcher determine based on CPCV literature best practices | |

**User's choice:** Same as purge gap: 20 observations

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — default is full CPCV with --quick flag for simple walk-forward | Full CPCV is the gold standard and default. --quick runs simpler sequential walk-forward. Same purge/embargo gaps. | ✓ |
| CPCV only — no quick mode | One rigorous mode. Simpler code and documentation. User configures number of folds. | |

**User's choice:** Yes — default is full CPCV with --quick flag for simple walk-forward

---

## Risk Assessment Methodology

| Option | Description | Selected |
|--------|-------------|----------|
| Historical rolling 20-day volatility (Recommended) | Standard deviation of log returns over a 20-trading-day window. Simple, well-understood, uses existing OHLCV data. No external dependencies. | ✓ |
| EWMA | Gives more weight to recent observations — responds faster to changing volatility. | |
| GARCH(1,1) | Most sophisticated — models volatility clustering explicitly. Requires ARCH library dependency. | |

**User's choice:** Historical rolling 20-day volatility (Recommended)

| Option | Description | Selected |
|--------|-------------|----------|
| Historical simulation (Recommended) | Percentile of historical returns distribution (95% VaR = 5th percentile). No distribution assumptions. Most transparent. | ✓ |
| Parametric (variance-covariance) | Assumes normal distribution — VaR = mean - z × σ. Computationally trivial but underestimates tail risk. | |
| Monte Carlo simulation | Simulates thousands of return paths. Most comprehensive but slowest. | |

**User's choice:** Historical simulation (Recommended)

| Option | Description | Selected |
|--------|-------------|----------|
| Volatility-based sizing (Recommended) | Position size inversely proportional to volatility. Target 2% daily portfolio risk: position = 2% / volatility. Most common approach. | ✓ |
| Kelly Criterion | Kelly: f* = (bp - q) / b where b = odds, p = win prob. More aggressive. | |
| Fixed fraction | Simple constant fraction (e.g., 10% of capital per position). | |

**User's choice:** Volatility-based sizing (Recommended)

---

## CLI Interface Design

| Option | Description | Selected |
|--------|-------------|----------|
| Single `backtest run` command with flags (Recommended) | `backtest run --ticker AAPL --start 2024-01-01 --end 2024-12-31 [--quick] [--save]`. Similar to existing `predict` command. | ✓ |
| Subcommand group with run/report/calibrate | `backtest run`, `backtest report`, `backtest calibrate`. More structured but more commands. | |

**User's choice:** Single `backtest run` command with flags (Recommended)

| Option | Description | Selected |
|--------|-------------|----------|
| --quick, --folds N, --purge N, --embargo N, --save | Full control: --quick skips CPCV. --folds, --purge, --embargo override defaults. --save persists results to DB. | ✓ |
| --quick and --folds only | Minimum flags. Purge/embargo always use defaults (20). | |

**User's choice:** --quick, --folds N, --purge N, --embargo N, --save

| Option | Description | Selected |
|--------|-------------|----------|
| Summary table + per-window breakdown (Recommended) | Top-level summary (Sharpe, MaxDD, Calmar, Win Rate, Profit Factor) + per-window table with individual metrics. | ✓ |
| Just summary — full detail in saved report | CLI prints compact summary. --verbose for more detail. | |

**User's choice:** Summary table + per-window breakdown (Recommended)

---

## Survivorship Bias & Data Sources

| Option | Description | Selected |
|--------|-------------|----------|
| Acknowledge limitation for now | Test only on current ticker universe. Document the caveat. | |
| Minimum viable: backfill yfinance history | Start with current S&P 500 tickers, keep mapping of delisted ones. | |
| You decide | Let the researcher investigate available survivorship-bias-free data sources | ✓ |

**User's choice:** You decide — deferred to researcher investigation.

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — abstract data access behind a BacktestDataSource protocol (Recommended) | Define a `BacktestDataSource` protocol. Initial impl wraps yfinance + indicators. Future sources implement same protocol. | ✓ |
| No — wire directly to existing tables | Simpler initial implementation. Adding new backends later requires refactoring. | |

**User's choice:** Yes — abstract data access behind a BacktestDataSource protocol (Recommended)

---

## Calibration Validation Format

| Option | Description | Selected |
|--------|-------------|----------|
| Deciles (10 bins: 0-10, 10-20, ..., 90-100) (Recommended) | Standard calibration approach — 10 evenly-spaced bins. | ✓ |
| Quintiles (5 bins: 0-20, 20-40, ..., 80-100) | Fewer bins — more predictions per bin. | |
| Custom bands matching recommendation thresholds | Same breakpoints as Phase 5 recommendation mapping. | |

**User's choice:** Deciles (10 bins) (Recommended)

| Option | Description | Selected |
|--------|-------------|----------|
| Integrated into backtest run output (Recommended) | Calibration table part of the `backtest run` summary output. | ✓ |
| Separate `backtest calibrate` sub-report | Calibration as separate analysis after backtest. | |

**User's choice:** Integrated into backtest run output (Recommended)

---

## the agent's Discretion

- Window slicing specifics (fixed calendar windows, rolling expansion) — researcher to determine
- Survivorship-bias-free data sourcing approach — researcher to investigate
- Internal schema of backtest result tables
- Exact CPCV N and K values within ~50-200 combo range
- Per-window breakdown output formatting
- Error handling for backtest failure modes
- Risk assessment integration with risk_check_node

## Deferred Ideas

None.
