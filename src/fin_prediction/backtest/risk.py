import numpy as np


def compute_historical_volatility(
    close_prices: np.ndarray,
    window: int = 20,
) -> float:
    if len(close_prices) < 2:
        return 0.0
    log_returns = np.diff(np.log(close_prices))
    recent_returns = log_returns[-window:]
    daily_vol = np.std(recent_returns, ddof=1)
    return float(daily_vol * np.sqrt(252))


def compute_var_historical_simulation(
    returns: np.ndarray,
    confidence_level: float = 0.95,
) -> float:
    if len(returns) < 20:
        return 0.0
    percentile = (1 - confidence_level) * 100
    var = float(np.percentile(returns, percentile))
    return abs(var)


def compute_volatility_sizing(
    volatility: float,
    target_risk: float = 0.01,
    max_position_pct: float = 0.10,
) -> float:
    """Return the fraction of portfolio to allocate given annualized volatility.

    Defaults are conservative: target ~1% daily risk per trade and cap the
    position at 10% of portfolio to prevent the previous full-capital result.
    """
    if volatility <= 0:
        return 0.0
    daily_vol = volatility / np.sqrt(252)
    size = target_risk / daily_vol if daily_vol > 0 else 0.0
    return float(min(size, max_position_pct))
