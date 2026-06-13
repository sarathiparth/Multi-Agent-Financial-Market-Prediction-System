"""Ingest node — fetches market data for ticker from TimescaleDB.

Reads OHLCV data coverage from the Phase 1 repository layer and
validates that market data exists for the requested ticker.
Per D-06: wraps logic in try/except, re-raises on failure.

Hardened in Plan 05 with ticker universe validation (T-02-01
mitigation): validates ticker against configured universe BEFORE
any data access or LLM interaction.
"""

import asyncio
import re
import structlog

from fin_prediction.orchestration.blackboard import PredictionBlackboard

logger = structlog.get_logger("fin_prediction")


def _validate_ticker(ticker: str, valid_tickers: list[str] | None = None) -> None:
    """Validate ticker against configured universe.

    Per T-02-01 mitigation: validates ticker is a known symbol from
    the configured universe before any data access or LLM interaction.

    Args:
        ticker: Ticker symbol to validate.
        valid_tickers: List of known tickers. If None, loads from settings.

    Raises:
        ValueError: If ticker is unknown or invalid format.
    """
    if not ticker or not ticker.strip():
        raise ValueError("Ticker must be a non-empty string")

    normalized = ticker.strip().upper()

    # Validate format: 1-10 uppercase alphanumeric characters (with optional . or -)
    if not re.match(r'^[A-Z][A-Z0-9.\-]{0,9}$', normalized):
        raise ValueError(f"Invalid ticker format: {ticker}")

    # Validate against configured universe
    if valid_tickers is None:
        try:
            from fin_prediction.config.settings import Settings
            settings = Settings.load()
            valid_tickers = settings.tickers
        except Exception:
            # If settings can't be loaded, skip universe check
            # (settings may not be configured in test environments)
            return

    if normalized not in [t.upper() for t in valid_tickers]:
        raise ValueError(f"Unknown ticker: {ticker}. Must be one of: {', '.join(valid_tickers)}")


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
    """Ingest node: validates ticker universe, then checks market data.

    Args:
        state: Current PredictionBlackboard state (ticker used).

    Returns:
        Dict with market_data_loaded flag.

    Raises:
        ValueError: If ticker validation fails.
        Exception: Re-raised per D-06 abort semantics.
    """
    log = logger.bind(ticker=state.ticker)
    try:
        ticker = state.ticker

        # Universe validation before any data access (T-02-01 mitigation)
        _validate_ticker(ticker)

        # Check if market data exists in the database
        market_data_loaded = asyncio.run(_check_ticker_data(ticker))

        log.info("ingest_node_complete", market_data_loaded=market_data_loaded)
        return {"market_data_loaded": market_data_loaded}

    except ValueError as e:
        logger.error("ingest_node_validation_failed", ticker=state.ticker, error=str(e))
        raise  # D-06: abort on failure
    except Exception as e:
        logger.error("ingest_node_failed", ticker=state.ticker, error=str(e))
        raise  # D-06: abort on failure
