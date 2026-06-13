"""Gap detection stub — placeholder for Plan 04 implementation.

Per D-16: Gap detection runs inline during ingestion.
Real implementation using exchange_calendars will be added in Plan 04.
"""

import structlog

logger = structlog.get_logger("fin_prediction")


async def detect_and_mark_gaps(
    session,
    ticker: str,
    ohlcv_rows: list[dict],
    exchange: str = "XNYS",
) -> list[tuple]:
    """Detect missing trading days and classify gaps.

    Stub implementation that returns an empty list. Real implementation
    in Plan 04 will use exchange_calendars to compare expected trading
    days against actual OHLCV rows and classify gaps.

    Args:
        session: Database session (unused in stub).
        ticker: Ticker symbol to check.
        ohlcv_rows: List of normalized OHLCV row dicts.
        exchange: Exchange market identifier code (default: XNYS).

    Returns:
        Empty list in stub. Will return list of (date, gap_type) tuples.
    """
    logger.debug(
        "gap_detector_stub",
        ticker=ticker,
        rows=len(ohlcv_rows),
        exchange=exchange,
    )
    return []
