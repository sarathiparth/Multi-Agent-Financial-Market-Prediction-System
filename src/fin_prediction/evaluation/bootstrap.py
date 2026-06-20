from typing import Callable

import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


def bootstrap_metric(
    returns: np.ndarray,
    metric_fn: Callable[[np.ndarray], float],
    n_bootstrap: int = 1000,
    confidence_level: float = 0.95,
    block_size: int | None = None,
    random_state: int = 42,
) -> dict:
    rng = np.random.default_rng(random_state)
    n = len(returns)

    if block_size is None:
        block_size = max(1, int(np.sqrt(n)))

    estimates = []
    for _ in range(n_bootstrap):
        if block_size > 1:
            n_blocks = n // block_size
            block_starts = rng.integers(0, n - block_size + 1, size=n_blocks)
            sample = np.concatenate([returns[s:s + block_size] for s in block_starts])
            sample = sample[:n]
        else:
            idx = rng.integers(0, n, size=n)
            sample = returns[idx]

        estimates.append(metric_fn(sample))

    estimates = np.array(estimates)
    alpha = 1 - confidence_level
    ci_low = float(np.percentile(estimates, alpha / 2 * 100))
    ci_high = float(np.percentile(estimates, (1 - alpha / 2) * 100))
    point_estimate = metric_fn(returns)

    return {
        "estimate": float(point_estimate),
        "ci_low": ci_low,
        "ci_high": ci_high,
        "std_error": float(np.std(estimates)),
        "n_bootstrap": n_bootstrap,
        "block_size": block_size,
    }


def bootstrap_sharpe(
    returns: np.ndarray,
    n_bootstrap: int = 1000,
    periods: int = 252,
    confidence_level: float = 0.95,
) -> dict:
    def sharpe_fn(r: np.ndarray) -> float:
        if len(r) < 2 or np.std(r) == 0:
            return 0.0
        return float(np.sqrt(periods) * np.mean(r) / np.std(r))

    return bootstrap_metric(returns, sharpe_fn, n_bootstrap, confidence_level)


def bootstrap_ic(
    predictions: np.ndarray,
    labels: np.ndarray,
    n_bootstrap: int = 1000,
    confidence_level: float = 0.95,
    random_state: int = 42,
) -> dict:
    rng = np.random.default_rng(random_state)
    valid = ~(np.isnan(predictions) | np.isnan(labels))
    p = predictions[valid]
    l = labels[valid]
    n = len(p)

    if n < 20:
        return {"estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan, "std_error": np.nan}

    estimates = []
    for _ in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        if np.std(p[idx]) > 0 and np.std(l[idx]) > 0:
            ic = np.corrcoef(p[idx], l[idx])[0, 1]
            estimates.append(ic)

    if not estimates:
        return {"estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan, "std_error": np.nan}

    estimates = np.array(estimates)
    alpha = 1 - confidence_level
    point_ic = np.corrcoef(p, l)[0, 1]

    return {
        "estimate": float(point_ic),
        "ci_low": float(np.percentile(estimates, alpha / 2 * 100)),
        "ci_high": float(np.percentile(estimates, (1 - alpha / 2) * 100)),
        "std_error": float(np.std(estimates)),
        "n_bootstrap": n_bootstrap,
    }
