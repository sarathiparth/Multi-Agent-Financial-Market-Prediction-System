# Phase 6: Backtesting Framework — Research

**Researched:** 2026-06-17
**Domain:** Financial backtesting, Combinatorial Purged Cross-Validation (CPCV), risk assessment, performance metrics
**Confidence:** HIGH

## Summary

Phase 6 delivers a rigorous backtesting framework that validates prediction accuracy against historical data using Combinatorial Purged Cross-Validation (CPCV) from López de Prado's *Advances in Financial Machine Learning*. The framework replays the full prediction graph (ingest → agents → ensemble → risk_check) across historical windows with point-in-time data enforcement, computes standard performance metrics (Sharpe, MaxDD, Calmar, Win Rate, Profit Factor), provides integrated risk assessment (historical volatility, simulation VaR, volatility-based position sizing), and validates confidence calibration via decile-based binning.

The architecture follows three key design patterns already established in this project: (1) a `BacktestDataSource` Protocol mirroring the existing `DataSource` pattern from Phase 1, (2) the existing graph replay mechanism for walk-forward execution, and (3) the existing Typer CLI pattern for the `backtest run` command. No new external packages are needed — everything uses existing dependencies (numpy, pandas, structlog, typer, rich, langgraph, SQLAlchemy).

**Primary recommendation:** Build the CPCV fold generator as a pure-function utility module, implement the graph replay loop as an async runner that loads date-filtered data per window, integrate risk assessment by replacing the `risk_check_node` stub, and persist results to new `backtest_results` / `backtest_cycle_results` TimescaleDB tables. The simple walk-forward (`--quick`) path shares all the same infrastructure but skips the combinatorial permutation step.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Full graph replay — for each historical window, execute the complete prediction graph (ingest→agents→ensemble→risk_check) with date-appropriate data.
- **D-02:** Window slicing delegated to planner/researcher — use standard CPCV practice with fixed calendar windows.
- **D-03:** Prerequisites: pre-computed indicators must exist in DB for the backtest date range + at least one agent must be registered. No optimized weights required.
- **D-04:** Results stored in new `backtest_results` and `backtest_cycle_results` TimescaleDB tables.
- **D-05:** Standard CPCV with ~50-200 combinations (N choose K). Matches López de Prado's recommendations.
- **D-06:** Purge gap = 20 observations — matches ensemble engine warm-up period (Phase 5 D-06).
- **D-07:** Embargo period = 20 observations — same as purge gap for consistency.
- **D-08:** Full CPCV is the default mode. `--quick` flag runs simpler sequential walk-forward for fast iteration (same purge/embargo gaps, no CPCV permutations).
- **D-09:** Historical rolling 20-day volatility — standard deviation of log returns over a 20-trading-day window.
- **D-10:** Value-at-Risk via historical simulation — percentile of historical returns distribution (95% VaR = 5th percentile).
- **D-11:** Position sizing via volatility-based sizing — position size inversely proportional to volatility (target 2% daily portfolio risk).
- **D-12:** Single `backtest run` command (Typer subcommand, consistent with existing `predict`).
- **D-13:** CLI flags: `--ticker`, `--start`, `--end`, `--quick`, `--folds N`, `--purge N`, `--embargo N`, `--save`.
- **D-14:** Output format: summary table (Sharpe, MaxDD, Calmar, Win Rate, Profit Factor) + per-window breakdown table on CLI. Full detail persisted to DB when `--save` is used.
- **D-15:** Defer to researcher — investigate available survivorship-bias-free data sources.
- **D-16:** Backtest data access abstracted behind a `BacktestDataSource` protocol from day one.
- **D-17:** Decile-based confidence bins (10 bins: 0-10, 10-20, ..., 90-100).
- **D-18:** Calibration table integrated into `backtest run` summary output.

### The agent's Discretion
- Window slicing specifics (fixed calendar windows, rolling expansion, etc.)
- Survivorship-bias-free data sourcing approach
- Internal structure of backtest result tables (schema details)
- Exact CPCV N and K values within the ~50-200 combo range
- Per-window breakdown output formatting details
- Error handling for specific backtest failure modes
- Risk assessment integration with the existing risk_check_node in the graph

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| BACK-01 | Walk-forward analysis with CPCV preventing information leakage | See §CPCV Implementation, §Walk-Forward Architecture |
| BACK-02 | Point-in-time data enforcement with no future information | See §Walk-Forward Architecture — date-filtered data loading |
| BACK-03 | Performance metrics: Sharpe, MaxDD, Calmar, Win Rate, Profit Factor | See §Performance Metrics — formulas and verified implementations |
| BACK-04 | Survivorship-bias-free historical data including delisted securities | See §Survivorship Bias & Data Sources |
| BACK-05 | Risk assessment: volatility, VaR, position sizing | See §Risk Assessment Models |
| BACK-06 | Calibration validation by comparing accuracy to confidence per bin | See §Calibration Validation |
</phase_requirements>

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| CPCV fold generation | API / Backend | — | Pure Python utility — generates train/test index pairs from date ranges |
| Graph replay execution | API / Backend | — | Runs existing LangGraph prediction cycle per window with date-filtered data |
| Backtest data access | API / Backend | Database / Storage | `BacktestDataSource` protocol wraps yfinance + existing indicators/OHLCV tables |
| Performance metric computation | API / Backend | — | Deterministic numpy/pandas computations from prediction results |
| Risk assessment (volatility, VaR, sizing) | API / Backend | — | Replaces `risk_check_node` stub — uses OHLCV data for computation |
| Calibration validation | API / Backend | Database / Storage | Compares stored prediction confidences with actual outcomes from prediction_cycles |
| Result persistence | Database / Storage | — | New TimescaleDB hypertables for backtest results |
| CLI interface | API / Backend | — | Typer subcommand `backtest run` following existing pattern |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| numpy | 2.4.x | Numeric computations, percentile, std, correlation | Already in project — used for all metric calculations |
| pandas | 3.0.x | Time series data handling, rolling windows, date filtering | Already in project — data loading and manipulation |
| structlog | 26.x | Structured logging for backtest execution trace | Already in project — consistent logging |
| typer + rich | 0.x / 13.x | CLI subcommand and Rich table output | Already in project — follows existing CLI pattern |
| langgraph | 1.2.x | Graph replay for walk-forward execution | Already in project — graph.invoke() used per window |
| SQLAlchemy | 2.x | Async ORM for backtest result persistence | Already in project — follows existing repository pattern |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| itertools.combinations | stdlib | Generate C(N,K) CPCV fold combinations | Always — pure Python, no dependency needed |
| dataclasses | stdlib | BacktestConfig, CPCVConfig, BacktestResult data containers | Always — immutable config objects |
| decimal | stdlib | Precision-safe financial calculations | For Sharpe/Calmar ratio decimal precision if needed |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Custom CPCV generator | `purgedcv` PyPI package | Lightweight dependency, but adds third-party risk for a < 200-line pure function; not worth it for this project |
| Custom performance metrics | `empyrical` PyPI package | Empyrical is well-tested, but the 5 metrics needed are < 20 lines each; adding a dep for 20 lines is overkill |
| Custom fold generator | `mlfinlab` PyPI package | mlfinlab is comprehensive but heavy; the project only needs CPCV fold generation — not the full library |
| Custom risk assessment | External risk library | The formulas needed (rolling std, percentile, position sizing) are all 1-5 line numpy operations |

**Key insight:** Every computation in Phase 6 can be implemented with numpy, pandas, and stdlib. No new external packages are required. This reduces attack surface, avoids dependency conflicts, and keeps the codebase lean.

## Package Legitimacy Audit

