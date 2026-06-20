import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


class RiskParity:
    def __init__(self, max_iter: int = 1000, tol: float = 1e-8) -> None:
        self.max_iter = max_iter
        self.tol = tol

    def compute(self, covariance: np.ndarray) -> np.ndarray:
        n = covariance.shape[0]
        if n == 0:
            return np.array([])
        if n == 1:
            return np.array([1.0])

        vols = np.sqrt(np.diag(covariance))
        if np.any(vols <= 0):
            return np.ones(n) / n

        inv_vol = 1.0 / vols
        w = inv_vol / np.sum(inv_vol)

        for iteration in range(self.max_iter):
            port_var = w @ covariance @ w
            if port_var <= 0:
                break
            port_vol = np.sqrt(port_var)

            marginal_risk = covariance @ w
            risk_contrib = w * marginal_risk / port_vol
            target_risk = port_vol / n

            max_diff = np.max(np.abs(risk_contrib - target_risk))
            if max_diff < self.tol:
                break

            adjustment = target_risk / np.maximum(risk_contrib, 1e-10)
            w = w * adjustment
            w = w / np.sum(w)

        logger.debug("risk_parity_converged", n_assets=n, iterations=iteration + 1, weights=w.tolist())
        return w

    def risk_contributions(self, weights: np.ndarray, covariance: np.ndarray) -> np.ndarray:
        port_vol = np.sqrt(weights @ covariance @ weights)
        if port_vol == 0:
            return np.zeros(len(weights))
        marginal = covariance @ weights
        return weights * marginal / port_vol
