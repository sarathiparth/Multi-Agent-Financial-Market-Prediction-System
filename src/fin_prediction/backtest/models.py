from dataclasses import dataclass, field, asdict
from datetime import date

import numpy as np

from fin_prediction.backtest.metrics import (
    calmar_ratio,
    max_drawdown,
    profit_factor,
    sharpe_ratio,
    win_rate,
)


@dataclass
class CycleResult:
    test_date: date
    predicted_direction: str
    confidence_score: float
    actual_direction: str
    was_correct: bool
    volatility: float = 0.0
    value_at_risk: float = 0.0
    actual_return: float = 0.0
    position_size_pct: float = 0.0
    strategy_return: float = 0.0
    fold_index: int = 0
    cycle_id: str = ""


@dataclass
class FoldResult:
    fold_index: int
    metrics: dict[str, float]
    cycle_results: list[CycleResult]
    train_start: date | None = None
    train_end: date | None = None
    test_start: date | None = None
    test_end: date | None = None


@dataclass
class BacktestResult:
    ticker: str
    start_date: date
    end_date: date
    config: dict
    calibration: dict
    summary: dict[str, float]
    fold_results: list[FoldResult]
    total_cycles: int = 0


def compute_metrics(cycle_results: list[CycleResult]) -> dict[str, float]:
    if not cycle_results:
        return {
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
            "calmar_ratio": 0.0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
        }

    # Use real strategy returns (direction * position size * next-day return)
    # when available.  This fixes the previous bug where metrics were computed
    # on a synthetic +/-1 binary "correctness" series, producing implausible
    # Sharpe ratios and guaranteed -100% drawdowns for sub-50% win rates.
    returns = np.array(
        [cr.strategy_return for cr in cycle_results],
        dtype=float,
    )

    return {
        "sharpe_ratio": float(round(sharpe_ratio(returns), 4)),
        "max_drawdown": float(round(max_drawdown(returns), 4)),
        "calmar_ratio": float(round(calmar_ratio(returns), 4)),
        "win_rate": float(round(win_rate(returns), 4)),
        "profit_factor": float(round(profit_factor(returns), 4)),
    }
