"""Test stubs for the ingestion pipeline.

Provides initial test coverage for the ingestion module including
function existence checks and normalization unit tests.

Full integration tests require a running TimescaleDB container
(marked with @pytest.mark.skipif for environments without Docker).
"""

from datetime import date

import pandas as pd
import pytest


@pytest.mark.asyncio
async def test_run_ingestion_function_exists():
    """Verify that run_ingestion is a callable async function."""
    from fin_prediction.data.ingest.ingestion import run_ingestion

    assert callable(run_ingestion)
    assert hasattr(run_ingestion, "__code__")


@pytest.mark.asyncio
async def test_ingest_result_dataclass():
    """Verify IngestResult has expected fields."""
    from fin_prediction.data.ingest.ingestion import IngestResult

    result = IngestResult(
        ticker="AAPL",
        status="success",
        rows_ingested=100,
        gap_markers_inserted=5,
        indicators_computed=15,
        duration_seconds=3.5,
    )
    assert result.ticker == "AAPL"
    assert result.status == "success"
    assert result.rows_ingested == 100
    assert result.gap_markers_inserted == 5
    assert result.indicators_computed == 15
    assert result.duration_seconds == 3.5
    assert result.error is None

    # Verify default values
    result_default = IngestResult(ticker="MSFT", status="skip")
    assert result_default.rows_ingested == 0
    assert result_default.error is None
    assert result_default.duration_seconds == 0.0


def test_normalize_ohlcv():
    """Test that normalize_ohlcv converts yfinance DataFrame to list of dicts."""
    from fin_prediction.data.ingest.datasource import normalize_ohlcv

    # Create a mock DataFrame matching yfinance output
    dates = pd.date_range("2024-01-01", periods=3, freq="D")
    df = pd.DataFrame(
        {
            "Open": [150.0, 151.0, 152.0],
            "High": [155.0, 156.0, 157.0],
            "Low": [149.0, 150.0, 151.0],
            "Close": [154.0, 155.0, 156.0],
            "Volume": [1000000, 1100000, 1200000],
            "Dividends": [0.0, 0.0, 0.0],
            "Stock Splits": [0.0, 0.0, 0.0],
        },
        index=dates,
    )

    result = normalize_ohlcv(df, "AAPL")

    # Verify schema
    assert len(result) == 3
    for row in result:
        assert "date" in row
        assert "ticker" in row
        assert "open" in row
        assert "high" in row
        assert "low" in row
        assert "close" in row
        assert "volume" in row

    # Verify ticker added
    assert all(r["ticker"] == "AAPL" for r in result)

    # Verify sorted by date ascending
    dates_in_result = [r["date"] for r in result]
    assert dates_in_result == sorted(dates_in_result)

    # Verify Dividends and Stock Splits dropped
    for row in result:
        assert "Dividends" not in row
        assert "Stock Splits" not in row


def test_normalize_ohlcv_handles_nan():
    """Test that normalize_ohlcv skips rows with NaN values."""
    from fin_prediction.data.ingest.datasource import normalize_ohlcv

    dates = pd.date_range("2024-01-01", periods=4, freq="D")
    df = pd.DataFrame(
        {
            "Open": [150.0, None, 152.0, 153.0],
            "High": [155.0, 156.0, None, 158.0],
            "Low": [149.0, 150.0, 151.0, None],
            "Close": [154.0, 155.0, 156.0, 157.0],
            "Volume": [1000000, 1100000, 1200000, 1300000],
        },
        index=dates,
    )

    result = normalize_ohlcv(df, "TEST")

    # Only the first row has no NaN
    assert len(result) == 1
    assert result[0]["open"] == 150.0


def test_normalize_ohlcv_empty_dataframe():
    """Test that normalize_ohlcv returns empty list for empty input."""
    from fin_prediction.data.ingest.datasource import normalize_ohlcv

    df = pd.DataFrame()
    result = normalize_ohlcv(df, "EMPTY")
    assert result == []


def test_normalize_ohlcv_no_matching_columns():
    """Test that normalize_ohlcv handles DataFrame with no OHLCV columns."""
    from fin_prediction.data.ingest.datasource import normalize_ohlcv

    df = pd.DataFrame({"SomeColumn": [1, 2, 3]})
    result = normalize_ohlcv(df, "BAD")
    assert result == []


@pytest.mark.skipif(
    True,
    reason="Requires running TimescaleDB container (docker compose up)",
)
@pytest.mark.asyncio
async def test_integration_store_ohlcv():
    """Integration test stub: requires TimescaleDB container."""
    pytest.skip("Integration test requires database container")
