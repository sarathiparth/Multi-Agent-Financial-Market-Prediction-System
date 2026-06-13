"""Ingestion pipeline orchestrator.

Provides the run_ingestion() function that coordinates per-ticker
data fetching, normalization, storage, gap detection, and indicator
computation.

Per D-24: Auto-detect latest available date per ticker.
Per D-25: Default 2 years of historical data for new tickers.
Per D-27: Fetch current day's data.
Per D-31: Per-ticker database transactions.
Per D-33: Structured JSON run log with per-ticker results.
"""

import asyncio
import time
from dataclasses import dataclass, field
from datetime import date, timedelta

import structlog

from fin_prediction.config.settings import Settings
from fin_prediction.data.ingest.datasource import DataSource, normalize_ohlcv
from fin_prediction.data.ingest.gap_detector import detect_and_mark_gaps
from fin_prediction.data.ingest.yahoo_source import YahooFinanceSource
from fin_prediction.data.indicators.calculator import compute_and_store_indicators
from fin_prediction.data.models.ohlcv import GapStatus
from fin_prediction.data.storage import engine as db_engine
from fin_prediction.data.storage import repository


@dataclass
class IngestResult:
    """Result of a single ticker ingestion.

    Captures all metrics for the ingestion run including status,
    row counts, and timing information for structured logging (D-33).
    """

    ticker: str
    status: str  # "success", "skip", "fail"
    rows_ingested: int = 0
    gap_markers_inserted: int = 0
    indicators_computed: int = 0
    error: str | None = None
    duration_seconds: float = 0.0


async def run_ingestion(
    settings: Settings,
    tickers: list[str] | None = None,
) -> list[IngestResult]:
    """Main ingestion orchestrator.

    Initializes the database engine and Yahoo Finance source, then
    iterates through tickers sequentially (respecting rate limits),
    ingesting data for each in its own transaction.

    Args:
        settings: Application settings containing DB connection,
                  ingestion configuration, and ticker universe.
        tickers: Optional list of tickers to ingest. If None, uses
                 settings.tickers.

    Returns:
        List of IngestResult, one per ticker, with status and metrics.
    """
    log = structlog.get_logger("fin_prediction")
    results: list[IngestResult] = []

    # Determine ticker list
    ticker_list = tickers if tickers is not None else settings.tickers

    if not ticker_list:
        log.warning("ingest_no_tickers")
        return results

    log.info(
        "ingest_start",
        tickers=ticker_list,
        count=len(ticker_list),
        rate_limit_delay=settings.ingestion.rate_limit_delay,
    )

    # Create data source
    source: DataSource = YahooFinanceSource(
        rate_limit_delay=settings.ingestion.rate_limit_delay,
        user_agent=settings.ingestion.user_agent,
        max_retries=settings.ingestion.max_retries,
        backoff_base=settings.ingestion.backoff_base,
        backoff_max=settings.ingestion.backoff_max,
    )

    # Initialize database engine
    await db_engine.init_engine(settings)

    # Sequential loop to respect rate limits (Phase 1)
    for ticker in ticker_list:
        ticker = ticker.strip().upper()
        async with db_engine.get_session() as session:
            result = await _ingest_single_ticker(session, ticker, source, settings)
            results.append(result)

        # Rate limiting between tickers
        await asyncio.sleep(settings.ingestion.rate_limit_delay)

    # Cleanup
    if isinstance(source, YahooFinanceSource):
        await source.close()
    await db_engine.close_engine()

    # Summary
    success_count = sum(1 for r in results if r.status == "success")
    skip_count = sum(1 for r in results if r.status == "skip")
    fail_count = sum(1 for r in results if r.status == "fail")
    total_rows = sum(r.rows_ingested for r in results)

    log.info(
        "ingest_complete",
        total_tickers=len(results),
        success=success_count,
        skipped=skip_count,
        failed=fail_count,
        total_rows_ingested=total_rows,
    )

    return results


