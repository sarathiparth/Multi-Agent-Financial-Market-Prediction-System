from enum import Enum

import numpy as np
import structlog

from fin_prediction.portfolio.risk_parity import RiskParity
from fin_prediction.portfolio.mvo import MeanVarianceOptimizer
from fin_prediction.portfolio.transaction_costs import TransactionCostModel

logger = structlog.get_logger("fin_prediction")


class WeightMethod(str, Enum):
    EQUAL_WEIGHT = "equal_weight"
    SIGNAL_WEIGHTED = "signal_weighted"
    RISK_PARITY = "risk_parity"
    VOL_TARGET = "vol_target"
    MEAN_VARIANCE = "mean_variance"


class PortfolioConstructor:
    def __init__(
        self,
        method: WeightMethod = WeightMethod.EQUAL_WEIGHT,
        vol_target: float = 0.10,
        max_weight: float = 0.25,
        min_weight: float = 0.0,
        transaction_costs: TransactionCostModel | None = None,
    ) -> None:
        self.method = method
        self.vol_target = vol_target
        self.max_weight = max_weight
        self.min_weight = min_weight
        self.transaction_costs = transaction_costs or TransactionCostModel()

    def construct(
        self,
        signals: dict[str, float],
        volatilities: dict[str, float] | None = None,
        covariance: np.ndarray | None = None,
        expected_returns: np.ndarray | None = None,
        tickers: list[str] | None = None,
        prev_weights: dict[str, float] | None = None,
    ) -> dict[str, float]:
        if tickers is None:
            tickers = list(signals.keys())

        n = len(tickers)
        if n == 0:
            return {}

        if self.method == WeightMethod.EQUAL_WEIGHT:
            weights = {t: 1.0 / n for t in tickers}

        elif self.method == WeightMethod.SIGNAL_WEIGHTED:
            raw = {t: signals.get(t, 0.0) for t in tickers}
            total = sum(abs(v) for v in raw.values())
            if total > 0:
                weights = {t: raw[t] / total for t in tickers}
            else:
                weights = {t: 1.0 / n for t in tickers}

        elif self.method == WeightMethod.VOL_TARGET:
            weights = self._vol_target_weights(tickers, volatilities)

        elif self.method == WeightMethod.RISK_PARITY:
            rp = RiskParity()
            if covariance is not None:
                w = rp.compute(covariance)
                weights = {tickers[i]: w[i] for i in range(n)}
            else:
                weights = self._vol_target_weights(tickers, volatilities)

        elif self.method == WeightMethod.MEAN_VARIANCE:
            mvo = MeanVarianceOptimizer(
                max_weight=self.max_weight,
                min_weight=self.min_weight,
            )
            if expected_returns is not None and covariance is not None:
                w = mvo.optimize(expected_returns, covariance)
                weights = {tickers[i]: w[i] for i in range(n)}
            else:
                weights = {t: 1.0 / n for t in tickers}
        else:
            weights = {t: 1.0 / n for t in tickers}

        weights = self._apply_constraints(weights)

        if prev_weights is not None:
            turnover = sum(
                abs(weights.get(t, 0.0) - prev_weights.get(t, 0.0))
                for t in set(list(weights.keys()) + list(prev_weights.keys()))
            )
            costs = self.transaction_costs.compute(turnover)
            logger.info("portfolio_constructed", method=self.method.value, turnover=round(turnover, 4), costs=round(costs, 6))

        return weights

    def _vol_target_weights(
        self, tickers: list[str], volatilities: dict[str, float] | None
    ) -> dict[str, float]:
        if volatilities is None:
            return {t: 1.0 / len(tickers) for t in tickers}

        inv_vol = {}
        for t in tickers:
            v = volatilities.get(t, 0.0)
            inv_vol[t] = 1.0 / v if v > 0 else 0.0

        total = sum(inv_vol.values())
        if total > 0:
            raw = {t: inv_vol[t] / total for t in tickers}
        else:
            raw = {t: 1.0 / len(tickers) for t in tickers}

        return raw

    def _apply_constraints(self, weights: dict[str, float]) -> dict[str, float]:
        tickers = list(weights.keys())
        w = {t: weights[t] for t in tickers}

        for _ in range(len(tickers)):
            over = {t for t, v in w.items() if v > self.max_weight + 1e-9}
            under = {t for t, v in w.items() if v < self.min_weight - 1e-9}
            if not over and not under:
                break

            for t in over:
                w[t] = self.max_weight
            for t in under:
                w[t] = self.min_weight

            fixed = over | under
            free = [t for t in tickers if t not in fixed]
            if not free:
                break

            fixed_sum = sum(w[t] for t in fixed)
            remaining = 1.0 - fixed_sum
            free_sum = sum(w[t] for t in free)
            if free_sum > 0 and remaining > 0:
                for t in free:
                    w[t] = w[t] / free_sum * remaining

        total = sum(w.values())
        if total > 0:
            w = {t: v / total for t, v in w.items()}

        return w