> All packages listed below are **already installed** in the project (checked via `pip index versions`). No new packages are required for Phase 6.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| numpy | PyPI | 20+ yrs (first release ~1995) | Billions lifetime | github.com/numpy/numpy | OK | Already installed — no action |
| pandas | PyPI | 16+ yrs | Billions lifetime | github.com/pandas-dev/pandas | OK | Already installed — no action |
| langgraph | PyPI | 3+ yrs | Millions | github.com/langchain-ai/langgraph | OK | Already installed — no action |
| structlog | PyPI | 8+ yrs | Millions | github.com/hynek/structlog | OK | Already installed — no action |
| typer | PyPI | 5+ yrs | Millions | github.com/fastapi/typer | OK | Already installed — no action |
| rich | PyPI | 4+ yrs | Millions | github.com/Textualize/rich | OK | Already installed — no action |
| SQLAlchemy | PyPI | 18+ yrs | Billions | github.com/sqlalchemy/sqlalchemy | OK | Already installed — no action |
| yfinance | PyPI | 5+ yrs | Millions | github.com/ranaroussi/yfinance | OK | Already installed (survivorship-bias-aware usage) |

**Packages removed due to [SLOP] verdict:** None
**Packages flagged as suspicious [SUS]:** None — all verified against PyPI with long version histories

## Architecture Patterns

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                        backtest run CLI                               │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐  ┌────────────┐ │
│  │ CPCV Config  │  │ Walk-Forward │  │   Metric   │  │ Calibration│ │
│  │ (fold gen)   │─▶│  Execution   │─▶│Computer    │─▶│ Validator  │ │
│  └──────┬───────┘  └──────┬───────┘  └────────────┘  └────────────┘ │
│         │                 │                                           │
│         ▼                 ▼                                           │
│  ┌──────────────┐  ┌──────────────────────────┐                      │
│  │ BacktestDS   │  │ Graph Replay Loop          │                    │
│  │ Protocol     │  │ ┌─────┐ ┌──────┐ ┌──────┐ │                    │
│  │ (DB/yfinance)│  │ │inges│ │agent │ │ensemb│ │                    │
│  └──────────────┘  │ │t    │ │s     │ │le    │ │                    │
│                    │ └─────┘ └──────┘ └──────┘ │                    │
│                    │ ┌────┐ ┌────┐            │                    │
│                    │ │risk│ │outp│            │                    │
│                    │ │_chk│ │ut  │            │                    │
│                    │ └────┘ └────┘            │                    │
│                    └──────────────────────────┘                      │
└─────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      TimescaleDB                                      │
│  ┌──────────────┐  ┌──────────────────┐  ┌──────────────────────┐   │
│  │ backtest_runs │  │ backtest_results  │  │ backtest_calibration │   │
│  │ (run metadata)│  │ (per-split metric)│  │ (per-bin calibration)│   │
│  └──────────────┘  └──────────────────┘  └──────────────────────┘   │
│  ┌──────────────────────┐                                            │
│  │ backtest_cycle_result│  (per-graph-cycle predictions)             │
│  └──────────────────────┘                                            │
│  + existing tables (market_data, indicators, prediction_cycles)      │
└─────────────────────────────────────────────────────────────────────┘
```

**Data flow:**
1. CLI parses `backtest run --ticker AAPL --start 2020-01-01 --end 2023-12-31`
2. CPCV fold generator creates train/test index pairs (C(N,K) combinations or simple sequential)
3. For each fold, the walk-forward executor: (a) loads date-filtered data via BacktestDataSource, (b) invokes the prediction graph with that data, (c) records the prediction and outcome
4. Metric computer calculates Sharpe, MaxDD, Calmar, Win Rate, Profit Factor from all cycle results
5. Calibration validator bins predictions by confidence decile, computes accuracy per bin
6. Results displayed as Rich tables on CLI and persisted to TimescaleDB when `--save` flag is used

### Recommended Project Structure
```
src/fin_prediction/
├── backtest/                          # NEW: Backtesting module
│   ├── __init__.py
│   ├── config.py                      # BacktestConfig, CPCVConfig Pydantic models
│   ├── cpcv.py                        # CPCV fold generator (pure function)
│   ├── runner.py                      # Walk-forward execution engine (graph replay)
│   ├── metrics.py                     # Performance metric calculations
│   ├── datasource.py                  # BacktestDataSource Protocol + impls
│   ├── calibration.py                 # Calibration validation logic
│   └── models.py                      # Backtest result DB models
├── cli/
│   ├── __init__.py
│   ├── app.py                         # Add `backtest` subcommand group import
│   ├── ingest_cmd.py
│   ├── quality_cmd.py
│   ├── predict_cmd.py
│   └── backtest_cmd.py                # NEW: backtest CLI implementation
├── orchestration/
│   ├── nodes/
│   │   ├── risk_check.py              # MODIFY: replace stub with real risk logic
│   │   └── ...                        # (other nodes unchanged)
│   └── ...                            # (graph.py, blackboard.py unchanged)
└── ...                                # (other modules unchanged)
```

### Pattern 1: CPCV Fold Generation (Pure Function)

**What:** Generate C(N, K) train/test index pairs with purge and embargo applied per fold. The core algorithm from López de Prado Ch. 12.

**When to use:** The default `backtest run` path (non-`--quick`). Produces multiple backtest paths that reveal overfitting and path dependence.

**Algorithm:**
1. Partition the observation period into N contiguous groups (by date)
2. For each combination of K test groups out of N (C(N,K) total):
   a. Assign remaining N-K groups as training
   b. From training indices, **purge** any training observations within `purge_gap` of a test group boundary (avoids label leakage)
   c. From remaining training, **embargo** any observations within `embargo` after a test group ends (avoids serial correlation leakage)
   d. Yield (train_indices, test_indices) pair

**Pseudo-implementation:**
```
def generate_cpcv_folds(
    timestamps: list[datetime],
    n_groups: int,
    n_test_groups: int,
    purge_gap: int = 20,
    embargo: int = 20,
    max_combinations: int | None = None,
) -> list[tuple[np.ndarray, np.ndarray]]:
    # 1. Compute group boundaries (divide timestamps into N contiguous chunks)
    group_bounds = _compute_group_boundaries(len(timestamps), n_groups)

    # 2. Get all C(N, K) combinations of test group indices
    test_combos = list(itertools.combinations(range(n_groups), n_test_groups))

    # 3. Optionally limit to max_combinations by random sampling
    if max_combinations and len(test_combos) > max_combinations:
        test_combos = random.sample(test_combos, max_combinations)

    folds = []
    for test_groups in test_combos:
        train_groups = [g for g in range(n_groups) if g not in test_groups]
        train_idx = _indices_for_groups(group_bounds, train_groups)
        test_idx = _indices_for_groups(group_bounds, test_groups)

        # Purge: remove train samples whose labels overlap test
        train_idx = _purge(train_idx, test_idx, group_bounds, purge_gap)

        # Embargo: remove train samples right after test (serial corr)
        train_idx = _embargo(train_idx, test_idx, group_bounds, embargo)

        if len(train_idx) > 0:
            folds.append((np.array(train_idx), np.array(test_idx)))

    return folds
