"""Ingest node — fetches market data for ticker from TimescaleDB.

Reads OHLCV data coverage from the Phase 1 repository layer and
validates that market data exists for the requested ticker.
Per D-06: wraps logic in try/except, re-raises on failure.
"""

import asyncio
import structlog

from fin_prediction.orchestration.blackboard import PredictionBlackboard

logger = structlog.get_logger("fin_prediction")


async def _check_ticker_data(ticker: str) -> bool:
    """Check if market data exists for the given ticker.

    Creates a database session and calls get_ticker_coverage()
    to determine if OHLCV data is available.

    Returns:
        True if data exists (coverage is not None), False otherwise.

    Note:
        If the database is uninitialized or a connection error occurs,
        returns False gracefully — the cycle can continue without data.
    """
    try:
        from fin_prediction.data.storage.engine import get_session
        from fin_prediction.data.storage.repository import get_ticker_coverage

        async with get_session() as session:
            coverage = await get_ticker_coverage(session, ticker)
            has_data = coverage is not None and (coverage.get("present_days", 0) or 0) > 0
            return has_data
    except Exception:
        logger.warning("ingest_db_unavailable", ticker=ticker)
        return False


def ingest_node(state: PredictionBlackboard) -> dict:
    """Ingest node: validates ticker and checks market data availability.

    Args:
        state: Current PredictionBlackboard state (ticker used).

    Returns:
        Dict with market_data_loaded flag.

    Raises:
        ValueError: If ticker is empty.
        Exception: Re-raised per D-06 abort semantics.
    """
    log = logger.bind(ticker=state.ticker)
    try:
        ticker = state.ticker

        # Basic non-empty string guard (T-02-01)
        if not ticker or not ticker.strip():
            raise ValueError(f"Ticker must be a non-empty string, got: {ticker!r}")

        # Check if market data exists in the database
        market_data_loaded = asyncio.run(_check_ticker_data(ticker))

        log.info("ingest_node_complete", market_data_loaded=market_data_loaded)
        return {"market_data_loaded": market_data_loaded}

    except Exception as e:
        logger.error("ingest_node_failed", ticker=state.ticker, error=str(e))
        raise  # D-06: propagate to abort the cycle
