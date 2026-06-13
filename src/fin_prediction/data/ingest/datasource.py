"""DataSource Protocol and OHLCV normalization helper.

Defines the DataSource typing.Protocol that all data source adapters
must implement. Provides the normalize_ohlcv() function shared by the
ingestion pipeline.

Per D-30: Abstract DataSource interface via typing.Protocol — enables
adding alternative sources (e.g., Polygon, Alpha Vantage) without
refactoring ingestion logic.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol, runtime_checkable

import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


@dataclass
class FetchResult:
    """Structured result from a DataSource fetch.

    Attributes:
        ticker: The ticker symbol that was fetched.
        rows: Number of rows in the fetched DataFrame.
        fetch_start: Requested start date for the fetch range.
        fetch_end: Requested end date for the fetch range.
        fetched_at: Timestamp when the fetch was performed.
    """

    ticker: str
    rows: int
    fetch_start: date | None
    fetch_end: date | None
    fetched_at: datetime


@runtime_checkable
class DataSource(Protocol):
    """Protocol defining the contract for market data sources.

    All data source adapters (YahooFinanceSource, etc.) must implement
    this protocol to be usable by the ingestion pipeline.

    The fetch_history method returns a pandas DataFrame with columns
    matching yfinance convention: Open, High, Low, Close, Volume.
    The downstream normalize_ohlcv() converts these to lowercase.
    """

    async def fetch_history(
        self,
        ticker: str,
        start: date | None = None,
        end: date | None = None,
    ) -> pd.DataFrame:
        """Fetch historical OHLCV data for a ticker.

        Args:
            ticker: Ticker symbol (e.g., 'AAPL').
            start: Start date (inclusive). If None, fetch as far back
                   as the source provides.
            end: End date (inclusive). If None, fetch up to today.

        Returns:
            DataFrame with columns: Open, High, Low, Close, Volume,
            Dividends, Stock Splits (yfinance convention).
            Returns an empty DataFrame if no data is available.
        """
        ...


def normalize_ohlcv(df: pd.DataFrame, ticker: str) -> list[dict]:
    """Normalize a yfinance OHLCV DataFrame to a list of row dicts.

    Converts yfinance-capitalized column names to lowercase, drops
    Dividends and Stock Splits columns, adds the ticker string, and
    skips any rows where OHLCV values contain NaN.

    Args:
        df: Raw DataFrame from yfinance (columns: Open, High, Low,
            Close, Volume, Dividends, Stock Splits).
        ticker: Ticker symbol to add to each row dict.

    Returns:
        List of dicts sorted by date ascending, each with keys:
        date, ticker, open, high, low, close, volume. Empty list if
        the DataFrame is empty or all rows are NaN.
    """
    if df is None or df.empty:
        return []

    # Make a copy to avoid mutating the caller's DataFrame
    normalized = df.copy()

    # Drop columns not in our schema
    columns_to_drop = [c for c in ["Dividends", "Stock Splits", "Dividend", "Stock Split"] if c in normalized.columns]
    if columns_to_drop:
        normalized = normalized.drop(columns=columns_to_drop)

    # Rename columns to lowercase
    column_map = {
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Close": "close",
        "Volume": "volume",
    }
    for old_col, new_col in column_map.items():
        if old_col in normalized.columns:
            normalized = normalized.rename(columns={old_col: new_col})

    # Ensure we only have the columns we need
    required_cols = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required_cols if c not in normalized.columns]
    if missing:
        logger.warning("normalize_missing_columns", ticker=ticker, missing_columns=missing)
        return []

    # Keep only required columns
    normalized = normalized[required_cols]

    # Add ticker column
    normalized["ticker"] = ticker

    # Handle NaN values — skip rows with any NaN in OHLCV columns
    before = len(normalized)
    nan_mask = normalized[required_cols].isna().any(axis=1)
    if nan_mask.any():
        normalized = normalized[~nan_mask]
        skipped = before - len(normalized)
        if skipped > 0:
            logger.warning("normalize_skipped_nan_rows", ticker=ticker, count=skipped)

    # Reset index — the DataFrame index contains the date
    normalized = normalized.reset_index()

    # Rename the date index column appropriately
    # yfinance returns index named "Date" or "date"
    date_col = None
    for col_name in ["Date", "date", "index"]:
        if col_name in normalized.columns:
            date_col = col_name
            break

    if date_col is None:
        # The index name is the date column — it becomes a column after reset_index
        # pandas names it "index" by default
        date_col = "index"

    normalized = normalized.rename(columns={date_col: "date"})

    # Convert date column to date objects
    normalized["date"] = pd.to_datetime(normalized["date"]).dt.date

    # Sort by date ascending
    normalized = normalized.sort_values("date").reset_index(drop=True)

    # Convert to list of dicts
    rows = normalized.to_dict(orient="records")

    return rows
