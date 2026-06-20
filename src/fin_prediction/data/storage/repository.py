"""Data access layer for market_data CRUD operations.

Provides repository functions for the OhlcvRow model including
bulk insert with upsert support, latest date detection, coverage
reporting, and gap marker management.

All functions take an AsyncSession as the first parameter to support
per-ticker transaction isolation (D-31).
"""

from datetime import date, datetime, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from fin_prediction.data.models.indicators import IndicatorRow
from fin_prediction.data.models.ohlcv import GapStatus, OhlcvRow

logger = structlog.get_logger("fin_prediction")

# Type alias for OHLCV row dicts
OhlcvDict = dict[str, date | str | float | int]


async def store_ohlcv_rows(
    session: AsyncSession,
    ticker: str,
    rows: list[dict],
) -> int:
    """Bulk insert normalized OHLCV rows with idempotent upsert.

    Uses PostgreSQL INSERT ... ON CONFLICT DO NOTHING to handle
    re-ingestion safely. Each row is inserted as an OhlcvRow with
    status='present' and available_at set server-side.

    Args:
        session: Active async database session.
        ticker: Ticker symbol for the rows being inserted (used for
                logging only — rows should already contain ticker).
        rows: List of dicts with keys: date, ticker, open, high, low,
              close, volume.

    Returns:
        Number of rows inserted (0 if all rows conflicted).
    """
    if not rows:
        logger.debug("store_ohlcv_no_rows", ticker=ticker)
        return 0

    # Prepare values for bulk insert
    values = []
    for row in rows:
        values.append({
            "date": row["date"],
            "ticker": row["ticker"],
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": int(row["volume"]),
            "status": GapStatus.PRESENT,
        })

    stmt = pg_insert(OhlcvRow).values(values)
    stmt = stmt.on_conflict_do_nothing(
        index_elements=["date", "ticker"],
    )

    await session.execute(stmt)
    await session.commit()

    logger.info(
        "store_ohlcv_success",
        ticker=ticker,
        rows=len(values),
    )
    return len(values)


async def get_latest_date(
    session: AsyncSession,
    ticker: str,
) -> date | None:
    """Get the latest available date for a ticker.

    Queries MAX(date) WHERE status = 'present' to determine the most
    recent trading day with real OHLCV data.

    Args:
        session: Active async database session.
        ticker: Ticker symbol to query.

    Returns:
        Latest date with present data, or None if no data exists.
    """
    query = select(func.max(OhlcvRow.date)).where(
        OhlcvRow.ticker == ticker,
        OhlcvRow.status == GapStatus.PRESENT,
    )
    result = await session.execute(query)
    return result.scalar()


async def get_ticker_coverage(
    session: AsyncSession,
    ticker: str,
) -> dict:
    """Get coverage statistics for a ticker.

    Returns aggregate statistics about the data quality for a given
    ticker including total rows, present rows, gaps, and date range.

    Args:
        session: Active async database session.
        ticker: Ticker symbol to query.

    Returns:
        Dict with keys: total_days, present_days, gap_count,
        first_date, last_date. Values are None if no data exists.
    """
    # Total row count
    total_query = select(func.count(OhlcvRow.date)).where(
        OhlcvRow.ticker == ticker,
    )
    total_result = await session.execute(total_query)
    total_days = total_result.scalar() or 0

    # Present row count
    present_query = select(func.count(OhlcvRow.date)).where(
        OhlcvRow.ticker == ticker,
        OhlcvRow.status == GapStatus.PRESENT,
    )
    present_result = await session.execute(present_query)
    present_days = present_result.scalar() or 0

    # Gap count (rows where status != 'present')
    gap_query = select(func.count(OhlcvRow.date)).where(
        OhlcvRow.ticker == ticker,
        OhlcvRow.status != GapStatus.PRESENT,
    )
    gap_result = await session.execute(gap_query)
    gap_count = gap_result.scalar() or 0

    # Date range
    min_query = select(func.min(OhlcvRow.date)).where(
        OhlcvRow.ticker == ticker,
    )
    min_result = await session.execute(min_query)
    first_date = min_result.scalar()

    max_query = select(func.max(OhlcvRow.date)).where(
        OhlcvRow.ticker == ticker,
    )
    max_result = await session.execute(max_query)
    last_date = max_result.scalar()

    # Point-in-time integrity range (D-06)
    min_avail_query = select(func.min(OhlcvRow.available_at)).where(
        OhlcvRow.ticker == ticker,
    )
    min_avail_result = await session.execute(min_avail_query)
    available_at_min = min_avail_result.scalar()

    max_avail_query = select(func.max(OhlcvRow.available_at)).where(
        OhlcvRow.ticker == ticker,
    )
    max_avail_result = await session.execute(max_avail_query)
    available_at_max = max_avail_result.scalar()

    # Gap breakdown by status type
    gap_breakdown_query = select(
        OhlcvRow.status,
        func.count(OhlcvRow.date),
    ).where(
        OhlcvRow.ticker == ticker,
        OhlcvRow.status != GapStatus.PRESENT,
    ).group_by(OhlcvRow.status)
    gap_breakdown_result = await session.execute(gap_breakdown_query)
    gap_breakdown = {str(row[0]): row[1] for row in gap_breakdown_result}

    return {
        "total_days": total_days,
        "present_days": present_days,
        "gap_count": gap_count,
        "gap_breakdown": gap_breakdown,
        "first_date": first_date,
        "last_date": last_date,
        "available_at_min": available_at_min,
        "available_at_max": available_at_max,
    }


