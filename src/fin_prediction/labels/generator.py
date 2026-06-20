from enum import Enum

import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


class LabelScheme(str, Enum):
    FORWARD_RETURN_5D = "fwd_ret_5d"
    FORWARD_RETURN_10D = "fwd_ret_10d"
    FORWARD_RETURN_20D = "fwd_ret_20d"
    EXCESS_RETURN_5D = "excess_ret_5d"
    EXCESS_RETURN_10D = "excess_ret_10d"
    EXCESS_RETURN_20D = "excess_ret_20d"
    BINARY_OUTPERFORM_5D = "binary_outperform_5d"
    BINARY_OUTPERFORM_10D = "binary_outperform_10d"
    BINARY_OUTPERFORM_20D = "binary_outperform_20d"
    TERTIARY_5D = "tertiary_5d"
    TERTIARY_10D = "tertiary_10d"
    TERTIARY_20D = "tertiary_20d"
    VOL_ADJUSTED_5D = "vol_adj_5d"
    VOL_ADJUSTED_10D = "vol_adj_10d"
    VOL_ADJUSTED_20D = "vol_adj_20d"


class LabelGenerator:
    def __init__(
        self,
        scheme: LabelScheme = LabelScheme.FORWARD_RETURN_5D,
        benchmark_returns: np.ndarray | None = None,
        volatility: np.ndarray | None = None,
        threshold_pct: float = 0.0,
    ) -> None:
        self.scheme = scheme
        self.benchmark_returns = benchmark_returns
        self.volatility = volatility
        self.threshold_pct = threshold_pct

    def generate(self, close: np.ndarray) -> np.ndarray:
        scheme = self.scheme
        horizon = self._extract_horizon(scheme)

        fwd_ret = self._forward_returns(close, horizon)

        if scheme.value.startswith("fwd_ret"):
            return fwd_ret

        if scheme.value.startswith("excess_ret"):
            if self.benchmark_returns is None:
                logger.warning("excess_return_no_benchmark", scheme=scheme.value)
                return fwd_ret
            bench = self._forward_returns_from_series(self.benchmark_returns, horizon)
            min_len = min(len(fwd_ret), len(bench))
            result = np.full(len(fwd_ret), np.nan)
            result[:min_len] = fwd_ret[:min_len] - bench[:min_len]
            return result

        if scheme.value.startswith("binary_outperform"):
            if self.benchmark_returns is not None:
                bench = self._forward_returns_from_series(self.benchmark_returns, horizon)
                min_len = min(len(fwd_ret), len(bench))
                result = np.full(len(fwd_ret), np.nan)
                excess = fwd_ret[:min_len] - bench[:min_len]
                result[:min_len] = np.where(excess > self.threshold_pct, 1.0, 0.0)
                return result
            result = np.where(fwd_ret > self.threshold_pct, 1.0, 0.0)
            result[np.isnan(fwd_ret)] = np.nan
            return result

        if scheme.value.startswith("tertiary"):
            result = np.full(len(fwd_ret), np.nan)
            result = np.where(fwd_ret > self.threshold_pct, 1.0,
                     np.where(fwd_ret < -self.threshold_pct, -1.0, 0.0))
            result[np.isnan(fwd_ret)] = np.nan
            return result

        if scheme.value.startswith("vol_adj"):
            if self.volatility is None:
                logger.warning("vol_adjusted_no_volatility", scheme=scheme.value)
                return fwd_ret
            vol = self.volatility
            min_len = min(len(fwd_ret), len(vol))
            result = np.full(len(fwd_ret), np.nan)
            with np.errstate(divide="ignore", invalid="ignore"):
                result[:min_len] = np.where(
                    vol[:min_len] > 0,
                    fwd_ret[:min_len] / vol[:min_len],
                    np.nan,
                )
            return result

        return fwd_ret

    def _extract_horizon(self, scheme: LabelScheme) -> int:
        name = scheme.value
        for part in name.split("_"):
            if part.endswith("d") and part[:-1].isdigit():
                return int(part[:-1])
        return 5

    def _forward_returns(self, close: np.ndarray, horizon: int) -> np.ndarray:
        n = len(close)
        result = np.full(n, np.nan)
        if n > horizon:
            result[:n - horizon] = close[horizon:] / close[:-horizon] - 1
        return result

    def _forward_returns_from_series(self, returns: np.ndarray, horizon: int) -> np.ndarray:
        n = len(returns)
        result = np.full(n, np.nan)
        if n >= horizon:
            cum = np.cumsum(returns)
            result[:n - horizon] = cum[horizon:] - cum[:n - horizon]
        return result

    @staticmethod
    def all_schemes() -> list[LabelScheme]:
        return list(LabelScheme)

    @staticmethod
    def signal_quality(labels: np.ndarray, predictions: np.ndarray) -> dict:
        valid = ~(np.isnan(labels) | np.isnan(predictions))
        if np.sum(valid) < 10:
            return {"ic": np.nan, "ic_std": np.nan, "icir": np.nan, "n": int(np.sum(valid))}

        l = labels[valid]
        p = predictions[valid]
        ic = np.corrcoef(l, p)[0, 1]

        n = len(l)
        block_size = max(1, n // 10)
        ics = []
        for i in range(0, n - block_size + 1, block_size):
            block_l = l[i:i + block_size]
            block_p = p[i:i + block_size]
            if len(block_l) > 2 and np.std(block_l) > 0 and np.std(block_p) > 0:
                ics.append(np.corrcoef(block_l, block_p)[0, 1])

        ic_std = np.std(ics) if len(ics) > 1 else np.nan
        icir = ic / ic_std if ic_std and ic_std > 0 else np.nan

        return {
            "ic": float(ic),
            "ic_std": float(ic_std) if not np.isnan(ic_std) else np.nan,
            "icir": float(icir) if not np.isnan(icir) else np.nan,
            "n": n,
        }
