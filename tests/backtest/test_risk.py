import numpy as np
import pytest
from fin_prediction.backtest.risk import (
    compute_historical_volatility,
    compute_var_historical_simulation,
    compute_volatility_sizing,
)


class TestHistoricalVolatility:
    def test_constant_prices(self):
        prices = np.full(50, 100.0)
        assert compute_historical_volatility(prices) == 0.0

    def test_known_vol(self):
        np.random.seed(42)
        daily_vol = 0.01
        returns = np.random.normal(0, daily_vol, 252)
        prices = np.cumprod(1 + returns) * 100
        vol = compute_historical_volatility(prices)
        expected_ann = daily_vol * np.sqrt(252)
        assert vol == pytest.approx(expected_ann, rel=0.3)

    def test_insufficient_data(self):
        assert compute_historical_volatility(np.array([100.0])) == 0.0


class TestVaR:
    def test_known_var(self):
        returns = np.array([0.01, -0.02, 0.03, -0.04, 0.05,
                            0.01, -0.01, 0.02, -0.03, 0.04,
                            0.01, -0.02, 0.03, -0.01, 0.02,
                            0.01, -0.01, 0.02, -0.02, 0.03])
        var = compute_var_historical_simulation(returns, confidence_level=0.95)
        expected = abs(np.percentile(returns, 5))
        assert var == pytest.approx(expected)

    def test_insufficient_data(self):
        returns = np.array([0.01] * 5)
        assert compute_var_historical_simulation(returns) == 0.0

    def test_higher_confidence_higher_var(self):
        np.random.seed(42)
        returns = np.random.normal(0, 0.01, 100)
        var_95 = compute_var_historical_simulation(returns, 0.95)
        var_99 = compute_var_historical_simulation(returns, 0.99)
        assert var_99 >= var_95


class TestVolatilitySizing:
    def test_zero_volatility(self):
        assert compute_volatility_sizing(0.0) == 0.0

    def test_known_sizing(self):
        size = compute_volatility_sizing(0.25)
        daily_vol = 0.25 / np.sqrt(252)
        expected = min(0.02 / daily_vol, 1.0)
        assert size == pytest.approx(expected)

    def test_capped_at_one(self):
        size = compute_volatility_sizing(0.05)
        assert size <= 1.0
