import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")

MARKET_PROXIES = {
    "spy": "SPY",
    "qqq": "QQQ",
    "iwm": "IWM",
}

SECTOR_ETFS = {
    "XLK": "technology",
    "XLF": "financials",
    "XLE": "energy",
    "XLV": "healthcare",
    "XLI": "industrials",
    "XLC": "communication",
    "XLY": "consumer_disc",
    "XLP": "consumer_staples",
    "XLU": "utilities",
    "XLRE": "real_estate",
    "XLB": "materials",
}


class MarketFeatures:
    def __init__(self, regime_windows: tuple[int, ...] = (20, 60, 120)) -> None:
        self.regime_windows = regime_windows

    def compute(self, ticker: str, df: pd.DataFrame, **kwargs) -> pd.DataFrame:
        market_data = kwargs.get("market_data")
        features: dict[str, np.ndarray] = {}
        close = df["close"].values.astype(np.float64)
        n = len(close)

        if market_data is not None and "SPY" in market_data:
            spy = market_data["SPY"]
            spy_close = spy["close"].values.astype(np.float64) if "close" in spy.columns else None

            if spy_close is not None:
                aligned_len = min(n, len(spy_close))
                spy_aligned = spy_close[-aligned_len:]
                close_aligned = close[-aligned_len:]

                spy_ret = np.full(aligned_len, np.nan)
                if aligned_len > 1:
                    spy_ret[1:] = spy_aligned[1:] / spy_aligned[:-1] - 1

                spy_full = np.full(n, np.nan)
                spy_full[-aligned_len:] = spy_ret
                features["spy_return_1d"] = spy_full

                for w in (5, 10, 20):
                    spy_ret_w = np.full(n, np.nan)
                    if aligned_len > w:
                        spy_ret_w[-aligned_len + w:] = (
                            spy_aligned[w:] / spy_aligned[:-w] - 1
                        )
                    features[f"spy_return_{w}d"] = spy_ret_w

                stock_ret = np.full(n, np.nan)
                if n > 1:
                    stock_ret[1:] = close[1:] / close[:-1] - 1
                with np.errstate(divide="ignore", invalid="ignore"):
                    features["relative_strength_1d"] = np.where(
                        ~np.isnan(spy_full) & ~np.isnan(stock_ret),
                        stock_ret - spy_full,
                        np.nan,
                    )

                for w in (5, 10, 20, 60):
                    if n > w and aligned_len > w:
                        stock_w = close[w:] / close[:-w] - 1
                        spy_w = spy_aligned[w:] / spy_aligned[:-w] - 1
                        min_len = min(len(stock_w), len(spy_w))
                        rs = stock_w[-min_len:] - spy_w[-min_len:]
                        rs_full = np.full(n, np.nan)
                        rs_full[-min_len:] = rs
                        features[f"relative_strength_{w}d"] = rs_full
                    else:
                        features[f"relative_strength_{w}d"] = np.full(n, np.nan)

                for w in self.regime_windows:
                    if len(spy_aligned) >= w:
                        spy_series = pd.Series(spy_aligned)
                        log_ret = np.diff(np.log(spy_aligned))
                        vol = pd.Series(log_ret).rolling(w).std().values * np.sqrt(252)
                        vol_full = np.full(n, np.nan)
                        vol_full[-len(vol):] = vol
                        features[f"market_vol_{w}d"] = vol_full

                        sma = spy_series.rolling(w).mean().values
                        regime = np.where(spy_aligned > sma, 1.0, -1.0)
                        regime[np.isnan(sma)] = np.nan
                        regime_full = np.full(n, np.nan)
                        regime_full[-len(regime):] = regime
                        features[f"market_regime_{w}d"] = regime_full
                    else:
                        features[f"market_vol_{w}d"] = np.full(n, np.nan)
                        features[f"market_regime_{w}d"] = np.full(n, np.nan)
        else:
            for w in (5, 10, 20, 60):
                features[f"relative_strength_{w}d"] = np.full(n, np.nan)
            for w in self.regime_windows:
                features[f"market_vol_{w}d"] = np.full(n, np.nan)
                features[f"market_regime_{w}d"] = np.full(n, np.nan)

        high = df["high"].values.astype(np.float64)
        low = df["low"].values.astype(np.float64)
        tr = np.maximum(high - low, np.maximum(
            np.abs(high - np.roll(close, 1)),
            np.abs(low - np.roll(close, 1)),
        ))
        tr[0] = np.nan
        for w in (14, 20):
            atr_pct = pd.Series(tr).rolling(w).mean().values
            with np.errstate(divide="ignore", invalid="ignore"):
                atr_pct = np.where(close > 0, atr_pct / close, np.nan)
            atr_pctile = pd.Series(atr_pct).rank(pct=True).values
            features[f"atr_percentile_{w}d"] = atr_pctile

        log_ret = np.diff(np.log(close), prepend=np.nan)
        for w in (20, 60):
            vol = pd.Series(log_ret).rolling(w).std().values * np.sqrt(252)
            vol_pctile = pd.Series(vol).rank(pct=True).values
            features[f"vol_regime_{w}d"] = vol_pctile

        return pd.DataFrame(features, index=df.index)
