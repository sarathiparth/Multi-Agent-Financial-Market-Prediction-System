import numpy as np
import pytest

from fin_prediction.labels.generator import LabelGenerator, LabelScheme


def _make_close(n: int = 200, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return 100 + np.cumsum(rng.normal(0, 1, n))


class TestLabelGenerator:
    def test_forward_return_5d(self):
        close = _make_close()
        gen = LabelGenerator(scheme=LabelScheme.FORWARD_RETURN_5D)
        labels = gen.generate(close)
        assert len(labels) == len(close)
        assert np.isnan(labels[-1])
        assert np.isnan(labels[-5])
        assert not np.isnan(labels[0])

    def test_forward_return_10d(self):
        close = _make_close()
        gen = LabelGenerator(scheme=LabelScheme.FORWARD_RETURN_10D)
        labels = gen.generate(close)
        assert len(labels) == len(close)
        assert np.all(np.isnan(labels[-10:]))

    def test_forward_return_20d(self):
        close = _make_close()
        gen = LabelGenerator(scheme=LabelScheme.FORWARD_RETURN_20D)
        labels = gen.generate(close)
        assert np.all(np.isnan(labels[-20:]))

    def test_excess_return(self):
        close = _make_close()
        bench_ret = np.random.randn(len(close)) * 0.01
        gen = LabelGenerator(
            scheme=LabelScheme.EXCESS_RETURN_5D,
            benchmark_returns=bench_ret,
        )
        labels = gen.generate(close)
        assert len(labels) == len(close)

    def test_binary_outperform(self):
        close = _make_close()
        gen = LabelGenerator(scheme=LabelScheme.BINARY_OUTPERFORM_5D)
        labels = gen.generate(close)
        valid = labels[~np.isnan(labels)]
        assert set(valid).issubset({0.0, 1.0})

    def test_tertiary(self):
        close = _make_close()
        gen = LabelGenerator(scheme=LabelScheme.TERTIARY_5D, threshold_pct=0.01)
        labels = gen.generate(close)
        valid = labels[~np.isnan(labels)]
        assert set(valid).issubset({-1.0, 0.0, 1.0})

    def test_vol_adjusted(self):
        close = _make_close()
        vol = np.abs(np.random.randn(len(close))) * 0.02 + 0.01
        gen = LabelGenerator(scheme=LabelScheme.VOL_ADJUSTED_5D, volatility=vol)
        labels = gen.generate(close)
        assert len(labels) == len(close)

    def test_signal_quality(self):
        labels = np.random.randn(100)
        predictions = labels + np.random.randn(100) * 0.5
        result = LabelGenerator.signal_quality(labels, predictions)
        assert "ic" in result
        assert "icir" in result
        assert result["n"] == 100
        assert not np.isnan(result["ic"])

    def test_signal_quality_insufficient_data(self):
        labels = np.array([1.0, 2.0])
        predictions = np.array([1.1, 2.1])
        result = LabelGenerator.signal_quality(labels, predictions)
        assert result["n"] == 2
        assert np.isnan(result["ic"])

    def test_all_schemes(self):
        schemes = LabelGenerator.all_schemes()
        assert len(schemes) > 5
        assert LabelScheme.FORWARD_RETURN_5D in schemes

    def test_forward_return_correctness(self):
        close = np.array([100.0, 105.0, 110.0, 108.0, 112.0, 115.0])
        gen = LabelGenerator(scheme=LabelScheme.FORWARD_RETURN_5D)
        labels = gen.generate(close)
        expected = close[5] / close[0] - 1
        assert abs(labels[0] - expected) < 1e-10
