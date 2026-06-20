import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


class CrossAssetFeatures:
    def __init__(self, corr_windows: tuple[int, ...] = (20, 60, 120)) -> None:
        self.corr_windows = corr_windows

    def compute(self, ticker: str, df: pd.DataFrame, **kwargs) -> pd.DataFrame:
        market_data = kwargs.get("market_data")
        universe = kwargs.get("universe", [])
        features: dict[str, np.ndarray] = {}
        close = df["close"].values.astype(np.float64)
        n = len(close)

        stock_ret = np.full(n, np.nan)
        if n > 1:
            stock_ret[1:] = close[1:] / close[:-1] - 1

        if market_data is not None and "SPY" in market_data:
            spy_close = market_data["SPY"]["close"].values.astype(np.float64)
            aligned_len = min(n, len(spy_close))
            spy_aligned = spy_close[-aligned_len:]

            spy_ret = np.full(aligned_len, np.nan)
            if aligned_len > 1:
                spy_ret[1:] = spy_aligned[1:] / spy_aligned[:-1] - 1

            stock_ret_aligned = stock_ret[-aligned_len:]

            for w in self.corr_windows:
                if aligned_len >= w:
                    corr = pd.Series(stock_ret_aligned).rolling(w).corr(pd.Series(spy_ret)).values
                    corr_full = np.full(n, np.nan)
                    corr_full[-len(corr):] = corr
                    features[f"spy_corr_{w}d"] = corr_full

                    beta = np.full(aligned_len, np.nan)
                    for i in range(w, aligned_len):
                        s = stock_ret_aligned[i - w:i]
                        m = spy_ret[i - w:i]
                        valid = ~(np.isnan(s) | np.isnan(m))
                        if np.sum(valid) > 2:
                            cov = np.cov(s[valid], m[valid])
                            var_m = cov[1, 1]
                            if var_m > 0:
                                beta[i] = cov[0, 1] / var_m
                    beta_full = np.full(n, np.nan)
                    beta_full[-aligned_len:] = beta
                    features[f"rolling_beta_{w}d"] = beta_full
                else:
                    features[f"spy_corr_{w}d"] = np.full(n, np.nan)
                    features[f"rolling_beta_{w}d"] = np.full(n, np.nan)
        else:
            for w in self.corr_windows:
                features[f"spy_corr_{w}d"] = np.full(n, np.nan)
                features[f"rolling_beta_{w}d"] = np.full(n, np.nan)

        if market_data is not None and universe:
            peer_returns = []
            for peer in universe:
                if peer == ticker or peer not in market_data:
                    continue
                peer_close = market_data[peer]["close"].values.astype(np.float64)
                aligned_len = min(n, len(peer_close))
                peer_aligned = peer_close[-aligned_len:]
                peer_ret = np.full(aligned_len, np.nan)
                if aligned_len > 1:
                    peer_ret[1:] = peer_aligned[1:] / peer_aligned[:-1] - 1
                peer_full = np.full(n, np.nan)
                peer_full[-aligned_len:] = peer_ret
                peer_returns.append(peer_full)

            if peer_returns:
                peer_matrix = np.column_stack(peer_returns)
                avg_peer_ret = np.nanmean(peer_matrix, axis=1)
                features["peer_avg_return"] = avg_peer_ret

                with np.errstate(invalid="ignore"):
                    features["relative_to_peers"] = np.where(
                        ~np.isnan(stock_ret) & ~np.isnan(avg_peer_ret),
                        stock_ret - avg_peer_ret,
                        np.nan,
                    )

                for w in (20, 60):
                    if n >= w:
                        corr_vals = np.full(n, np.nan)
                        for i in range(w, n):
                            s = stock_ret[i - w:i]
                            p = avg_peer_ret[i - w:i]
                            valid = ~(np.isnan(s) | np.isnan(p))
                            if np.sum(valid) > 5:
                                corr_vals[i] = np.corrcoef(s[valid], p[valid])[0, 1]
                        features[f"peer_corr_{w}d"] = corr_vals
                    else:
                        features[f"peer_corr_{w}d"] = np.full(n, np.nan)
            else:
                features["peer_avg_return"] = np.full(n, np.nan)
                features["relative_to_peers"] = np.full(n, np.nan)
                features["peer_corr_20d"] = np.full(n, np.nan)
                features["peer_corr_60d"] = np.full(n, np.nan)
        else:
            features["peer_avg_return"] = np.full(n, np.nan)
            features["relative_to_peers"] = np.full(n, np.nan)
            features["peer_corr_20d"] = np.full(n, np.nan)
            features["peer_corr_60d"] = np.full(n, np.nan)

        return pd.DataFrame(features, index=df.index)
