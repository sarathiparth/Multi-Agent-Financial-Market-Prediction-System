import numpy as np
import pytest
from fin_prediction.backtest.metrics import (
    sharpe_ratio,
    max_drawdown,
    calmar_ratio,
    win_rate,
    profit_factor,
)


class TestSharpeRatio:
    def test_positive_returns(self):
        returns = np.full(100, 0.001)
        sr = sharpe_ratio(returns)
        assert sr > 0

    def test_zero_std(self):
        returns = np.zeros(100)
        assert sharpe_ratio(returns) == 0.0

    def test_insufficient_data(self):
        returns = np.array([0.01])
        assert sharpe_ratio(returns) == 0.0


class TestMaxDrawdown:
    def test_monotonic_increasing(self):
        returns = np.full(100, 0.001)
        assert max_drawdown(returns) == 0.0

    def test_known_drawdown(self):
        returns = np.array([-0.01, -0.02, -0.03, 0.05, -0.01])
        cum = np.cumprod(1 + returns)
        peak = np.maximum.accumulate(cum)
        expected_mdd = float(np.min(cum / peak - 1))
        assert max_drawdown(returns) == pytest.approx(expected_mdd)

    def test_empty(self):
        assert max_drawdown(np.array([])) == 0.0


class TestCalmarRatio:
    def test_positive_calmar(self):
        returns = np.array([0.01, -0.02, 0.03, -0.01, 0.02, 0.01, -0.01, 0.02])
        cr = calmar_ratio(returns)
        assert cr > 0

    def test_zero_mdd(self):
        returns = np.array([0.001])
        assert calmar_ratio(returns) == 0.0


class TestWinRate:
    def test_known_rate(self):
        returns = np.array([0.01, -0.02, 0.03, -0.01, 0.02])
        assert win_rate(returns) == pytest.approx(0.6)

    def test_empty(self):
        assert win_rate(np.array([])) == 0.0


class TestProfitFactor:
    def test_known_factor(self):
        returns = np.array([0.05, -0.02, 0.03, -0.01])
        pf = profit_factor(returns)
        expected = (0.05 + 0.03) / (0.02 + 0.01)
        assert pf == pytest.approx(expected)

    def test_no_losses(self):
        returns = np.array([0.01, 0.02, 0.03])
        assert profit_factor(returns) == float('inf')

    def test_no_gains(self):
        returns = np.array([-0.01, -0.02])
        assert profit_factor(returns) == 0.0

    def test_empty(self):
        assert profit_factor(np.array([])) == 0.0
