import numpy as np
import pytest

from fin_prediction.evaluation.statistics import StatisticsReport, compute_all_metrics
from fin_prediction.evaluation.calibration import (
    PlattScaler,
    IsotonicCalibrator,
    ReliabilityDiagram,
    compute_ece,
)
from fin_prediction.evaluation.bootstrap import bootstrap_metric, bootstrap_sharpe, bootstrap_ic


def _make_returns(n: int = 252, seed: int = 42, mean: float = 0.0005, std: float = 0.01) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(mean, std, n)


class TestStatisticsReport:
    def test_to_dict(self):
        report = StatisticsReport(sharpe_ratio=1.5, max_drawdown=-0.1)
        d = report.to_dict()
        assert d["sharpe_ratio"] == 1.5
        assert d["max_drawdown"] == -0.1

    def test_summary(self):
        report = StatisticsReport(sharpe_ratio=1.5)
        s = report.summary()
        assert "Sharpe Ratio" in s
        assert "1.5" in s


class TestComputeAllMetrics:
    def test_basic_metrics(self):
        returns = _make_returns()
        report = compute_all_metrics(returns)
        assert report.sharpe_ratio != 0
        assert report.max_drawdown <= 0
        assert report.annualized_volatility > 0
        assert report.hit_rate > 0

    def test_sortino_ratio(self):
        returns = _make_returns()
        report = compute_all_metrics(returns)
        assert report.sortino_ratio != 0

    def test_calmar_ratio(self):
        returns = _make_returns()
        report = compute_all_metrics(returns)
        if report.max_drawdown != 0:
            assert report.calmar_ratio != 0

    def test_with_benchmark(self):
        returns = _make_returns()
        benchmark = _make_returns(seed=99, mean=0.0003)
        report = compute_all_metrics(returns, benchmark_returns=benchmark)
        assert report.alpha != 0 or report.beta != 0
        assert report.information_ratio != 0

    def test_var_cvar(self):
        returns = _make_returns()
        report = compute_all_metrics(returns)
        assert report.var_95 > 0
        assert report.cvar_95 >= report.var_95

    def test_skewness_kurtosis(self):
        returns = _make_returns()
        report = compute_all_metrics(returns)
        assert isinstance(report.skewness, float)
        assert isinstance(report.kurtosis, float)

    def test_empty_returns(self):
        report = compute_all_metrics(np.array([]))
        assert report.sharpe_ratio == 0

    def test_with_predictions_and_labels(self):
        returns = _make_returns()
        predictions = np.random.randn(len(returns))
        labels = predictions + np.random.randn(len(returns)) * 0.5
        report = compute_all_metrics(returns, predictions=predictions, labels=labels)
        assert not np.isnan(report.information_coefficient)

    def test_profit_factor(self):
        returns = _make_returns()
        report = compute_all_metrics(returns)
        assert report.profit_factor > 0

    def test_turnover(self):
        returns = _make_returns()
        positions = np.random.randn(len(returns))
        report = compute_all_metrics(returns, positions=positions)
        assert report.turnover >= 0


class TestCalibration:
    def test_compute_ece(self):
        confidences = np.random.uniform(0, 1, 100)
        actual = (confidences > 0.5).astype(float)
        ece = compute_ece(confidences, actual)
        assert 0 <= ece <= 1

    def test_platt_scaler(self):
        scores = np.random.randn(100)
        labels = (scores > 0).astype(float)
        scaler = PlattScaler()
        scaler.fit(scores, labels)
        calibrated = scaler.calibrate(scores)
        assert len(calibrated) == 100
        assert np.all(calibrated >= 0) and np.all(calibrated <= 1)

    def test_platt_not_fitted_raises(self):
        scaler = PlattScaler()
        with pytest.raises(RuntimeError):
            scaler.calibrate(np.array([0.5]))

    def test_isotonic_calibrator(self):
        scores = np.sort(np.random.uniform(0, 1, 100))
        labels = (scores > 0.5).astype(float)
        calibrator = IsotonicCalibrator()
        calibrator.fit(scores, labels)
        calibrated = calibrator.calibrate(scores)
        assert len(calibrated) == 100
        assert np.all(calibrated >= 0) and np.all(calibrated <= 1)

    def test_isotonic_not_fitted_raises(self):
        calibrator = IsotonicCalibrator()
        with pytest.raises(RuntimeError):
            calibrator.calibrate(np.array([0.5]))

    def test_reliability_diagram(self):
        confidences = np.random.uniform(0, 1, 200)
        actual = (confidences > 0.5).astype(float)
        rd = ReliabilityDiagram(n_bins=10)
        result = rd.compute(confidences, actual)
        assert "bins" in result
        assert "ece" in result
        assert "mce" in result
        assert len(result["bins"]) == 10


class TestBootstrap:
    def test_bootstrap_metric(self):
        returns = _make_returns()
        result = bootstrap_metric(
            returns,
            metric_fn=lambda r: float(np.mean(r)),
            n_bootstrap=100,
        )
        assert "estimate" in result
        assert "ci_low" in result
        assert "ci_high" in result
        assert result["ci_low"] <= result["estimate"] <= result["ci_high"]

    def test_bootstrap_sharpe(self):
        returns = _make_returns()
        result = bootstrap_sharpe(returns, n_bootstrap=100)
        assert "estimate" in result
        assert "std_error" in result
        assert result["std_error"] > 0

    def test_bootstrap_ic(self):
        predictions = np.random.randn(100)
        labels = predictions + np.random.randn(100) * 0.5
        result = bootstrap_ic(predictions, labels, n_bootstrap=100)
        assert "estimate" in result
        assert not np.isnan(result["estimate"])

    def test_bootstrap_ic_insufficient_data(self):
        result = bootstrap_ic(np.array([1.0]), np.array([1.0]))
        assert np.isnan(result["estimate"])