async def count_gaps(
    session: AsyncSession,
    ticker: str,
) -> int:
    """Count the number of gap (non-present) rows for a ticker.

    Args:
        session: Active async database session.
        ticker: Ticker symbol to query.

    Returns:
        Number of rows where status != 'present' for the ticker.
    """
    query = select(func.count(OhlcvRow.date)).where(
        OhlcvRow.ticker == ticker,
        OhlcvRow.status != GapStatus.PRESENT,
    )
    result = await session.execute(query)
    return result.scalar() or 0


async def store_gap_markers(
    session: AsyncSession,
    ticker: str,
    gaps: list[tuple[date, str]],
) -> int:
    """Bulk insert gap marker rows with idempotent upsert.

    Creates OhlcvRow entries with zero OHLCV values and the
    appropriate gap status (e.g., 'weekend', 'holiday',
    'source_unavailable', 'data_gap').

    Uses INSERT ... ON CONFLICT DO NOTHING for idempotency.

    Args:
        session: Active async database session.
        ticker: Ticker symbol to associate with gap markers.
        gaps: List of (gap_date, gap_type) tuples where gap_type
              is a value from GapStatus enum (excluding 'present').

    Returns:
        Number of gap markers inserted.
    """
    if not gaps:
        return 0

    values = []
    for gap_date, gap_type in gaps:
        # Convert string gap_type to GapStatus enum
        try:
            status = GapStatus(gap_type)
        except ValueError:
            logger.warning(
                "store_gap_invalid_status",
                ticker=ticker,
                date=str(gap_date),
                status=gap_type,
            )
            continue

        values.append({
            "date": gap_date,
            "ticker": ticker,
            "open": 0.0,
            "high": 0.0,
            "low": 0.0,
            "close": 0.0,
            "volume": 0,
            "status": status,
        })

    if not values:
        return 0

    stmt = pg_insert(OhlcvRow).values(values)
    stmt = stmt.on_conflict_do_nothing(
        index_elements=["date", "ticker"],
    )

    await session.execute(stmt)
    await session.commit()

    logger.info(
        "store_gap_markers_success",
        ticker=ticker,
        gaps=len(values),
    )
    return len(values)


async def get_latest_indicators(
    session: AsyncSession,
    ticker: str,
    as_of_date: date | None = None,
) -> IndicatorRow | None:
    """Fetch the most recent IndicatorRow for a ticker.

    Args:
        session: Active async database session.
        ticker: Ticker symbol to query.
        as_of_date: Optional date filter — only return rows with date <= as_of_date.

    Returns:
        The latest IndicatorRow ordered by date descending, or None if
        no rows exist for the ticker.
    """
    query = (
        select(IndicatorRow)
        .where(IndicatorRow.ticker == ticker)
    )
    if as_of_date is not None:
        query = query.where(IndicatorRow.date <= as_of_date)
    query = query.order_by(IndicatorRow.date.desc()).limit(1)
    result = await session.execute(query)
    return result.scalar_one_or_none()


async def store_indicators(
    session: AsyncSession,
    indicator_rows: list[dict],
) -> int:
    """Bulk insert indicator rows with idempotent upsert.

    Uses PostgreSQL INSERT ... ON CONFLICT DO NOTHING on the
    (date, ticker) primary key for safe re-ingestion.

    Args:
        session: Active async database session.
        indicator_rows: List of dicts with keys matching IndicatorRow
                        columns: date, ticker, and indicator name keys
                        (e.g., rsi, macd, bb_upper, etc.). NaN values
                        should already be converted to None.

    Returns:
        Number of rows inserted (0 if all conflicted or input empty).
    """
    if not indicator_rows:
        logger.debug("store_indicators_no_rows")
        return 0

    stmt = pg_insert(IndicatorRow).values(indicator_rows)
    stmt = stmt.on_conflict_do_nothing(
        index_elements=["date", "ticker"],
    )

    await session.execute(stmt)
    await session.commit()

    logger.info(
        "store_indicators_success",
        rows=len(indicator_rows),
    )
    return len(indicator_rows)
