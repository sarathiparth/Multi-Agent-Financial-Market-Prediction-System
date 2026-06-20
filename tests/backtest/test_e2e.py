"""End-to-end acceptance test for the backtesting framework.

Validates the full backtest flow: CPCV/quick fold generation -> graph replay
per fold -> metric computation -> calibration validation.

Requirement coverage: BACK-01, BACK-02, BACK-03, BACK-04, BACK-05, BACK-06
"""

from datetime import date

import pytest


pytestmark = pytest.mark.skip(
    reason="Phase 6 implementation not complete"
)


def test_quick_backtest_e2e():
    """Exercise the full backtest run --quick flow through the programmatic API.

    This test validates the BacktestResult contract: summary dict with 5 metrics,
    calibration dict with per_bin and ece, and non-empty fold_results.
    """
    from fin_prediction.backtest.runner import run_backtest
    from fin_prediction.backtest.config import BacktestConfig
    from fin_prediction.backtest.models import BacktestResult

    result = run_backtest(
        ticker="AAPL",
        start_date=date(2021, 1, 4),
        end_date=date(2021, 6, 30),
        config=BacktestConfig(quick=True, purge=20, embargo=20),
    )

    assert isinstance(result, BacktestResult)
    assert hasattr(result, "summary")
    for key in ("sharpe_ratio", "max_drawdown", "calmar_ratio", "win_rate", "profit_factor"):
        assert key in result.summary, f"Missing summary key: {key}"

    assert hasattr(result, "calibration")
    assert "per_bin" in result.calibration
    assert "ece" in result.calibration

    assert hasattr(result, "fold_results")
    assert len(result.fold_results) > 0
    for fold in result.fold_results:
        assert hasattr(fold, "metrics")
        for key in ("sharpe_ratio", "max_drawdown", "calmar_ratio", "win_rate", "profit_factor"):
            assert key in fold.metrics, f"Missing fold metric: {key}"
