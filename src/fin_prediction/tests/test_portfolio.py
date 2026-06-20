import numpy as np
import pytest

from fin_prediction.portfolio.constructor import PortfolioConstructor, WeightMethod
from fin_prediction.portfolio.risk_parity import RiskParity
from fin_prediction.portfolio.mvo import MeanVarianceOptimizer
from fin_prediction.portfolio.transaction_costs import TransactionCostModel


class TestRiskParity:
    def test_compute_equal_variance(self):
        cov = np.eye(3) * 0.04
        rp = RiskParity()
        w = rp.compute(cov)
        assert len(w) == 3
        np.testing.assert_allclose(w, [1 / 3, 1 / 3, 1 / 3], atol=0.01)

    def test_compute_unequal_variance(self):
        cov = np.diag([0.01, 0.04, 0.09])
        rp = RiskParity()
        w = rp.compute(cov)
        assert len(w) == 3
        assert w[0] > w[1] > w[2]

    def test_weights_sum_to_one(self):
        rng = np.random.default_rng(42)
        A = rng.normal(0, 1, (4, 4))
        cov = A @ A.T + np.eye(4) * 0.1
        rp = RiskParity()
        w = rp.compute(cov)
        assert abs(sum(w) - 1.0) < 1e-6

    def test_single_asset(self):
        cov = np.array([[0.04]])
        rp = RiskParity()
        w = rp.compute(cov)
        assert w[0] == 1.0

    def test_risk_contributions(self):
        cov = np.diag([0.01, 0.04])
        rp = RiskParity()
        w = rp.compute(cov)
        rc = rp.risk_contributions(w, cov)
        assert len(rc) == 2
        port_vol = np.sqrt(w @ cov @ w)
        target = port_vol / 2
        np.testing.assert_allclose(rc[0], target, atol=0.001)
        np.testing.assert_allclose(rc[1], target, atol=0.001)


class TestMeanVarianceOptimizer:
    def test_optimize(self):
        mu = np.array([0.10, 0.15, 0.08])
        cov = np.diag([0.04, 0.09, 0.01])
        mvo = MeanVarianceOptimizer()
        w = mvo.optimize(mu, cov)
        assert len(w) == 3
        assert abs(sum(w) - 1.0) < 1e-6

    def test_max_weight_constraint(self):
        mu = np.array([0.20, 0.05, 0.05])
        cov = np.diag([0.04, 0.04, 0.04])
        mvo = MeanVarianceOptimizer(max_weight=0.5)
        w = mvo.optimize(mu, cov)
        assert all(wi <= 0.5 + 1e-6 for wi in w)

    def test_efficient_frontier(self):
        mu = np.array([0.10, 0.15])
        cov = np.diag([0.04, 0.09])
        mvo = MeanVarianceOptimizer()
        frontier = mvo.efficient_frontier(mu, cov, n_points=5)
        assert len(frontier) == 5
        assert all("return" in p and "volatility" in p for p in frontier)


class TestTransactionCostModel:
    def test_compute(self):
        tcm = TransactionCostModel()
        cost = tcm.compute(turnover=0.1, portfolio_value=1_000_000)
        assert cost > 0

    def test_compute_pct(self):
        tcm = TransactionCostModel()
        pct = tcm.compute_pct(turnover=0.1)
        assert pct > 0
        assert pct < 0.01

    def test_zero_turnover(self):
        tcm = TransactionCostModel()
        cost = tcm.compute(turnover=0.0)
        assert cost == 0


class TestPortfolioConstructor:
    def test_equal_weight(self):
        signals = {"AAPL": 0.5, "MSFT": 0.3, "NVDA": 0.7}
        pc = PortfolioConstructor(method=WeightMethod.EQUAL_WEIGHT)
        weights = pc.construct(signals)
        assert len(weights) == 3
        np.testing.assert_allclose(list(weights.values()), [1 / 3, 1 / 3, 1 / 3], atol=0.01)

    def test_signal_weighted(self):
        signals = {"AAPL": 0.6, "MSFT": 0.4}
        pc = PortfolioConstructor(method=WeightMethod.SIGNAL_WEIGHTED, max_weight=0.8)
        weights = pc.construct(signals)
        assert weights["AAPL"] > weights["MSFT"]

    def test_vol_target(self):
        signals = {"AAPL": 0.5, "MSFT": 0.5}
        vols = {"AAPL": 0.20, "MSFT": 0.30}
        pc = PortfolioConstructor(method=WeightMethod.VOL_TARGET, max_weight=0.8)
        weights = pc.construct(signals, volatilities=vols)
        assert weights["AAPL"] > weights["MSFT"]

    def test_max_weight_constraint(self):
        signals = {"A": 0.9, "B": 0.05, "C": 0.03, "D": 0.02}
        pc = PortfolioConstructor(method=WeightMethod.SIGNAL_WEIGHTED, max_weight=0.5)
        weights = pc.construct(signals)
        assert all(w <= 0.5 + 1e-6 for w in weights.values())

    def test_risk_parity_method(self):
        signals = {"AAPL": 0.5, "MSFT": 0.5}
        cov = np.diag([0.04, 0.09])
        pc = PortfolioConstructor(method=WeightMethod.RISK_PARITY, max_weight=0.8)
        weights = pc.construct(signals, covariance=cov, tickers=["AAPL", "MSFT"])
        assert weights["AAPL"] > weights["MSFT"]

    def test_empty_signals(self):
        pc = PortfolioConstructor()
        weights = pc.construct({})
        assert len(weights) == 0
