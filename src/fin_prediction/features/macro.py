import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")

MACRO_TICKERS = {
    "vix": "^VIX",
    "dxy": "DX-Y.NYB",
    "gold": "GC=F",
    "oil": "CL=F",
    "tny": "^TNX",
    "tyx": "^TYX",
    "irx": "^IRX",
}


class MacroFeatures:
    def __init__(self) -> None:
        pass

    def compute(self, ticker: str, df: pd.DataFrame, **kwargs) -> pd.DataFrame:
        macro_data = kwargs.get("macro_data")
        features: dict[str, np.ndarray] = {}
        n = len(df)

        if macro_data is None:
            features["vix_level"] = np.full(n, np.nan)
            features["vix_change_1d"] = np.full(n, np.nan)
            features["vix_change_5d"] = np.full(n, np.nan)
            features["vix_percentile"] = np.full(n, np.nan)
            features["vix_regime"] = np.full(n, np.nan)
            features["yield_10y"] = np.full(n, np.nan)
            features["yield_30y"] = np.full(n, np.nan)
            features["yield_curve_slope"] = np.full(n, np.nan)
            features["yield_curve_change"] = np.full(n, np.nan)
            features["dxy_return_5d"] = np.full(n, np.nan)
            features["gold_return_5d"] = np.full(n, np.nan)
            features["oil_return_5d"] = np.full(n, np.nan)
            features["risk_off_signal"] = np.full(n, np.nan)
            return pd.DataFrame(features, index=df.index)

        dates = df["date"].values if "date" in df.columns else df.index

        if "vix" in macro_data:
            vix = macro_data["vix"]["close"].values.astype(np.float64)
            vix_aligned = self._align_series(dates, macro_data["vix"], n)
            features["vix_level"] = vix_aligned

            vix_chg1 = np.full(n, np.nan)
            valid = ~np.isnan(vix_aligned)
            if np.sum(valid) > 1:
                vix_chg1[1:] = np.where(
                    valid[:-1] & valid[1:] & (vix_aligned[:-1] > 0),
                    vix_aligned[1:] / vix_aligned[:-1] - 1,
                    np.nan,
                )
            features["vix_change_1d"] = vix_chg1

            vix_chg5 = np.full(n, np.nan)
            if np.sum(valid) > 5:
                vix_chg5[5:] = np.where(
                    valid[:-5] & valid[5:] & (vix_aligned[:-5] > 0),
                    vix_aligned[5:] / vix_aligned[:-5] - 1,
                    np.nan,
                )
            features["vix_change_5d"] = vix_chg5

            features["vix_percentile"] = pd.Series(vix_aligned).rank(pct=True).values

            features["vix_regime"] = np.where(
                np.isnan(vix_aligned), np.nan,
                np.where(vix_aligned > 30, 2.0,
                np.where(vix_aligned > 20, 1.0, 0.0)),
            )
        else:
            features["vix_level"] = np.full(n, np.nan)
            features["vix_change_1d"] = np.full(n, np.nan)
            features["vix_change_5d"] = np.full(n, np.nan)
            features["vix_percentile"] = np.full(n, np.nan)
            features["vix_regime"] = np.full(n, np.nan)

        yield_10y = self._align_series(dates, macro_data.get("tny"), n) if "tny" in macro_data else np.full(n, np.nan)
        yield_30y = self._align_series(dates, macro_data.get("tyx"), n) if "tyx" in macro_data else np.full(n, np.nan)
        yield_3m = self._align_series(dates, macro_data.get("irx"), n) if "irx" in macro_data else np.full(n, np.nan)

        features["yield_10y"] = yield_10y
        features["yield_30y"] = yield_30y

        with np.errstate(invalid="ignore"):
            slope = np.where(
                ~np.isnan(yield_10y) & ~np.isnan(yield_3m),
                yield_10y - yield_3m,
                np.nan,
            )
        features["yield_curve_slope"] = slope

        slope_chg = np.full(n, np.nan)
        valid_slope = ~np.isnan(slope)
        if np.sum(valid_slope) > 5:
            slope_chg[5:] = np.where(
                valid_slope[:-5] & valid_slope[5:],
                slope[5:] - slope[:-5],
                np.nan,
            )
        features["yield_curve_change"] = slope_chg

        for name, key in [("dxy_return_5d", "dxy"), ("gold_return_5d", "gold"), ("oil_return_5d", "oil")]:
            if key in macro_data:
                aligned = self._align_series(dates, macro_data[key], n)
                ret5 = np.full(n, np.nan)
                valid = ~np.isnan(aligned)
                if np.sum(valid) > 5:
                    ret5[5:] = np.where(
                        valid[:-5] & valid[5:] & (aligned[:-5] > 0),
                        aligned[5:] / aligned[:-5] - 1,
                        np.nan,
                    )
                features[name] = ret5
            else:
                features[name] = np.full(n, np.nan)

        vix_regime = features["vix_regime"]
        curve = features["yield_curve_slope"]
        with np.errstate(invalid="ignore"):
            risk_off = np.where(
                ~np.isnan(vix_regime) & ~np.isnan(curve),
                np.where((vix_regime >= 2) | (curve < 0), 1.0, 0.0),
                np.nan,
            )
        features["risk_off_signal"] = risk_off

        return pd.DataFrame(features, index=df.index)

    def _align_series(self, dates, macro_df: pd.DataFrame | None, n: int) -> np.ndarray:
        if macro_df is None:
            return np.full(n, np.nan)
        values = macro_df["close"].values.astype(np.float64)
        if len(values) >= n:
            return values[-n:]
        result = np.full(n, np.nan)
        result[-len(values):] = values
        return result
