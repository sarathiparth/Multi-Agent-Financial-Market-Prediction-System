import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


class TransactionCostModel:
    def __init__(
        self,
        commission_per_share: float = 0.005,
        spread_bps: float = 5.0,
        market_impact_bps: float = 10.0,
        slippage_bps: float = 3.0,
    ) -> None:
        self.commission_per_share = commission_per_share
        self.spread_bps = spread_bps
        self.market_impact_bps = market_impact_bps
        self.slippage_bps = slippage_bps

    def compute(
        self,
        turnover: float,
        portfolio_value: float = 1_000_000,
        avg_price: float = 100.0,
        participation_rate: float = 0.1,
    ) -> float:
        trade_value = turnover * portfolio_value
        n_shares = trade_value / avg_price if avg_price > 0 else 0

        commission = n_shares * self.commission_per_share

        spread_cost = trade_value * self.spread_bps / 10000

        impact = self.market_impact_bps * np.sqrt(participation_rate)
        impact_cost = trade_value * impact / 10000

        slippage_cost = trade_value * self.slippage_bps / 10000

        total = commission + spread_cost + impact_cost + slippage_cost
        return float(total)

    def compute_pct(self, turnover: float) -> float:
        bps = self.spread_bps + self.slippage_bps
        impact = self.market_impact_bps * np.sqrt(0.1)
        total_bps = bps + impact
        return float(total_bps / 10000 * turnover)