async def _ingest_single_ticker(
    session,
    ticker: str,
    source: DataSource,
    settings: Settings,
) -> IngestResult:
    """Ingest data for a single ticker in its own transaction (D-31).

    Performs the full ingestion pipeline for one ticker:
    1. Auto-detect latest date from database
    2. Fetch new data from the data source
    3. Normalize OHLCV data
    4. Store in database
    5. Detect gaps (stub)
    6. Compute indicators (stub)

    Each ticker gets its own session with commit/rollback isolation.

    Args:
        session: Async database session for this ticker's transaction.
        ticker: Ticker symbol to ingest.
        source: Data source adapter implementing DataSource protocol.
        settings: Application settings for backfill defaults.

    Returns:
        IngestResult with status, metrics, and timing.
    """
    start_time = time.monotonic()
    log = structlog.get_logger("fin_prediction").bind(ticker=ticker)

    try:
        # 1. Auto-detect latest date (D-24)
        latest = await repository.get_latest_date(session, ticker)

        if latest is None:
            # No existing data — backfill from default_backfill_years ago (D-25)
            fetch_start = date.today() - timedelta(
                days=settings.ingestion.default_backfill_years * 365
            )
            log.info(
                "ingest_backfill",
                backfill_years=settings.ingestion.default_backfill_years,
                fetch_start=fetch_start.isoformat(),
            )
        else:
            # Incremental: fetch from latest + 1 day (D-24)
            fetch_start = latest + timedelta(days=1)
            log.info(
                "ingest_incremental",
                latest=latest.isoformat(),
                fetch_start=fetch_start.isoformat(),
            )

        fetch_end = date.today()  # D-27: fetch current day

        if fetch_start >= fetch_end:
            # Already up to date
            await session.commit()
            log.info("ingest_uptodate", latest=latest.isoformat() if latest else None)
            return IngestResult(
                ticker=ticker,
                status="skip",
                duration_seconds=time.monotonic() - start_time,
            )

        # 2. Fetch data from data source
        log.info(
            "ingest_fetch",
            fetch_start=fetch_start.isoformat(),
            fetch_end=fetch_end.isoformat(),
        )
        df = await source.fetch_history(ticker, start=fetch_start, end=fetch_end)

        # 3. Normalize OHLCV data
        rows = normalize_ohlcv(df, ticker)

        if not rows:
            log.warning("ingest_no_rows_after_normalize")
            await session.commit()
            return IngestResult(
                ticker=ticker,
                status="success",
                rows_ingested=0,
                duration_seconds=time.monotonic() - start_time,
            )

        # 4. Store OHLCV rows
        inserted = await repository.store_ohlcv_rows(session, ticker, rows)

        # 5. Detect gaps (stub — real in Plan 04)
        gaps = await detect_and_mark_gaps(session, ticker, rows)
        gap_count = 0
        if gaps:
            gap_count = await repository.store_gap_markers(session, ticker, gaps)

        # 6. Compute indicators (stub — real in Plan 05)
        ind_count = await compute_and_store_indicators(session, ticker, rows)

        # Note: store_ohlcv_rows already commits. We do an additional commit
        # to catch any gap markers or indicator rows that may have been inserted.
        # In Phase 1 with stubs, this is a no-op commit for gap markers.
        await session.commit()

        duration = time.monotonic() - start_time
        log.info(
            "ingest_success",
            rows=inserted,
            gaps=gap_count,
            indicators=ind_count,
            duration=f"{duration:.2f}s",
        )
        return IngestResult(
            ticker=ticker,
            status="success",
            rows_ingested=inserted,
            gap_markers_inserted=gap_count,
            indicators_computed=ind_count,
            duration_seconds=duration,
        )

    except Exception as e:
        await session.rollback()
        duration = time.monotonic() - start_time

        # Per D-15: Insert source_unavailable gap marker if fetch range was determined.
        # This prevents repeated retries of the same missing date on subsequent runs.
        if "fetch_start" in locals() and fetch_start is not None:
            try:
                await repository.store_gap_markers(
                    session,
                    ticker,
                    [(fetch_start, GapStatus.SOURCE_UNAVAILABLE.value)],
                )
                await session.commit()
                log.info("source_unavailable_marker_inserted", fetch_start=fetch_start.isoformat())
            except Exception as marker_err:
                log.warning(
                    "source_unavailable_marker_failed",
                    error=str(marker_err),
                )

        log.error("ingest_failed", error=str(e), duration=f"{duration:.2f}s")
        return IngestResult(
            ticker=ticker,
            status="fail",
            error=str(e),
            duration_seconds=duration,
        )
