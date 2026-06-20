import asyncio
from datetime import date

import numpy as np
import structlog
from sqlalchemy import select

from fin_prediction.backtest.risk import (
    compute_historical_volatility,
    compute_var_historical_simulation,
    compute_volatility_sizing,
)
from fin_prediction.data.models.ohlcv import OhlcvRow
from fin_prediction.data.storage.engine import get_session
from fin_prediction.orchestration.blackboard import PredictionBlackboard, RiskAssessment

logger = structlog.get_logger("fin_prediction")


async def _compute_risk(ticker: str, as_of_date: date | None) -> RiskAssessment:
    try:
        async with get_session() as session:
            close_query = (
                select(OhlcvRow.close, OhlcvRow.date)
                .where(OhlcvRow.ticker == ticker)
                .order_by(OhlcvRow.date.desc())
                .limit(21)
            )
            if as_of_date is not None:
                close_query = close_query.where(OhlcvRow.date <= as_of_date)
            close_result = await session.execute(close_query)
            close_rows = close_result.fetchall()

            if len(close_rows) < 2:
                logger.warning("risk_check_insufficient_data", ticker=ticker, rows=len(close_rows))
                return RiskAssessment(
                    volatility=0.0,
                    value_at_risk=0.0,
                    position_size_pct=0.0,
                    position_size="Insufficient data for risk computation",
                )

            close_prices = np.array([r.close for r in close_rows])
            close_prices = close_prices[::-1]
            log_returns = np.diff(np.log(close_prices))

            returns_query = (
                select(OhlcvRow.close, OhlcvRow.date)
                .where(OhlcvRow.ticker == ticker)
                .order_by(OhlcvRow.date.desc())
                .limit(260)
            )
            if as_of_date is not None:
                returns_query = returns_query.where(OhlcvRow.date <= as_of_date)
            returns_result = await session.execute(returns_query)
            returns_rows = returns_result.fetchall()

            if len(returns_rows) >= 2:
                all_prices = np.array([r.close for r in returns_rows])[::-1]
                all_returns = np.diff(np.log(all_prices))
            else:
                all_returns = log_returns if len(log_returns) >= 20 else np.array([])

            vol = compute_historical_volatility(close_prices)
            var = compute_var_historical_simulation(all_returns)
            size = compute_volatility_sizing(vol)

            return RiskAssessment(
                volatility=round(vol, 4),
                value_at_risk=round(var, 4),
                position_size_pct=round(size, 4),
                position_size=f"Volatility-based: {size:.1%} of portfolio (max 10%)",
            )
    except Exception:
        logger.exception("risk_computation_failed", ticker=ticker)
        return RiskAssessment(
            volatility=0.0,
            value_at_risk=0.0,
            position_size_pct=0.0,
            position_size="Risk computation failed; using defaults",
        )


def risk_check_node(state: PredictionBlackboard) -> dict:
    ticker = state.ticker
    as_of_date = getattr(state, "as_of_date", None)
    logger.info("risk_check_node_real", ticker=ticker, as_of_date=as_of_date)

    risk = asyncio.run(_compute_risk(ticker, as_of_date))
    return {"risk_assessment": risk}