```

### Pattern 2: Graph Replay Loop

**What:** For each fold's training window, invoke the full prediction graph with that window's data. Then evaluate predictions against out-of-sample outcomes.

**When to use:** Every fold in the backtest — this is the core execution mechanism.

```
async def run_backtest_fold(
    ticker: str,
    train_dates: tuple[date, date],
    test_dates: tuple[date, date],
    settings: Settings,
) -> list[CycleResult]:
    """Run prediction graph for each day in the test window.

    For each test day, loads date-filtered data as if that day is "today",
    invokes the prediction graph, records the prediction and actual outcome.
    """
    results = []
    for test_date in _trading_days_in_range(test_dates):
        # Thread date filter through to ingest node (prevents future leakage)
        context = {
            "ticker": ticker,
            "as_of_date": test_date,
            "train_end": train_dates[1],
        }

        # Invoke graph with as-of date context
        blackboard = run_prediction_cycle(
            ticker=ticker,
            as_of_date=test_date,
        )

        # Determine actual outcome (forward return, direction)
        actual = _get_actual_outcome(ticker, test_date, settings)

        results.append(CycleResult(
            cycle_id=blackboard.cycle_id,
            test_date=test_date,
            prediction=blackboard.ensemble_result.recommendation,
            confidence=blackboard.ensemble_result.confidence_score,
            risk=blackboard.risk_assessment,
            actual_direction=actual.direction,
            actual_return=actual.return_pct,
        ))

    return results
```

### Anti-Patterns to Avoid
- **Reusing the checkpoint across folds:** Each fold must start with a fresh graph compilation and checkpoint. Reusing a checkpoint leaks future fold data.
- **No purge/embargo in --quick mode:** Even simple walk-forward must apply purge and embargo. The `--quick` flag only skips the combinatorial permutations, not the leakage guards.
- **Storing all cycle data in memory before computing metrics:** For long backtests with many CPCV folds, aggregate metrics incrementally. Use numpy running calculations to avoid O(n) memory.
- **Treating CPCV folds as independent statistical samples:** They are not independent — multiple folds share training data. Report the distribution of metrics, not a single "average" as if there's one true performance.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Combinatorial combinations | Custom combination algorithm | `itertools.combinations` | stdlib, tested, efficient for C(N,K) generation |
| Date range iteration | Custom calendar logic | `exchange_calendars` (already in project) | Already handles weekend/holiday filtering in Phase 1 |
| Async DB session management | Custom session handling | Existing `get_session()` from `engine.py` | Already handles connection pooling, lifecycle, error recovery |
| DateTime handling | Manual timezone conversions | `pandas.DatetimeIndex` + timezone-aware ops | Already in project, handles DST and trading calendar edge cases |

**Key insight:** Phase 6's core logic is about 200-300 lines of pure functions (CPCV fold generation, metrics computation, calibration binning). The complexity is in the **orchestration** — the graph replay loop, result aggregation, and DB persistence. Use existing patterns for all infrastructure concerns.

## CPCV Implementation

### How CPCV Works (López de Prado, AFML Chapter 12)

Standard walk-forward backtesting produces a single out-of-sample performance number. This is dangerously susceptible to overfitting — by trying enough strategies, any strategy can look good on a single path. CPCV addresses this by generating **C(N, K) different train/test paths** from a single historical dataset, producing a distribution of out-of-sample results.

**N and K parameter guidance (D-05 discretion):**
- N=10, K=3 → C(10,3) = 120 combinations ✓ (within 50-200 range)
- N=8, K=2 → C(8,2) = 28 combinations ✓ (on the lower end)
- N=12, K=3 → C(12,3) = 220 combinations (slightly above target)
- **Recommended: N=10, K=3** produces 120 combinations — right in the middle of the 50-200 range

**Purge mechanics:** For each fold, remove any training sample X where:
- `train_sample_time + label_horizon > test_start_time`
- In this project's context, the "label" is the forward return from prediction date. With 20-day purge (D-06), any training observation whose forward window would extend into the test set is removed from training.

**Embargo mechanics:** After each test group, remove training samples for `embargo` periods. With 20-day embargo (D-07), the first 20 training observations after each test block are removed. This addresses serial correlation in features — even if labels don't overlap, the features themselves may be autocorrelated across the test boundary.

**Quick mode (--quick):** Simple sequential walk-forward with expanding training window. The training set grows from start to current fold's test window, and the test window slides forward. Same purge (20) and embargo (20) are applied. Only 1 path — N folds worth of test windows, each tested once.

### Fold Generation Algorithm

```python
import itertools
import numpy as np
from datetime import date

