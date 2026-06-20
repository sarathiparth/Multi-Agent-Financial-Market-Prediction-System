import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


class MeanVarianceOptimizer:
    def __init__(
        self,
        risk_aversion: float = 1.0,
        max_weight: float = 0.25,
        min_weight: float = 0.0,
        target_return: float | None = None,
    ) -> None:
        self.risk_aversion = risk_aversion
        self.max_weight = max_weight
        self.min_weight = min_weight
        self.target_return = target_return

    def optimize(
        self, expected_returns: np.ndarray, covariance: np.ndarray
    ) -> np.ndarray:
        n = len(expected_returns)
        if n == 0:
            return np.array([])
        if n == 1:
            return np.array([1.0])

        try:
            cov_inv = np.linalg.inv(covariance + np.eye(n) * 1e-6)
        except np.linalg.LinAlgError:
            logger.warning("mvo_singular_covariance")
            return np.ones(n) / n

        ones = np.ones(n)
        mu = expected_returns

        A = ones @ cov_inv @ ones
        B = ones @ cov_inv @ mu
        C = mu @ cov_inv @ mu
        D = A * C - B * B

        if D <= 0:
            return np.ones(n) / n

        if self.target_return is not None:
            target = self.target_return
            lam1 = (C - target * B) / D
            lam2 = (target * A - B) / D
            w = cov_inv @ (lam1 * ones + lam2 * mu)
        else:
            w = cov_inv @ mu / (self.risk_aversion * A)
            w = w / np.sum(w)

        w = self._apply_box_constraints(w)

        logger.debug("mvo_optimized", n_assets=n, weights=w.tolist())
        return w

    def _apply_box_constraints(self, w: np.ndarray) -> np.ndarray:
        n = len(w)
        for _ in range(n):
            over_max = w > self.max_weight + 1e-9
            under_min = w < self.min_weight - 1e-9
            if not np.any(over_max) and not np.any(under_min):
                break

            w[over_max] = self.max_weight
            w[under_min] = self.min_weight

            free = ~(over_max | under_min)
            if not np.any(free):
                break

            fixed_sum = np.sum(w[~free])
            remaining = 1.0 - fixed_sum
            free_sum = np.sum(w[free])
            if free_sum > 0 and remaining > 0:
                w[free] = w[free] / free_sum * remaining

        total = np.sum(w)
        if total > 0:
            w = w / total
        return w

    def efficient_frontier(
        self,
        expected_returns: np.ndarray,
        covariance: np.ndarray,
        n_points: int = 20,
    ) -> list[dict]:
        min_ret = float(np.min(expected_returns))
        max_ret = float(np.max(expected_returns))
        targets = np.linspace(min_ret, max_ret, n_points)

        frontier = []
        for target in targets:
            self.target_return = target
            w = self.optimize(expected_returns, covariance)
            port_ret = float(w @ expected_returns)
            port_vol = float(np.sqrt(w @ covariance @ w))
            sharpe = port_ret / port_vol if port_vol > 0 else 0.0
            frontier.append({
                "return": round(port_ret, 6),
                "volatility": round(port_vol, 6),
                "sharpe": round(sharpe, 4),
                "weights": w.tolist(),
            })

        self.target_return = None
        return frontier
