"""YahooFinance data source adapter with rate limiting and retry.

Provides the YahooFinanceSource class that implements the DataSource
protocol for fetching historical OHLCV data from Yahoo Finance via
the yfinance library.

Per D-28: Rate-limited with 3-5 second delays between ticker requests.
Per D-29: Reusable requests.Session with custom User-Agent header.
Per D-32: Exponential backoff retry (1s, 2s, 4s) with max 3 retries.
"""

import asyncio
import time
from datetime import date
from typing import Any

import pandas as pd
import requests
import structlog
import yfinance as yf

logger = structlog.get_logger("fin_prediction")


class YahooFinanceSource:
    """Data source adapter for Yahoo Finance.

    Implements the DataSource protocol for fetching historical
    OHLCV data using the yfinance library. Manages rate limiting,
    exponential backoff retry, and a reusable HTTP session.

    Not a singleton — instantiate per ingestion run.

    Attributes:
        _session: Reusable requests.Session with custom User-Agent.
        _delay: Minimum seconds between requests (rate limiting).
        _max_retries: Maximum number of retry attempts per fetch.
        _backoff_base: Base seconds for exponential backoff.
        _backoff_max: Maximum backoff seconds.
        _last_request_time: Timestamp of the last API request.
    """

    def __init__(
        self,
        rate_limit_delay: int = 4,
        user_agent: str | None = None,
        max_retries: int = 3,
        backoff_base: int = 1,
        backoff_max: int = 4,
    ) -> None:
        """Initialize the Yahoo Finance source adapter.

        Args:
            rate_limit_delay: Seconds between ticker requests (D-28).
            user_agent: Custom User-Agent header value. Defaults to
                        'fin-prediction/0.1.0'.
            max_retries: Maximum retry attempts per fetch (D-32).
            backoff_base: Base seconds for exponential backoff.
            backoff_max: Maximum seconds for backoff.
        """
        self._delay = rate_limit_delay
        self._max_retries = max_retries
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._last_request_time: float = 0.0

        # Reusable session per D-29
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": user_agent or "fin-prediction/0.1.0",
        })

    async def _rate_limit(self) -> None:
        """Enforce rate limiting delay between requests.

        Calculates time elapsed since the last request and sleeps
        for the remaining delay using asyncio.sleep().
        """
        if self._last_request_time == 0.0:
            self._last_request_time = time.monotonic()
            return

        elapsed = time.monotonic() - self._last_request_time
        remaining = self._delay - elapsed
        if remaining > 0:
            logger.debug("rate_limit_sleep", seconds=round(remaining, 2))
            await asyncio.sleep(remaining)

        self._last_request_time = time.monotonic()

    async def _fetch_with_retry(
        self,
        ticker: str,
        start: date | None = None,
        end: date | None = None,
    ) -> pd.DataFrame:
        """Fetch yfinance data with exponential backoff retry.

        Attempts to download historical data for the given ticker.
        On failure, retries with exponential backoff up to
        max_retries times.

        Args:
            ticker: Ticker symbol to fetch.
            start: Start date (inclusive).
            end: End date (inclusive).

        Returns:
            DataFrame with yfinance OHLCV columns. May be empty if
            the ticker has no data for the requested range.

        Raises:
            Exception: Re-raises the last exception after all retries
                       are exhausted.
        """
        last_exception: Exception | None = None

        for attempt in range(1 + self._max_retries):
            try:
                # Provide a requests session to yfinance
                df = await asyncio.to_thread(
                    yf.download,
                    tickers=ticker,
                    start=start,
                    end=end,
                    group_by="ticker",
                    auto_adjust=True,
                    session=self._session,
                )
                return df

            except Exception as e:
                last_exception = e
                if attempt < self._max_retries:
                    backoff = min(
                        self._backoff_base * (2**attempt),
                        self._backoff_max,
                    )
                    logger.warning(
                        "fetch_retry",
                        ticker=ticker,
                        attempt=attempt + 1,
                        max_retries=self._max_retries,
                        backoff=backoff,
                        error=str(e),
                    )
                    await asyncio.sleep(backoff)
                else:
                    logger.error(
                        "fetch_failed",
                        ticker=ticker,
                        attempts=attempt + 1,
                        error=str(e),
                    )

        # All retries exhausted — re-raise the last exception
        if last_exception is not None:
            raise last_exception

        return pd.DataFrame()

    async def fetch_history(
        self,
        ticker: str,
        start: date | None = None,
        end: date | None = None,
    ) -> pd.DataFrame:
        """Fetch historical OHLCV data from Yahoo Finance.

        Implements the DataSource protocol. Applies rate limiting
        before fetching and uses exponential backoff retry on failure.

        Args:
            ticker: Ticker symbol (e.g., 'AAPL').
            start: Start date (inclusive). If None, fetches max history.
            end: End date (inclusive). If None, fetches up to today.

        Returns:
            DataFrame with yfinance OHLCV columns: Open, High, Low,
            Close, Volume, Dividends, Stock Splits. Empty DataFrame
            if no data is available.
        """
        # Apply rate limiting before request
        await self._rate_limit()

        # Fetch with retry
        df = await self._fetch_with_retry(ticker, start=start, end=end)

        if df is None or df.empty:
            logger.info("fetch_no_data", ticker=ticker, start=start, end=end)
            return pd.DataFrame()

        return df

    async def close(self) -> None:
        """Clean up the reusable HTTP session."""
        self._session.close()
        logger.debug("yahoo_source_session_closed")

    @property
    def delay(self) -> int:
        """Return the rate limit delay in seconds."""
        return self._delay
