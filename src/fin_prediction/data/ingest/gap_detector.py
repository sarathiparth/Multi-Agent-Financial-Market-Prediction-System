"""Gap detection using exchange_calendars trading calendar.

Detects missing trading days by comparing the expected trading sessions
(from exchange_calendars) against the actual OHLCV rows received from
the data source. Classifies each missing date as WEEKEND, HOLIDAY, or
DATA_GAP.

Per D-13: Gap marker rows with status enum (present, weekend, holiday,
source_unavailable, data_gap).
Per D-14: exchange_calendars library for trading calendar data.
Per D-16: Gap detection runs inline during ingestion.
Per D-17: Full-day granularity only.
"""

from datetime import date, timedelta
from typing import Optional

import exchange_calendars as xcals
import structlog

from fin_prediction.data.models.ohlcv import GapStatus

logger = structlog.get_logger("fin_prediction")


def _build_holiday_set(calendar) -> set[date]:
    """Build a set of all known holiday dates from the exchange calendar.

    Combines regular holidays (rule-based, e.g., "New Year's Day",
    "Christmas") with ad-hoc holidays (unscheduled closures like
    9/11/2001).

    Args:
        calendar: An exchange_calendars ExchangeCalendar instance.

    Returns:
        Set of datetime.date objects representing all holidays.
    """
    regular = {d.date() for d in calendar.regular_holidays.holidays()}
    adhoc = {d.date() for d in calendar.adhoc_holidays}
    return regular | adhoc


async def detect_and_mark_gaps(
    session,
    ticker: str,
    ohlcv_rows: list[dict],
    exchange: str = "XNYS",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> list[tuple[date, str]]:
    """Detect missing trading days and classify gaps.

    Compares expected trading sessions (from exchange_calendars) against
    the actual OHLCV rows to identify missing dates. Each missing date
    is classified as WEEKEND, HOLIDAY, or DATA_GAP.

    Per D-15: SOURCE_UNAVAILABLE is NOT set here — it is set in
    ingestion.py's exception handler when fetch fails.

    Args:
        session: Database session (reserved for future direct storage use).
        ticker: Ticker symbol to check.
        ohlcv_rows: List of normalized OHLCV row dicts containing 'date' key.
        exchange: Exchange market identifier code (default: XNYS for NYSE).
        start_date: Optional explicit start date. If None, derived from
                    ohlcv_rows min date minus 5-day buffer.
        end_date: Optional explicit end date. If None, derived from
                  ohlcv_rows max date.

    Returns:
        List of (date, status_string) tuples sorted by date, where
        status_string is one of: 'weekend', 'holiday', 'data_gap'.
        Returns empty list if calendar cannot be loaded or no gaps found.
    """
    log = logger.bind(ticker=ticker, exchange=exchange)

    # 1. Determine date range from data or explicit params
    if not ohlcv_rows and start_date is None:
        log.debug("gap_detector_no_data")
        return []

    # Extract dates from ohlcv_rows if available
    dates_in_data = [row["date"] for row in ohlcv_rows if "date" in row]

    if start_date is not None:
        check_start = start_date
    else:
        if not dates_in_data:
            log.debug("gap_detector_no_dates_in_rows")
            return []
        # Add 5-day buffer before min date to catch leading gaps
        check_start = min(dates_in_data) - timedelta(days=5)

    if end_date is not None:
        check_end = end_date
    else:
        if not dates_in_data:
            return []
        check_end = max(dates_in_data)

    # 2. Load calendar via exchange_calendars
    try:
        calendar = xcals.get_calendar(exchange)
    except Exception as e:
        log.warning("gap_detector_calendar_load_failed", error=str(e))
        return []

    # 3. Get expected trading sessions in the range
    try:
        sessions = calendar.sessions_in_range(
            check_start.strftime("%Y-%m-%d"),
            check_end.strftime("%Y-%m-%d"),
        )
        expected_dates: set[date] = {s.date() for s in sessions}
    except Exception as e:
        log.warning("gap_detector_sessions_failed", error=str(e))
        return []

    # 4. Compute actual dates from ohlcv_rows
    actual_dates: set[date] = set(dates_in_data)

    # 5. Find missing = expected but not actual
    missing_dates = expected_dates - actual_dates

    if not missing_dates:
        log.debug(
            "gap_detector_no_gaps",
            check_start=check_start.isoformat(),
            check_end=check_end.isoformat(),
            expected_count=len(expected_dates),
        )
        return []

    # 6. Classify missing dates
    # Build holiday set once for efficient membership checks
    holiday_set = _build_holiday_set(calendar)

    gaps: list[tuple[date, str]] = []
    counts: dict[str, int] = {}

    for d in sorted(missing_dates):
        if d.weekday() >= 5:  # Saturday=5, Sunday=6
            status = GapStatus.WEEKEND.value
        elif d in holiday_set:
            status = GapStatus.HOLIDAY.value
        else:
            status = GapStatus.DATA_GAP.value

        gaps.append((d, status))
        counts[status] = counts.get(status, 0) + 1

    # 7. Log gap breakdown
    log.info(
        "gap_detector_found_gaps",
        total_gaps=len(gaps),
        breakdown=counts,
        check_start=check_start.isoformat(),
        check_end=check_end.isoformat(),
        expected_days=len(expected_dates),
        actual_days=len(actual_dates),
    )

    return gaps
