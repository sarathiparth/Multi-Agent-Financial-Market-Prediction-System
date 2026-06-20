import numpy as np
import pandas as pd
import pytest

from fin_prediction.features.store import FeatureStore
from fin_prediction.features.technical import TechnicalFeatures
from fin_prediction.features.market import MarketFeatures
from fin_prediction.features.macro import MacroFeatures
from fin_prediction.features.cross_asset import CrossAssetFeatures
from fin_prediction.features.company import CompanyFeatures


def _make_ohlcv(n: int = 300, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2023-01-01", periods=n, freq="B")
    close = 100 + np.cumsum(rng.normal(0, 1, n))
    high = close + rng.uniform(0, 2, n)
    low = close - rng.uniform(0, 2, n)
    open_ = close + rng.normal(0, 0.5, n)
    volume = rng.integers(1000000, 10000000, n).astype(float)
    return pd.DataFrame({
        "date": dates,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


class TestTechnicalFeatures:
    def test_compute_returns_dataframe(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == len(df)

    def test_momentum_features_exist(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "momentum_5d" in result.columns
        assert "momentum_20d" in result.columns
        assert "momentum_60d" in result.columns

    def test_volatility_features_exist(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "volatility_10d" in result.columns
        assert "volatility_20d" in result.columns

    def test_rsi_computed(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "rsi_14" in result.columns
        valid_rsi = result["rsi_14"].dropna()
        assert len(valid_rsi) > 0
        assert valid_rsi.min() >= 0
        assert valid_rsi.max() <= 100

    def test_macd_features(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "macd" in result.columns
        assert "macd_signal" in result.columns
        assert "macd_hist" in result.columns

    def test_bollinger_features(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "bb_width" in result.columns
        assert "bb_position" in result.columns

    def test_volume_ratio_features(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "volume_ratio_5d" in result.columns
        assert "volume_ratio_20d" in result.columns

    def test_sma_cross_feature(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "sma_50_200_cross" in result.columns

    def test_return_distribution_features(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "return_skew_20d" in result.columns
        assert "return_kurt_20d" in result.columns

    def test_atr_percentile(self):
        df = _make_ohlcv()
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert "atr_percentile" in result.columns
        valid = result["atr_percentile"].dropna()
        assert len(valid) > 0
        assert valid.min() >= 0
        assert valid.max() <= 1

    def test_short_data_returns_empty_features(self):
        df = _make_ohlcv(n=10)
        tf = TechnicalFeatures()
        result = tf.compute("AAPL", df)
        assert isinstance(result, pd.DataFrame)


class TestMarketFeatures:
    def test_compute_without_market_data(self):
        df = _make_ohlcv()
        mf = MarketFeatures()
        result = mf.compute("AAPL", df)
        assert isinstance(result, pd.DataFrame)
        assert "relative_strength_5d" in result.columns
        assert result["relative_strength_5d"].isna().all()

    def test_compute_with_market_data(self):
        df = _make_ohlcv()
        spy = _make_ohlcv(seed=99)
        market_data = {"SPY": spy}
        mf = MarketFeatures()
        result = mf.compute("AAPL", df, market_data=market_data)
        assert "relative_strength_5d" in result.columns
        valid = result["relative_strength_5d"].dropna()
        assert len(valid) > 0

    def test_market_regime_features(self):
        df = _make_ohlcv()
        spy = _make_ohlcv(seed=99)
        market_data = {"SPY": spy}
        mf = MarketFeatures()
        result = mf.compute("AAPL", df, market_data=market_data)
        assert "market_regime_20d" in result.columns
        assert "market_vol_20d" in result.columns

    def test_atr_percentile_features(self):
        df = _make_ohlcv()
        mf = MarketFeatures()
        result = mf.compute("AAPL", df)
        assert "atr_percentile_14d" in result.columns
        assert "vol_regime_20d" in result.columns


class TestMacroFeatures:
    def test_compute_without_macro_data(self):
        df = _make_ohlcv()
        mf = MacroFeatures()
        result = mf.compute("AAPL", df)
        assert isinstance(result, pd.DataFrame)
        assert "vix_level" in result.columns
        assert result["vix_level"].isna().all()

    def test_compute_with_macro_data(self):
        df = _make_ohlcv()
        vix = _make_ohlcv(seed=50)
        vix["close"] = 20 + np.random.randn(len(vix)) * 5
        macro_data = {"vix": vix}
        mf = MacroFeatures()
        result = mf.compute("AAPL", df, macro_data=macro_data)
        assert "vix_level" in result.columns
        valid = result["vix_level"].dropna()
        assert len(valid) > 0

    def test_vix_regime(self):
        df = _make_ohlcv()
        vix = _make_ohlcv(seed=50)
        vix["close"] = np.full(len(vix), 25.0)
        macro_data = {"vix": vix}
        mf = MacroFeatures()
        result = mf.compute("AAPL", df, macro_data=macro_data)
        valid = result["vix_regime"].dropna()
        assert len(valid) > 0
        assert set(valid.unique()).issubset({0.0, 1.0, 2.0})


class TestCrossAssetFeatures:
    def test_compute_without_market_data(self):
        df = _make_ohlcv()
        cf = CrossAssetFeatures()
        result = cf.compute("AAPL", df)
        assert isinstance(result, pd.DataFrame)
        assert "spy_corr_20d" in result.columns

    def test_compute_with_market_data(self):
        df = _make_ohlcv()
        spy = _make_ohlcv(seed=99)
        peer = _make_ohlcv(seed=77)
        market_data = {"SPY": spy, "MSFT": peer}
        cf = CrossAssetFeatures()
        result = cf.compute("AAPL", df, market_data=market_data, universe=["AAPL", "MSFT"])
        assert "spy_corr_20d" in result.columns
        assert "rolling_beta_20d" in result.columns
        assert "peer_avg_return" in result.columns

    def test_beta_computed(self):
        df = _make_ohlcv()
        spy = _make_ohlcv(seed=99)
        market_data = {"SPY": spy}
        cf = CrossAssetFeatures()
        result = cf.compute("AAPL", df, market_data=market_data)
        valid = result["rolling_beta_60d"].dropna()
        assert len(valid) > 0


class TestCompanyFeatures:
    def test_compute_without_company_data(self):
        df = _make_ohlcv()
        cf = CompanyFeatures()
        result = cf.compute("AAPL", df)
        assert isinstance(result, pd.DataFrame)
        assert "earnings_surprise" in result.columns
        assert result["earnings_surprise"].isna().all()

    def test_compute_with_company_data(self):
        df = _make_ohlcv()
        dates = df["date"].values
        earnings_dates = dates[50::63]
        company_data = {
            "AAPL": {
                "earnings_dates": earnings_dates,
                "earnings_surprises": [0.05, -0.02, 0.1, 0.03],
                "revenue_dates": earnings_dates,
                "revenue_growth": [0.1, 0.08, 0.12, 0.09],
                "eps_dates": earnings_dates,
                "eps_growth": [0.15, 0.1, 0.2, 0.12],
                "revision_dates": earnings_dates,
                "estimate_revisions": [0.02, -0.01, 0.03, 0.01],
            }
        }
        cf = CompanyFeatures()
        result = cf.compute("AAPL", df, company_data=company_data)
        valid = result["earnings_surprise"].dropna()
        assert len(valid) > 0
        assert "earnings_momentum" in result.columns


class TestFeatureStore:
    def test_build_features(self):
        df = _make_ohlcv()
        store = FeatureStore()
        result = store.build_features("AAPL", df)
        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0
        assert len(result.columns) > 10

    def test_feature_names_prefixed(self):
        df = _make_ohlcv()
        store = FeatureStore()
        result = store.build_features("AAPL", df)
        for col in result.columns:
            assert "__" in col

    def test_no_inf_values(self):
        df = _make_ohlcv()
        store = FeatureStore()
        result = store.build_features("AAPL", df)
        assert not np.isinf(result.values).any()

    def test_get_feature_names(self):
        df = _make_ohlcv()
        store = FeatureStore()
        names = store.get_feature_names("AAPL", df)
        assert len(names) > 10
