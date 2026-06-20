import numpy as np
import pandas as pd
import talib


class TechnicalFeatures:
    def __init__(
        self,
        momentum_windows: tuple[int, ...] = (5, 10, 20, 60, 120),
        vol_windows: tuple[int, ...] = (10, 20, 60),
        volume_windows: tuple[int, ...] = (5, 10, 20),
    ) -> None:
        self.momentum_windows = momentum_windows
        self.vol_windows = vol_windows
        self.volume_windows = volume_windows

    def compute(self, ticker: str, df: pd.DataFrame, **kwargs) -> pd.DataFrame:
        close = df["close"].values.astype(np.float64)
        high = df["high"].values.astype(np.float64)
        low = df["low"].values.astype(np.float64)
        volume = df["volume"].values.astype(np.float64)
        open_ = df["open"].values.astype(np.float64)

        features: dict[str, np.ndarray] = {}

        for w in self.momentum_windows:
            ret = np.full_like(close, np.nan)
            if len(close) > w:
                ret[w:] = close[w:] / close[:-w] - 1
            features[f"momentum_{w}d"] = ret

        for w in self.momentum_windows:
            log_ret = np.full_like(close, np.nan)
            if len(close) > w:
                log_ret[w:] = np.log(close[w:] / close[:-w])
            features[f"log_return_{w}d"] = log_ret

        for w in self.vol_windows:
            log_ret = np.diff(np.log(close))
            vol = np.full_like(close, np.nan)
            if len(log_ret) >= w:
                rolling_std = pd.Series(log_ret).rolling(w).std().values
                vol[1:] = rolling_std * np.sqrt(252)
            features[f"volatility_{w}d"] = vol

        features["rsi_14"] = talib.RSI(close, timeperiod=14)
        features["rsi_28"] = talib.RSI(close, timeperiod=28)

        macd, macd_signal, macd_hist = talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)
        features["macd"] = macd
        features["macd_signal"] = macd_signal
        features["macd_hist"] = macd_hist
        features["macd_hist_delta"] = np.diff(macd_hist, prepend=np.nan)

        features["adx_14"] = talib.ADX(high, low, close, timeperiod=14)
        features["atr_14"] = talib.ATR(high, low, close, timeperiod=14)

        atr = talib.ATR(high, low, close, timeperiod=14)
        with np.errstate(divide="ignore", invalid="ignore"):
            features["atr_pct"] = np.where(close > 0, atr / close, np.nan)

        atr_series = pd.Series(atr)
        features["atr_percentile"] = atr_series.rank(pct=True).values

        bb_upper, bb_middle, bb_lower = talib.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2)
        features["bb_upper"] = bb_upper
        features["bb_lower"] = bb_lower
        with np.errstate(divide="ignore", invalid="ignore"):
            bb_width = np.where(bb_middle > 0, (bb_upper - bb_lower) / bb_middle, np.nan)
        features["bb_width"] = bb_width
        with np.errstate(divide="ignore", invalid="ignore"):
            features["bb_position"] = np.where(
                (bb_upper - bb_lower) > 0,
                (close - bb_lower) / (bb_upper - bb_lower),
                np.nan,
            )

        for w in self.volume_windows:
            vol_ma = pd.Series(volume).rolling(w).mean().values
            with np.errstate(divide="ignore", invalid="ignore"):
                features[f"volume_ratio_{w}d"] = np.where(vol_ma > 0, volume / vol_ma, np.nan)

        features["obv"] = talib.OBV(close, volume)
        obv_slope = pd.Series(features["obv"]).diff(5).values
        features["obv_slope_5d"] = obv_slope

        stoch_k, stoch_d = talib.STOCH(high, low, close, fastk_period=14, slowk_period=3, slowd_period=3)
        features["stoch_k"] = stoch_k
        features["stoch_d"] = stoch_d

        features["cci_20"] = talib.CCI(high, low, close, timeperiod=20)
        features["williams_r_14"] = talib.WILLR(high, low, close, timeperiod=14)

        for w in (10, 20, 50):
            sma = talib.SMA(close, timeperiod=w)
            with np.errstate(divide="ignore", invalid="ignore"):
                features[f"price_sma_{w}_ratio"] = np.where(sma > 0, close / sma - 1, np.nan)

        for w in (10, 20, 50):
            ema = talib.EMA(close, timeperiod=w)
            with np.errstate(divide="ignore", invalid="ignore"):
                features[f"price_ema_{w}_ratio"] = np.where(ema > 0, close / ema - 1, np.nan)

        sma_50 = talib.SMA(close, timeperiod=50)
        sma_200 = talib.SMA(close, timeperiod=200)
        features["sma_50_200_cross"] = np.where(
            np.isnan(sma_50) | np.isnan(sma_200),
            np.nan,
            np.where(sma_50 > sma_200, 1.0, -1.0),
        )

        high_20 = pd.Series(high).rolling(20).max().values
        low_20 = pd.Series(low).rolling(20).min().values
        with np.errstate(divide="ignore", invalid="ignore"):
            features["high_20d_ratio"] = np.where(high_20 > 0, close / high_20 - 1, np.nan)
            features["low_20d_ratio"] = np.where(low_20 > 0, close / low_20 - 1, np.nan)

        high_60 = pd.Series(high).rolling(60).max().values
        low_60 = pd.Series(low).rolling(60).min().values
        with np.errstate(divide="ignore", invalid="ignore"):
            features["high_60d_ratio"] = np.where(high_60 > 0, close / high_60 - 1, np.nan)
            features["low_60d_ratio"] = np.where(low_60 > 0, close / low_60 - 1, np.nan)

        log_ret = np.diff(np.log(close), prepend=np.nan)
        for w in self.vol_windows:
            skew = pd.Series(log_ret).rolling(w).skew().values
            kurt = pd.Series(log_ret).rolling(w).kurt().values
            features[f"return_skew_{w}d"] = skew
            features[f"return_kurt_{w}d"] = kurt

        typical_price = (high + low + close) / 3.0
        with np.errstate(divide="ignore", invalid="ignore"):
            cum_tp_vol = np.cumsum(typical_price * volume)
            cum_vol = np.cumsum(volume)
            vwap = np.where(cum_vol > 0, cum_tp_vol / cum_vol, np.nan)
            features["vwap_ratio"] = np.where(vwap > 0, close / vwap - 1, np.nan)

        return pd.DataFrame(features, index=df.index)
