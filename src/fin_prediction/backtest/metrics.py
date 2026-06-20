import numpy as np


def sharpe_ratio(returns: np.ndarray, periods: int = 252) -> float:
    if len(returns) < 2 or np.std(returns) == 0:
        return 0.0
    return float(np.sqrt(periods) * np.mean(returns) / np.std(returns))


def max_drawdown(returns: np.ndarray) -> float:
    if len(returns) == 0:
        return 0.0
    if np.all(returns == 0):
        return 0.0
    cum_returns = np.cumprod(1 + returns)
    peak = np.maximum.accumulate(cum_returns)
    drawdown = np.divide(cum_returns, peak, out=np.zeros_like(cum_returns), where=peak > 0) - 1
    return float(np.min(drawdown))


def calmar_ratio(returns: np.ndarray, periods: int = 252) -> float:
    mdd = max_drawdown(returns)
    if mdd == 0 or len(returns) == 0:
        return 0.0
    total_ret = np.prod(1 + returns) - 1
    n = len(returns)
    ann_ret = (1 + total_ret) ** (periods / n) - 1 if n > 0 else 0.0
    return float(ann_ret / abs(mdd))


def win_rate(returns: np.ndarray) -> float:
    if len(returns) == 0:
        return 0.0
    return float(np.mean(returns > 0))


def profit_factor(returns: np.ndarray) -> float:
    gains = returns[returns > 0]
    losses = returns[returns < 0]
    total_loss = abs(np.sum(losses))
    if total_loss == 0:
        return float('inf') if np.sum(gains) > 0 else 0.0
    return float(np.sum(gains) / total_loss)