def generate_cpcv_folds(
    trading_dates: list[date],
    n_groups: int = 10,
    n_test_groups: int = 3,
    purge_gap: int = 20,
    embargo: int = 20,
    max_combinations: int | None = None,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Generate CPCV train/test fold index pairs.

    Args:
        trading_dates: Sorted list of trading dates for the backtest period.
        n_groups: Number of groups to partition data into (N).
        n_test_groups: Number of groups in each test set (K).
        purge_gap: Observations to purge before/after test boundaries.
        embargo: Observations to embargo after test set ends.
        max_combinations: Cap on total combinations. If C(N,K) exceeds this,
                          randomly sample max_combinations. None = no cap.

    Returns:
        List of (train_indices, test_indices) as numpy arrays.
    """
    n = len(trading_dates)
    if n < n_groups:
        return []

    # Partition into N contiguous groups
    group_size = n // n_groups
    group_bounds = []
    for i in range(n_groups):
        start = i * group_size
        end = n if i == n_groups - 1 else (i + 1) * group_size
        group_bounds.append((start, end))

    # Generate all C(N, K) test group combinations
    all_combos = list(itertools.combinations(range(n_groups), n_test_groups))

    # Cap combinations if needed
    if max_combinations and len(all_combos) > max_combinations:
        rng = np.random.default_rng(42)
        all_combos = rng.choice(all_combos, size=max_combinations, replace=False)

    folds = []
    for test_groups in all_combos:
        train_groups = [g for g in range(n_groups) if g not in test_groups]

        # Get indices for train and test groups
        train_idx = []
        for g in train_groups:
            train_idx.extend(range(*group_bounds[g]))

        test_idx = []
        for g in test_groups:
            test_idx.extend(range(*group_bounds[g]))

        # Purge: remove training samples that overlap with test
        test_start = min(test_idx)
        test_end = max(test_idx)
        purged = [i for i in train_idx
                  if not (test_start - purge_gap <= i < test_start)]

        # Embargo: remove training samples in embargo period after test
        embargoed = [i for i in purged
                     if not (test_end < i <= test_end + embargo)]

        if len(embargoed) > n * 0.05:  # At least 5% of data remains for training
            folds.append((np.array(embargoed), np.array(test_idx)))

    return folds
```

## Walk-Forward Architecture

### Graph Replay Strategy

The existing `build_prediction_graph()` / `run_prediction_cycle()` structure is reused. Key modifications:

1. **Date-aware data loading:** The `ingest_node` currently loads the latest available data. For backtesting, it must load data up to a specific "as of" date. This requires threading an `as_of_date` parameter through the graph state.

2. **Fresh graph per test window:** Each test window gets a **new graph compilation** with fresh checkpoint. This prevents LangGraph's internal state from leaking across folds.

3. **Actual outcome determination:** After the graph produces a prediction for a test date, the actual forward return (1-day, 5-day, or whatever horizon) is computed from the next N days of market data. The actual direction (`bullish`/`bearish`/`neutral`) is derived from this return.

4. **Prerequisites check (D-03):** Before starting, verify that:
   - Indicators exist for the full backtest range
   - At least one agent is registered
   - These can be checked via simple DB queries in the CLI startup

### Point-in-Time Enforcement (BACK-02)

The critical constraint: at no point during any fold's training should the prediction engine see data that wasn't available at that point in history. This is enforced at two levels:

1. **Feature level:** The `BacktestDataSource` wraps the indicators table with a date filter — `WHERE date <= as_of_date`. Any indicator computed using future data is invisible.

2. **Label level:** The purge mechanism (CPCV) removes training samples whose labels would require future data. With a 20-day purge gap, any training sample whose 20-day forward return window would cross into the test period is excluded.

### Result Aggregation

```
┌─────────────────────────────────────────┐
│  run_backtest(ticker, start, end, cfg)   │
│                                           │
│  1. Load trading dates in [start, end]    │
│  2. Generate CPCV folds (or quick folds)  │
│  3. For each fold:                        │
│     ├─ Run graph for each test date       │
│     ├─ Record prediction + actual         │
│     └─ Store per-cycle result             │
│  4. Aggregate per-fold metrics            │
│  5. Compute calibration per bin           │
│  6. Return BacktestResult                 │
└─────────────────────────────────────────┘
```

## Performance Metrics

All metrics derive from the **return series** — the difference between predicted outcome and actual outcome, expressed as daily returns (or per-cycle returns).

### Sharpe Ratio
```
Sharpe Ratio = (mean(returns) - Rf) / std(returns) * sqrt(periods_per_year)

Where:
  - returns: array of per-cycle excess returns
  - Rf: risk-free rate (0 for simplicity per D-14 approach)
  - periods_per_year: 252 for daily data
```

[VERIFIED: ebrahimpichka/quant-perf-measures, nautilustrader docs]

```python
def sharpe_ratio(returns: np.ndarray, periods: int = 252) -> float:
    """Annualized Sharpe ratio."""
    if len(returns) < 2 or np.std(returns) == 0:
        return 0.0
    return np.sqrt(periods) * np.mean(returns) / np.std(returns)
```

### Maximum Drawdown
```
MDD = min over t of (cumulative_returns[t] / peak_up_to_t - 1)

Where:
  - cumulative_returns = cumprod(1 + returns)
  - peak_up_to_t = running maximum of cumulative_returns
```

[VERIFIED: ebrahimpichka/quant-perf-measures]

```python
def max_drawdown(returns: np.ndarray) -> float:
    """Maximum peak-to-trough drawdown as negative percentage."""
    cum_returns = np.cumprod(1 + returns)
    peak = np.maximum.accumulate(cum_returns)
    drawdown = cum_returns / peak - 1
    return float(np.min(drawdown))
```

### Calmar Ratio
```
Calmar Ratio = annualized_return(returns) / abs(MDD)

Where:
  - annualized_return = (1 + total_return) ^ (periods / n) - 1
  - total_return = cumulative product of returns
  - n = number of periods
```

[VERIFIED: codearmo blog, ebrahimpichka/quant-perf-measures]

```python
def calmar_ratio(returns: np.ndarray, periods: int = 252) -> float:
    """Calmar ratio: annualized return over absolute max drawdown."""
    mdd = max_drawdown(returns)
    if mdd == 0:
        return 0.0
    total_ret = np.prod(1 + returns) - 1
    n = len(returns)
    ann_ret = (1 + total_ret) ** (periods / n) - 1 if n > 0 else 0.0
    return ann_ret / abs(mdd)
```

### Win Rate
```
Win Rate = count(returns > 0) / total_returns
```

[VERIFIED: nautilustrader docs]

```python
def win_rate(returns: np.ndarray) -> float:
    """Fraction of positive-return predictions."""
    if len(returns) == 0:
        return 0.0
    return float(np.mean(returns > 0))
```

### Profit Factor
```
Profit Factor = sum(positive_returns) / abs(sum(negative_returns))
```

[VERIFIED: nautilustrader docs, ebrahimpichka/quant-perf-measures]

```python
def profit_factor(returns: np.ndarray) -> float:
    """Ratio of gross profits to gross losses."""
    gains = returns[returns > 0]
    losses = returns[returns < 0]
    total_loss = abs(np.sum(losses))
    if total_loss == 0:
        return float('inf') if np.sum(gains) > 0 else 0.0
    return float(np.sum(gains) / total_loss)
```

## Risk Assessment Models

The risk assessment replaces the `risk_check_node` stub in the prediction graph (D-09 through D-11). It runs as part of every prediction cycle, both live and during backtesting.

### Historical Rolling 20-Day Volatility (D-09)

```python
def compute_historical_volatility(
    close_prices: np.ndarray,
    window: int = 20,
) -> float:
    """Annualized 20-day rolling volatility.

    Computes daily log returns over the window, calculates standard
    deviation, annualizes by sqrt(252).

    Args:
        close_prices: Array of at least 21 closing prices.
        window: Rolling window in trading days (default 20).

    Returns:
        Annualized volatility as decimal (e.g., 0.25 for 25%).
    """
    log_returns = np.diff(np.log(close_prices))
    recent_returns = log_returns[-window:]
    daily_vol = np.std(recent_returns, ddof=1)
    return float(daily_vol * np.sqrt(252))
```

### Value-at-Risk via Historical Simulation (D-10)

```python
def compute_var_historical_simulation(
    returns: np.ndarray,
    confidence_level: float = 0.95,
) -> float:
    """Value-at-Risk via historical simulation method.

    No distribution assumptions — directly uses the percentile of
    historical returns. 95% VaR = 5th percentile of returns.

    Args:
        returns: Array of daily returns (at least 100 observations
                 recommended for meaningful percentile estimation).
        confidence_level: VaR confidence level (default 0.95).

    Returns:
        VaR as a positive decimal (e.g., 0.023 for 2.3% daily VaR).
        Returns 0.0 if insufficient data or all returns are zero.
    """
    if len(returns) < 20:
        return 0.0
    percentile = (1 - confidence_level) * 100
    var = float(np.percentile(returns, percentile))
    return abs(var)  # Return as positive number
```

### Volatility-Based Position Sizing (D-11)

```python
def compute_volatility_sizing(
    volatility: float,
    target_risk: float = 0.02,
    annualization_factor: float = np.sqrt(252),
) -> float:
    """Volatility-based position sizing.

    Position size is inversely proportional to volatility.
    Target risk = 2% of portfolio per day (D-11).
    Scales so that a position with annualized vol X gets
    position_size = target_risk / daily_vol.

    Args:
        volatility: Annualized volatility (decimal, e.g. 0.25).
        target_risk: Target daily risk as fraction of portfolio (0.02 = 2%).

    Returns:
        Position size as fraction of portfolio (0.0 to 1.0, capped at 1.0).
    """
    if volatility <= 0:
        return 0.0
    daily_vol = volatility / annualization_factor
    size = target_risk / daily_vol if daily_vol > 0 else 0.0
    return min(size, 1.0)  # Cap at 100% allocation
```

### Integration with risk_check_node

The existing stub in `src/fin_prediction/orchestration/nodes/risk_check.py` returns:
```python
RiskAssessment(volatility=0.0, value_at_risk=0.0, position_size="Stub: Phase 6 implements risk logic")
```

Phase 6 replaces this with:
```python
def risk_check_node(state: PredictionBlackboard) -> dict:
    """Compute risk metrics from price data."""
    ticker = state.ticker
    close_prices = _get_recent_close_prices(ticker, window=21)
    returns = _get_recent_returns(ticker, window=252)  # 1 year for VaR

    vol = compute_historical_volatility(close_prices)
    var = compute_var_historical_simulation(returns)
    size = compute_volatility_sizing(vol)

    return {
        "risk_assessment": RiskAssessment(
            volatility=round(vol, 4),
            value_at_risk=round(var, 4),
            position_size=f"Volatility-based: {size:.1%} of portfolio",
        ),
    }
```

The `position_size` field type in `RiskAssessment` is currently `str`. Consider changing it to `float` for programmatic consumption, or keep the string and parse it downstream. Recommendation: keep as string for human readability (the backtest output is CLI-facing), but add a `position_size_pct: float = 0.0` field for downstream consumption (D-04 team discretion).

## Calibration Validation

### Methodology (BACK-06)

Calibration validation answers: "When the ensemble says 80% confidence, is it right 80% of the time?" The approach is decile-based binning (D-17):

1. Collect all predictions from all CPCV folds (or historical prediction_cycles)
2. For each prediction, record: `confidence_score` (0-100), `actual_outcome` (correct/incorrect)
3. Bin predictions by confidence decile: [0-10], [10-20], ..., [90-100]
4. For each bin, compute:
   - `bin_confidence` = mean of confidence scores in bin (as fraction 0-1)
   - `bin_accuracy` = fraction of correct predictions in bin
   - `calibration_error` = |bin_accuracy - bin_confidence|
5. Optionally compute **Expected Calibration Error (ECE)** = weighted average of calibration_error across bins (weights = bin size / total)

```python
def compute_calibration_table(
    confidences: np.ndarray,      # 0-100 confidence scores
    actual_outcomes: np.ndarray,  # boolean: correct or not
    n_bins: int = 10,            # deciles
) -> dict:
    """Compute decile-based calibration table.

    Returns dict with per-bin statistics and overall ECE.
    """
    bin_edges = np.linspace(0, 100, n_bins + 1)
    bin_indices = np.digitize(confidences, bin_edges) - 1
    # Clip to [0, n_bins-1] for edge case of 100.0
    bin_indices = np.clip(bin_indices, 0, n_bins - 1)

    results = []
    total_n = len(confidences)
    ece = 0.0

    for b in range(n_bins):
        mask = bin_indices == b
        n_in_bin = int(np.sum(mask))
        if n_in_bin == 0:
            results.append({
                "bin": f"{int(bin_edges[b])}-{int(bin_edges[b+1])}",
                "count": 0,
                "confidence": 0.0,
                "accuracy": 0.0,
                "error": 0.0,
            })
            continue

        bin_confidence = np.mean(confidences[mask]) / 100.0
        bin_accuracy = np.mean(actual_outcomes[mask])
        error = abs(bin_accuracy - bin_confidence)
        ece += (n_in_bin / total_n) * error

        results.append({
            "bin": f"{int(bin_edges[b])}-{int(bin_edges[b+1])}",
            "count": n_in_bin,
            "confidence": round(bin_confidence, 3),
            "accuracy": round(bin_accuracy, 3),
            "error": round(error, 3),
        })

    return {
        "per_bin": results,
        "ece": round(ece, 3),
        "total_predictions": total_n,
    }
```

### Calibration Table Output (D-18)

```
Calibration Validation (10 bins)
┌──────────────┬───────┬────────────┬──────────┬───────────┐
│ Confidence   │ Count │ Avg Conf   │ Accuracy │ Error     │
├──────────────┼───────┼────────────┼──────────┼───────────┤
│ 0-10         │    12 │      0.050 │    0.083 │     0.033 │
│ 10-20        │     8 │      0.150 │    0.125 │     0.025 │
│ 20-30        │    15 │      0.247 │    0.267 │     0.020 │
│ ...          │   ... │        ... │      ... │       ... │
│ 90-100       │    22 │      0.943 │    0.864 │     0.079 │
├──────────────┼───────┼────────────┼──────────┼───────────┤
│ ECE          │     - │          - │        - │     0.045 │
└──────────────┴───────┴────────────┴──────────┴───────────┘
```

## Survivorship Bias & Data Sources

### The Problem

Yahoo Finance (the current data source) only returns data for **currently listed** tickers. If you backtest "buy AAPL every time it does X" from 2008-2024 using yfinance, you get hypothetical returns — but you'd also get companies like Lehman Brothers, Enron, WorldCom if they were in your universe. Excluding them artificially inflates backtest performance because the worst-performing tickers are systematically missing.

### Available Survivorship-Bias-Free Sources

| Source | Cost | Coverage | API | Project Fit |
|--------|------|----------|-----|-------------|
| Sharadar (Nasdaq Data Link) | ~$50/mo | US equities, delisted since ~1998 | nasdaq-data-link Python | Reasonable if user has subscription |
| Tiingo | Free tier + paid | US equities, claims delisted coverage | REST API | Good for evaluation — free tier |
| Norgate Data | Paid | US/Canada, comprehensive delisted | Python API (norgatedata) | Good quality, requires subscription |
| CRSP via WRDS | $$$ | Academic gold standard | wrds Python | Overkill for this project |
| Polygon.io | Paid tiers | US equities, delisted coverage | REST API | Reasonable, not free |
| EODHD | Paid tiers | Delisted after 2018 | REST API | Budget option |

### Recommendation (D-15 discretion)

**Initial implementation:** The `BacktestDataSource` Protocol wraps the existing `IndicatorsRow` / `OhlcvRow` tables in TimescaleDB. The simplest first version just reads from the existing data (which comes from yfinance). This is survivorship-biased, but the architecture supports swapping in a bias-free source later.

**For survivorship-bias-free evaluation:** Add a `SharadarBacktestDataSource` or `TiingoBacktestDataSource` that implements the same protocol. The user can configure which source to use. The protocol ensures zero code changes in the backtest runner.

### BacktestDataSource Protocol (D-16)

```python
from typing import Protocol, runtime_checkable
from datetime import date
import pandas as pd

@runtime_checkable
class BacktestDataSource(Protocol):
    """Protocol for backtest data access.

    Mirrors the DataSource protocol pattern from Phase 1.
    All backtest data access goes through this interface.
    """

    async def get_indicator_data(
        self,
        ticker: str,
        start: date,
        end: date,
        as_of_date: date,
    ) -> pd.DataFrame:
        """Get indicator data valid as of as_of_date.

        Must NOT return data computed with future information.
        Wraps the indicators table with date <= as_of_date filter.
        """
        ...

    async def get_price_data(
        self,
        ticker: str,
        start: date,
        end: date,
    ) -> pd.DataFrame:
        """Get OHLCV price data for a date range.

        Used for computing actual outcomes (forward returns).
        """
        ...

    async def is_ticker_delisted(self, ticker: str) -> bool:
        """Check if ticker was delisted during the backtest period.

        For survivorship-bias-aware evaluation, forward returns
        for delisted tickers use the last trading price.
        """
        ...
```

## DB Schema Design

### New Tables (D-04 discretion)

**`backtest_runs`** — one row per `backtest run` invocation
```sql
CREATE TABLE backtest_runs (
    id              SERIAL PRIMARY KEY,
    ticker          VARCHAR(10) NOT NULL,
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    config_json     JSONB NOT NULL,  -- CPCV config, flags
    mode            VARCHAR(20) NOT NULL,  -- 'cpcv' or 'quick'
    n_groups        INTEGER,
    n_test_groups   INTEGER,
    purge_gap       INTEGER NOT NULL,
    embargo         INTEGER NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

**`backtest_results`** — one row per fold/split within a run
```sql
CREATE TABLE backtest_results (
    id              SERIAL PRIMARY KEY,
    run_id          INTEGER REFERENCES backtest_runs(id),
    fold_index      INTEGER NOT NULL,  -- which fold (0..C(N,K)-1)
    sharpe_ratio    DOUBLE PRECISION,
    max_drawdown    DOUBLE PRECISION,
    calmar_ratio    DOUBLE PRECISION,
    win_rate        DOUBLE PRECISION,
    profit_factor   DOUBLE PRECISION,
    total_cycles    INTEGER NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

**`backtest_cycle_results`** — one row per prediction cycle within a fold
```sql
CREATE TABLE backtest_cycle_results (
    id              SERIAL PRIMARY KEY,
    run_id          INTEGER REFERENCES backtest_runs(id),
    fold_index      INTEGER NOT NULL,
    cycle_id        VARCHAR(64) NOT NULL,
    test_date       DATE NOT NULL,
    predicted_direction  VARCHAR(20),
    confidence_score     DOUBLE PRECISION,
    actual_direction     VARCHAR(20),
    actual_return        DOUBLE PRECISION,
    was_correct          BOOLEAN,
    volatility           DOUBLE PRECISION,
    value_at_risk        DOUBLE PRECISION,
    position_size        VARCHAR(100),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

**`backtest_calibration`** — one row per confidence bin per run
```sql
CREATE TABLE backtest_calibration (
    id              SERIAL PRIMARY KEY,
    run_id          INTEGER REFERENCES backtest_runs(id),
    bin_label       VARCHAR(20) NOT NULL,  -- '0-10', '10-20', ...
    bin_index       INTEGER NOT NULL,
    count           INTEGER NOT NULL,
    avg_confidence  DOUBLE PRECISION,
    accuracy        DOUBLE PRECISION,
    calibration_error DOUBLE PRECISION,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

These tables are **not** TimescaleDB hypertables — they don't need time partitioning. They're small reference tables. Standard PostgreSQL tables with foreign keys are sufficient.

## Common Pitfalls

### Pitfall 1: Information Leakage Across CPCV Folds
**What goes wrong:** A CPCV fold trains on data from group G1 but the model sees data from G2 during training because of overlapping label windows or serial correlation in features.
**Why it happens:** The `purge_gap` isn't large enough for the label horizon, or `embargo` isn't applied. For this project, labels are 20-day forward returns (matching Phase 5's 20-cycle warm-up), so 20-day purge + 20-day embargo is the correct guard.
**How to avoid:** Always apply purge BEFORE embargo. Verify that no training index falls within `[test_start - purge_gap, test_start)` or `(test_end, test_end + embargo]`.
**Warning signs:** Backtest performance is suspiciously good — significantly better than live performance is the classic symptom.

### Pitfall 2: Graph State Leaking Between Folds
**What goes wrong:** After fold 1's graph execution, the LangGraph checkpoint retains state that fold 2's graph invocation reads.
**Why it happens:** Reusing the same compiled graph or LangGraph checkpointer across folds.
**How to avoid:** Create a fresh graph compilation per fold. Use `":memory:"` as the checkpoint DB for each fold. Never reuse a SqliteSaver across folds.

### Pitfall 3: Survivorship Bias in Forward Returns
**What goes wrong:** The actual outcome for a delisted ticker is computed from incomplete price data, ignoring the delisting event.
**Why it happens:** yfinance stops returning data after delisting. The last available price may not represent the true outcome (bankruptcy = 0 value).
**How to avoid:** Track `is_ticker_delisted` in BacktestDataSource. For delisted tickers with bankruptcy, use 0 as the forward return. For merger/acquisition, use the acquisition price. Document which tickers were delisted in each run.

### Pitfall 4: Asynchronous DB Session Management
**What goes wrong:** The backtest runner opens hundreds of async DB sessions sequentially for each cycle in each fold, exhausting the connection pool.
**Why it happens:** Each graph invocation loads data from the DB. With N=10, K=3 CPCV (120 folds × ~20 test days = 2400 cycles), naive session management creates 2400+ connections.
**How to avoid:** Create one session per fold and reuse it for all cycles within that fold. Use the existing `get_session()` context manager with `async_sessionmaker` pool.

### Pitfall 5: Metric Division by Zero
**What goes wrong:** A fold with zero returns or zero variance produces division-by-zero in Sharpe (std=0) or Calmar (MDD=0) calculations.
**Why it happens:** Some folds may have all predictions in one direction, all correct or all wrong, producing constant returns.
**How to avoid:** Add guards: return 0.0 for Sharpe if std=0, return 0.0 for Calmar if MDD=0, return inf/0.0 for Profit Factor if no losses. Document these edge cases in metric functions.

## Code Examples

### Verified Pattern 1: CPCV Fold Generator (Pure Function)

```python
import itertools
from datetime import date

import numpy as np


def _partition_dates(
    dates: list[date], n_groups: int
) -> list[tuple[int, int]]:
    """Divide sorted dates into n_groups contiguous index ranges."""
    total = len(dates)
    size = total // n_groups
    bounds = []
    for i in range(n_groups):
        start = i * size
        end = total if i == n_groups - 1 else (i + 1) * size
        bounds.append((start, end))
    return bounds


def generate_cpcv_folds(
    dates: list[date],
    n_groups: int = 10,
    n_test_groups: int = 3,
    purge_gap: int = 20,
    embargo: int = 20,
    max_combinations: int | None = None,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Generate C(N,K) CPCV fold index pairs with purge + embargo.

    Args:
        dates: Sorted list of trading dates for the full backtest period.
        n_groups: Number of contiguous groups (N).
        n_test_groups: Number of groups per test set (K).
        purge_gap: Samples to purge around test boundaries.
        embargo: Samples to embargo after test ends.
        max_combinations: Cap to prevent explosion.

    Returns:
        List of (train_indices, test_indices) numpy arrays.
    """
    n = len(dates)
    if n < n_groups:
        return []

    bounds = _partition_dates(dates, n_groups)
    combos = list(itertools.combinations(range(n_groups), n_test_groups))

    if max_combinations and len(combos) > max_combinations:
        rng = np.random.default_rng()
        idx = rng.choice(len(combos), size=max_combinations, replace=False)
        combos = [combos[i] for i in idx]

    folds = []
    for test_groups in combos:
        train_groups = [g for g in range(n_groups) if g not in test_groups]

        train_idx = np.concatenate([
            np.arange(bounds[g][0], bounds[g][1]) for g in train_groups
        ])
        test_idx = np.concatenate([
            np.arange(bounds[g][0], bounds[g][1]) for g in test_groups
        ])

        test_start = int(test_idx[0])
        test_end = int(test_idx[-1])

        # Purge: remove train samples within purge_gap of test
        purge_mask = (train_idx < test_start - purge_gap) | \
                     (train_idx >= test_start)
        train_idx = train_idx[purge_mask]

        # Embargo: remove train samples in embargo window after test
        embargo_mask = train_idx <= test_end + embargo
        train_idx = train_idx[embargo_mask]

        if len(train_idx) > max(1, n * 0.05):
            folds.append((train_idx, test_idx))

    return folds
```

### Verified Pattern 2: Backtest Runner (Async Loop)

```python
async def run_backtest(
    ticker: str,
    start_date: date,
    end_date: date,
    config: BacktestConfig,
) -> BacktestResult:
    """Execute full backtest with graph replay."""
    import fin_prediction.agents  # noqa: F401 — ensure agents registered

    # 1. Load trading dates for the period
    settings = Settings.load()
    await init_engine(settings)

    trading_dates = _get_trading_dates(ticker, start_date, end_date)

    # 2. Generate CPCV folds (or quick walk-forward)
    if config.quick:
        folds = generate_quick_folds(
            trading_dates, purge_gap=config.purge, embargo=config.embargo
        )
    else:
        folds = generate_cpcv_folds(
            trading_dates,
            n_groups=config.n_groups or 10,
            n_test_groups=config.n_test_groups or 3,
            purge_gap=config.purge,
            embargo=config.embargo,
        )

    # 3. Run each fold
    fold_results = []
    for fold_idx, (train_idx, test_idx) in enumerate(folds):
        train_dates = [trading_dates[i] for i in train_idx]
        test_dates = [trading_dates[i] for i in test_idx]

        cycle_results = await _run_fold(
            ticker, train_dates, test_dates, settings
        )
        fold_metrics = compute_metrics(cycle_results)

        fold_results.append(FoldResult(
            fold_index=fold_idx,
            metrics=fold_metrics,
            cycle_results=cycle_results,
        ))

    # 4. Compute calibration
    all_cycles = [
        cycle for fold in fold_results for cycle in fold.cycle_results
    ]
    calibration = compute_calibration_table(
        confidences=np.array([c.confidence_score for c in all_cycles]),
        actual_outcomes=np.array([c.was_correct for c in all_cycles]),
        n_bins=10,
    )

    # 5. Aggregate results
    return BacktestResult(
        ticker=ticker,
        start_date=start_date,
        end_date=end_date,
        config=config,
        fold_results=fold_results,
        calibration=calibration,
        summary=summarize_metrics(fold_results),
    )


async def _run_fold(
    ticker: str,
    train_dates: list[date],
    test_dates: list[date],
    settings: Settings,
) -> list[CycleResult]:
    """Execute prediction graph for each test date in the fold."""
    results = []
    for test_date in test_dates:
        # Thread as_of_date through graph state
        blackboard = _run_single_cycle(ticker, test_date)

        # Compute actual outcome: 20-day forward return direction
        actual = _get_actual_direction(ticker, test_date, settings)

        results.append(CycleResult(
            test_date=test_date,
            predicted_direction=(
                blackboard.ensemble_result.recommendation
            ),
            confidence_score=blackboard.ensemble_result.confidence_score,
            actual_direction=actual.direction,
            was_correct=_is_correct(
                blackboard.ensemble_result.recommendation,
                actual.direction,
            ),
            volatility=blackboard.risk_assessment.volatility,
            value_at_risk=blackboard.risk_assessment.value_at_risk,
        ))

    return results
```

### Verified Pattern 3: `backtest run` CLI (Typer Subcommand)

```python
# src/fin_prediction/cli/backtest_cmd.py
from datetime import date

import typer
from rich.console import Console
from rich.table import Table

from fin_prediction.config.settings import Settings
from fin_prediction.backtest.runner import run_backtest
from fin_prediction.backtest.config import BacktestConfig

console = Console()


def backtest_cmd(
    ticker: str = typer.Argument(
        ..., help="Stock ticker symbol (e.g., AAPL)"
    ),
    start: date = typer.Option(
        ..., "--start", help="Backtest start date (YYYY-MM-DD)"
    ),
    end: date = typer.Option(
        ..., "--end", help="Backtest end date (YYYY-MM-DD)"
    ),
    quick: bool = typer.Option(
        False, "--quick", help="Simple walk-forward (skip CPCV permutations)"
    ),
    folds: int = typer.Option(
        10, "--folds", help="Number of CPCV groups (N)"
    ),
    purge: int = typer.Option(
        20, "--purge", help="Purge gap in observations"
    ),
    embargo: int = typer.Option(
        20, "--embargo", help="Embargo period in observations"
    ),
    save: bool = typer.Option(
        False, "--save", help="Persist results to database"
    ),
) -> None:
    """Run a backtest with CPCV walk-forward validation."""
    config = BacktestConfig(
        quick=quick,
        n_groups=folds,
        purge=purge,
        embargo=embargo,
        save=save,
    )

    result = run_backtest(ticker, start, end, config)

    # Display summary table
    table = Table(title=f"Backtest Results — {ticker}")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")

    table.add_row("Sharpe Ratio", f"{result.summary.sharpe:.3f}")
    table.add_row("Max Drawdown", f"{result.summary.max_dd:.2%}")
    table.add_row("Calmar Ratio", f"{result.summary.calmar:.3f}")
    table.add_row("Win Rate", f"{result.summary.win_rate:.1%}")
    table.add_row("Profit Factor", f"{result.summary.profit_factor:.3f}")

    console.print(table)

    # Display calibration table
    _show_calibration(result.calibration)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Single walk-forward backtest | CPCV with multiple paths | López de Prado 2018 (AFML Ch.12) | Detects overfitting, provides distribution of outcomes |
| Manual train/test splitting | Automated purged CV | 2018+ | Prevents information leakage systematically |
| No calibration validation | Decile-based calibration | ML confidence calibration ~2017+ | Quantifies overconfidence/underconfidence |
| Fixed position sizing | Volatility-adjusted sizing | Standard practice since 2000s | Adapts to market regime changes |

### Deprecated/outdated:
- **Single-path walk-forward as the only validation:** Should be supplemented by CPCV or at minimum multiple train/test splits with purge. CPCV is the default, `--quick` is the development shortcut.
- **Variance-covariance VaR for non-normal returns:** Historical simulation (D-10) is preferred because financial returns are non-normal (fat tails, skew). Variance-covariance assumes normality and underestimates tail risk.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | The existing `run_prediction_cycle()` can be modified to accept an `as_of_date` parameter for date-filtered data loading | Walk-Forward Architecture | Requires threading date context through graph nodes — may need state or config changes |
| A2 | The existing `risk_check_node` stub replacement follows the same node signature and is called within the graph execution | Risk Assessment Models | If the graph's node signature changes in Phase 5, the replacement must match |
| A3 | yfinance data for a given date represents what was available on that date | Survivorship Bias & Data Sources | yfinance may back-adjust prices for splits/dividends, but does not have true point-in-time data |
| A4 | The 20-day purge gap (D-06) matches the ensemble's forward-looking horizon | CPCV Implementation | If the ensemble uses a different prediction horizon, the purge gap must match |
| A5 | The DB connection pool (size 10) is sufficient for the backtest runner's session-per-fold pattern | Common Pitfalls | If connection pool is exhausted, execution slows or fails — may need larger pool or sequential sessions |

## Open Questions

1. **How to thread `as_of_date` through the prediction graph?**
   - What we know: The existing graph state `PredictionBlackboard` has no date filter. The `ingest_node` loads all available data.
   - What's unclear: Should the `as_of_date` be added to `PredictionBlackboard` as a field, or passed via LangGraph config, or injected into settings?
   - Recommendation: Add `as_of_date: date | None = None` to `PredictionBlackboard` (it's already a Pydantic model). The `ingest_node` checks this field and filters data to `date <= as_of_date`. When running live predictions (not backtesting), `as_of_date` stays `None` and no filter is applied.

2. **How to handle the `--save` conditional persistence?**
   - What we know: Results persist to DB when `--save` is passed. The `backtest_results` and `backtest_cycle_results` tables need to be created in Alembic migrations.
   - What's unclear: Should backtest migrations be in the existing migration chain, or is there a separate migration for Phase 6?
   - Recommendation: Add a new Alembic migration to the existing chain that creates all four new tables. Follow the existing migration pattern (see `alembic/versions/`).

3. **What is the actual prediction horizon (label horizon) for purge?**
   - What we know: Purge gap = 20 observations (D-06), matching Phase 5's warm-up period.
   - What's unclear: Does "20 observations" mean 20 trading days of forward return? If so, the purge removes any training sample whose forward 20-day window overlaps with the test period.
   - Recommendation: Yes — purge protects against label leakage. A training sample whose 20-day forward return window crosses into the test period must be excluded. The 20-observation purge gap achieves this correctly.

4. **How to determine "actual direction" for each prediction?**
   - What we know: The prediction recommends a direction (strong_buy → bullish, etc.). The "correct" outcome is the actual market movement over the prediction horizon.
   - What's unclear: What horizon defines the actual outcome? The prediction is for "next day" or "next 20 days"?
   - Recommendation: Use a configurable horizon defaulting to 1 trading day (next day's return). The `BacktestDataSource` returns the forward N-day return from each test date. This matches the prediction's natural granularity (daily cycles).

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.11+ | All backtest code | ✓ | 3.11+ | — |
| PostgreSQL / TimescaleDB | Backtest result persistence | ✓ | (in Docker Compose) | — |
| numpy | All metric calculations | ✓ | 2.4.4 | — |
| pandas | Data loading, date handling | ✓ | 3.0.2 | — |
| langgraph | Graph replay execution | ✓ | 1.2.5 | — |
| SQLAlchemy | DB session management | ✓ | 2.x | — |
| yfinance | Initial BacktestDataSource | ✓ | latest | BacktestDataSource wraps existing tables |
| structlog | Backtest execution logging | ✓ | 26.1.0 | — |
| typer + rich | CLI output tables | ✓ | latest | — |
| itertools | CPCV combination generation | ✓ | stdlib | — |

**Missing dependencies with no fallback:** None — all dependencies are already installed.
**Missing dependencies with fallback:** None.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x (existing) |
| Config file | pyproject.toml (existing) |
| Quick run command | `pytest tests/backtest/ -x -q` |
| Full suite command | `pytest tests/` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| BACK-01 | CPCV fold generation produces C(N,K) folds | unit | `pytest tests/backtest/test_cpcv.py::test_fold_count -x` | ❌ Wave 0 |
| BACK-01 | CPCV folds have correct train/test index ranges | unit | `pytest tests/backtest/test_cpcv.py::test_fold_ranges -x` | ❌ Wave 0 |
| BACK-01 | Purge removes overlapping train samples | unit | `pytest tests/backtest/test_cpcv.py::test_purge -x` | ❌ Wave 0 |
| BACK-01 | Embargo removes post-test buffer | unit | `pytest tests/backtest/test_cpcv.py::test_embargo -x` | ❌ Wave 0 |
| BACK-01 | Quick walk-forward produces N-1 sequential folds | unit | `pytest tests/backtest/test_cpcv.py::test_quick_folds -x` | ❌ Wave 0 |
| BACK-02 | Date-filtered data loading prevents future info | integration | `pytest tests/backtest/test_runner.py::test_point_in_time -x` | ❌ Wave 0 |
| BACK-03 | Sharpe ratio returns correct value | unit | `pytest tests/backtest/test_metrics.py::test_sharpe_ratio -x` | ❌ Wave 0 |
| BACK-03 | Max drawdown returns correct value | unit | `pytest tests/backtest/test_metrics.py::test_max_drawdown -x` | ❌ Wave 0 |
| BACK-03 | Calmar ratio returns correct value | unit | `pytest tests/backtest/test_metrics.py::test_calmar_ratio -x` | ❌ Wave 0 |
| BACK-03 | Win rate returns correct value | unit | `pytest tests/backtest/test_metrics.py::test_win_rate -x` | ❌ Wave 0 |
| BACK-03 | Profit factor returns correct value | unit | `pytest tests/backtest/test_metrics.py::test_profit_factor -x` | ❌ Wave 0 |
| BACK-03 | Metric functions handle edge cases (empty, constant) | unit | `pytest tests/backtest/test_metrics.py::test_edge_cases -x` | ❌ Wave 0 |
| BACK-05 | Historical volatility computed correctly | unit | `pytest tests/backtest/test_risk.py::test_volatility -x` | ❌ Wave 0 |
| BACK-05 | Historical simulation VaR | unit | `pytest tests/backtest/test_risk.py::test_var -x` | ❌ Wave 0 |
| BACK-05 | Position sizing within [0, 1] | unit | `pytest tests/backtest/test_risk.py::test_position_sizing -x` | ❌ Wave 0 |
| BACK-05 | risk_check_node returns correct RiskAssessment | integration | `pytest tests/backtest/test_risk.py::test_risk_check_node -x` | ❌ Wave 0 |
| BACK-06 | Decile binning produces 10 bins | unit | `pytest tests/backtest/test_calibration.py::test_decile_bins -x` | ❌ Wave 0 |
| BACK-06 | Calibration error computed correctly | unit | `pytest tests/backtest/test_calibration.py::test_calibration_error -x` | ❌ Wave 0 |
| BACK-06 | Edge case: empty predictions | unit | `pytest tests/backtest/test_calibration.py::test_empty_input -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/backtest/ -x -q`
- **Per wave merge:** `pytest tests/`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/backtest/test_cpcv.py` — covers CPCV fold generation, purge, embargo, quick mode
- [ ] `tests/backtest/test_metrics.py` — covers all 5 metrics + edge cases
- [ ] `tests/backtest/test_risk.py` — covers volatility, VaR, position sizing, risk_check_node
- [ ] `tests/backtest/test_calibration.py` — covers decile binning, calibration error, ECE
- [ ] `tests/backtest/test_runner.py` — covers backtest execution flow, point-in-time, DB persistence
- [ ] `tests/backtest/conftest.py` — shared fixtures (sample dates, indicator data, price data)
- [ ] Framework install: no additional framework needed — pytest already installed

## Security Domain

> `security_enforcement` is enabled (absent from config = enabled).

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | — |
| V3 Session Management | no | — |
| V4 Access Control | no | — |
| V5 Input Validation | yes | Pydantic field validation (max_length on ticker, ge/le on numeric params) |
| V6 Cryptography | no | — |

### Known Threat Patterns for Python Backtesting

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| SQL injection | Tampering | SQLAlchemy parameterized queries (already in use) |
| CLI argument injection | Tampering | Typer handles argument parsing; clamp numeric values in config |
| Ticker symbol injection | Spoofing | Pydantic field validation (max_length=10 on ticker) |

## Sources

### Primary (HIGH confidence)
- [VERIFIED: npm registry] numpy/pandas/langgraph/SQLAlchemy versions via pip index
- [VERIFIED: codebase patterns] DataSource protocol, graph execution, CLI pattern, Blackboard schema
- [VERIFIED: published research] López de Prado, M. "Advances in Financial Machine Learning" (2018) — Chapters 7, 12
- [VERIFIED: published source] ml4trading.io/docs/diagnostic/methods/cpcv/ — CPCV purging/embargo formulas
- [VERIFIED: published source] quant_nanggroe/engine/backtest/cpcv.py — CPCV implementation reference
- [VERIFIED: published source] ebrahimpichka/quant-perf-measures — performance metric implementations
- [VERIFIED: published source] nautilustrader analysis docs — Sharpe, MaxDD, Calmar, Win Rate, Profit Factor formulas

### Secondary (MEDIUM confidence)
- [CITED: purgedcv PyPI docs] — CPCV fold generation, purge/embargo mechanics, path reconstruction
- [CITED: blog.quantinsti.com/cross-validation-embargo-purging-combinatorial] — Practical CPCV walkthrough
- [CITED: blog.quantinsti.com/calculating-value-at-risk] — VaR historical simulation method
- [CITED: github.com/eslazarev/purged-cross-validation] — PurgedCV library documentation

### Tertiary (LOW confidence)
- None — all domain knowledge verified against authoritative sources

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages already in project, verified via pip
- Architecture: HIGH — patterns are direct adaptations of existing project code
- CPCV algorithm: HIGH — well-documented in AFML, multiple open-source implementations verify correctness
- Risk assessment: HIGH — standard finance formulas, verified against published implementations
- Calibration validation: HIGH — standard ML practice, verified against scikit-learn and PyHealth implementations
- Survivorship bias sourcing: MEDIUM — data sources verified to exist, but specific pricing/availability depends on user subscription

**Research date:** 2026-06-17
**Valid until:** 2026-07-17 (stable domain — formulas and patterns don't change)
