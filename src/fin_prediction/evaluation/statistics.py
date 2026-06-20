from dataclasses import dataclass, field

import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


@dataclass
class StatisticsReport:
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    max_drawdown: float = 0.0
    annualized_return: float = 0.0
    annualized_volatility: float = 0.0
    alpha: float = 0.0
    beta: float = 0.0
    information_ratio: float = 0.0
    information_coefficient: float = 0.0
    hit_rate: float = 0.0
    turnover: float = 0.0
    profit_factor: float = 0.0
    win_loss_ratio: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    n_trades: int = 0
    skewness: float = 0.0
    kurtosis: float = 0.0
    var_95: float = 0.0
    cvar_95: float = 0.0
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = {
            "sharpe_ratio": round(self.sharpe_ratio, 4),
            "sortino_ratio": round(self.sortino_ratio, 4),
            "calmar_ratio": round(self.calmar_ratio, 4),
            "max_drawdown": round(self.max_drawdown, 4),
            "annualized_return": round(self.annualized_return, 4),
            "annualized_volatility": round(self.annualized_volatility, 4),
            "alpha": round(self.alpha, 4),
            "beta": round(self.beta, 4),
            "information_ratio": round(self.information_ratio, 4),
            "information_coefficient": round(self.information_coefficient, 4),
            "hit_rate": round(self.hit_rate, 4),
            "turnover": round(self.turnover, 4),
            "profit_factor": round(self.profit_factor, 4),
            "win_loss_ratio": round(self.win_loss_ratio, 4),
            "avg_win": round(self.avg_win, 6),
            "avg_loss": round(self.avg_loss, 6),
            "n_trades": self.n_trades,
            "skewness": round(self.skewness, 4),
            "kurtosis": round(self.kurtosis, 4),
            "var_95": round(self.var_95, 4),
            "cvar_95": round(self.cvar_95, 4),
        }
        d.update(self.extra)
        return d

    def summary(self) -> str:
        lines = [
            "=== Performance Report ===",
            f"Sharpe Ratio:     {self.sharpe_ratio:.4f}",
            f"Sortino Ratio:    {self.sortino_ratio:.4f}",
            f"Calmar Ratio:     {self.calmar_ratio:.4f}",
            f"Max Drawdown:     {self.max_drawdown:.4f}",
            f"Ann. Return:      {self.annualized_return:.4f}",
            f"Ann. Volatility:  {self.annualized_volatility:.4f}",
            f"Alpha:            {self.alpha:.4f}",
            f"Beta:             {self.beta:.4f}",
            f"Info Ratio:       {self.information_ratio:.4f}",
            f"IC:               {self.information_coefficient:.4f}",
            f"Hit Rate:         {self.hit_rate:.4f}",
            f"Turnover:         {self.turnover:.4f}",
            f"Profit Factor:    {self.profit_factor:.4f}",
            f"VaR 95%:          {self.var_95:.4f}",
            f"CVaR 95%:         {self.cvar_95:.4f}",
            f"N Trades:         {self.n_trades}",
        ]
        return "\n".join(lines)


def compute_all_metrics(
    returns: np.ndarray,
    benchmark_returns: np.ndarray | None = None,
    predictions: np.ndarray | None = None,
    labels: np.ndarray | None = None,
    positions: np.ndarray | None = None,
    periods: int = 252,
) -> StatisticsReport:
    report = StatisticsReport()

    if len(returns) < 2:
        return report

    report.n_trades = int(np.sum(returns != 0))

    mean_ret = np.mean(returns)
    std_ret = np.std(returns, ddof=1)
    report.annualized_return = float(mean_ret * periods)
    report.annualized_volatility = float(std_ret * np.sqrt(periods))

    if std_ret > 0:
        report.sharpe_ratio = float(np.sqrt(periods) * mean_ret / std_ret)

    downside = returns[returns < 0]
    if len(downside) > 0:
        downside_std = np.std(downside, ddof=1)
        if downside_std > 0:
            report.sortino_ratio = float(np.sqrt(periods) * mean_ret / downside_std)

    cum_returns = np.cumprod(1 + returns)
    peak = np.maximum.accumulate(cum_returns)
    drawdown = cum_returns / peak - 1
    report.max_drawdown = float(np.min(drawdown))

    if report.max_drawdown != 0:
        report.calmar_ratio = report.annualized_return / abs(report.max_drawdown)

    if benchmark_returns is not None and len(benchmark_returns) == len(returns):
        bench_mean = np.mean(benchmark_returns)

        cov = np.cov(returns, benchmark_returns)
        if cov[1, 1] > 0:
            report.beta = float(cov[0, 1] / cov[1, 1])

        report.alpha = float((mean_ret - report.beta * bench_mean) * periods)

        active_returns = returns - benchmark_returns
        tracking_error = np.std(active_returns, ddof=1)
        if tracking_error > 0:
            report.information_ratio = float(
                np.mean(active_returns) * periods / (tracking_error * np.sqrt(periods))
            )

    if predictions is not None and labels is not None:
        valid = ~(np.isnan(predictions) | np.isnan(labels))
        if np.sum(valid) > 10:
            ic = np.corrcoef(predictions[valid], labels[valid])[0, 1]
            report.information_coefficient = float(ic)

    report.hit_rate = float(np.mean(returns > 0)) if len(returns) > 0 else 0.0

    gains = returns[returns > 0]
    losses = returns[returns < 0]
    report.avg_win = float(np.mean(gains)) if len(gains) > 0 else 0.0
    report.avg_loss = float(np.mean(losses)) if len(losses) > 0 else 0.0

    total_gains = np.sum(gains) if len(gains) > 0 else 0.0
    total_losses = abs(np.sum(losses)) if len(losses) > 0 else 0.0
    if total_losses > 0:
        report.profit_factor = float(total_gains / total_losses)
    elif total_gains > 0:
        report.profit_factor = float("inf")

    if report.avg_loss != 0:
        report.win_loss_ratio = abs(report.avg_win / report.avg_loss)

    if positions is not None and len(positions) > 1:
        position_changes = np.abs(np.diff(positions))
        report.turnover = float(np.sum(position_changes) / max(np.sum(np.abs(positions)), 1))

    report.skewness = float(_skewness(returns))
    report.kurtosis = float(_kurtosis(returns))

    if len(returns) >= 20:
        report.var_95 = float(-np.percentile(returns, 5))
        tail = returns[returns <= -report.var_95]
        report.cvar_95 = float(-np.mean(tail)) if len(tail) > 0 else report.var_95

    logger.info("metrics_computed", sharpe=round(report.sharpe_ratio, 4), n=len(returns))
    return report


def _skewness(x: np.ndarray) -> float:
    n = len(x)
    if n < 3:
        return 0.0
    mean = np.mean(x)
    std = np.std(x, ddof=1)
    if std == 0:
        return 0.0
    return float(n / ((n - 1) * (n - 2)) * np.sum(((x - mean) / std) ** 3))


def _kurtosis(x: np.ndarray) -> float:
    n = len(x)
    if n < 4:
        return 0.0
    mean = np.mean(x)
    std = np.std(x, ddof=1)
    if std == 0:
        return 0.0
    m4 = np.mean((x - mean) ** 4)
    return float(m4 / std ** 4 - 3)
