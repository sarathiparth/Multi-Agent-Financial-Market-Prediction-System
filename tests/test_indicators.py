"""Test suite for TA-Lib indicator computation.

Tests cover:
- compute_all_indicators: 15 indicators (25 arrays), lookback enforcement
- _build_indicator_rows: NaN handling, row structure, all-NaN skipping
- compute_and_store_indicators: end-to-end with repository
- store_indicators: database persistence (integration, requires TimescaleDB)

TA-Lib MSI must be installed for full test execution. Tests that require
TA-Lib use importorskip("talib") to skip gracefully when not available.
"""

from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_ohlcv_300() -> pd.DataFrame:
    """Create 300 rows of mock OHLCV data (exceeds 250 lookback)."""
    dates = pd.date_range("2024-01-01", periods=300, freq="B")
    rng = np.random.default_rng(42)
    return pd.DataFrame({
        "open": 100.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "high": 102.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "low": 98.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "close": 100.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "volume": rng.integers(1_000_000, 10_000_000, 300),
    }, index=dates)


@pytest.fixture
def mock_ohlcv_100() -> pd.DataFrame:
    """Create 100 rows of mock OHLCV data (below 250 lookback)."""
    rng = np.random.default_rng(7)
    return pd.DataFrame({
        "open": 100.0 + np.cumsum(rng.normal(0, 0.5, 100)),
        "high": 102.0 + np.cumsum(rng.normal(0, 0.5, 100)),
        "low": 98.0 + np.cumsum(rng.normal(0, 0.5, 100)),
        "close": 100.0 + np.cumsum(rng.normal(0, 0.5, 100)),
        "volume": rng.integers(1_000_000, 10_000_000, 100),
    })


# ---------------------------------------------------------------------------
# compute_all_indicators tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_compute_all_indicators_returns_25_arrays(mock_ohlcv_300):
    """Verify compute_all_indicators returns 25 arrays of correct length."""
    talib = pytest.importorskip("talib", reason="TA-Lib not installed")

    from fin_prediction.data.indicators.calculator import compute_all_indicators

    result = compute_all_indicators(mock_ohlcv_300, min_lookback=250)

    # Should have 25 indicator arrays (15 indicators, some multi-column)
    assert len(result) == 25, (
        f"Expected 25 indicator arrays, got {len(result)}. "
        f"Keys: {sorted(result.keys())}"
    )

    # Each array should have length 300
    for name, arr in result.items():
        assert len(arr) == 300, (
            f"Array '{name}' has length {len(arr)}, expected 300"
        )

    # At minimum, the last 50 values should be non-NaN for most indicators
    # (TA-Lib lookback periods are at most ~50 for the longest indicators)
    non_nan_count = sum(~np.isnan(result["rsi"][-50:]).any())
    assert non_nan_count > 0, "No non-NaN values in last 50 RSIs"

    # Verify specific indicator parameters
    # RSI should have NaN in first ~13 values (timeperiod=14)
    rsi = result["rsi"]
    assert np.isnan(rsi[0]), "RSI first value should be NaN (lookback 14)"
    assert not np.isnan(rsi[-1]), "RSI last value should be valid"

    # MA checks: BB middle = SMA(20) which is the same as sma_20 column
    np.testing.assert_array_equal(
        result["bb_middle"],
        result["sma_20"],
        err_msg="bb_middle should equal sma_20 (both are SMA 20)",
    )


@pytest.mark.asyncio
async def test_compute_all_indicators_insufficient_data(mock_ohlcv_100):
    """Verify empty dict is returned when data is below 250-day lookback."""
    talib = pytest.importorskip("talib", reason="TA-Lib not installed")

    from fin_prediction.data.indicators.calculator import compute_all_indicators

    result = compute_all_indicators(mock_ohlcv_100, min_lookback=250)
    assert result == {}, (
        f"Expected empty dict for < 250 rows, got {len(result)} arrays"
    )


@pytest.mark.asyncio
async def test_compute_all_indicators_with_custom_lookback():
    """Verify custom min_lookback parameter works."""
    talib = pytest.importorskip("talib", reason="TA-Lib not installed")

    from fin_prediction.data.indicators.calculator import compute_all_indicators

    rng = np.random.default_rng(99)
    df = pd.DataFrame({
        "open": rng.normal(100, 1, 50),
        "high": rng.normal(102, 1, 50),
        "low": rng.normal(98, 1, 50),
        "close": rng.normal(100, 1, 50),
        "volume": rng.integers(1_000_000, 10_000_000, 50),
    })

    # With min_lookback=50, 50 rows should be sufficient
    result_50 = compute_all_indicators(df, min_lookback=50)
    assert len(result_50) == 25, "Should compute with custom lookback=50"

    # With min_lookback=100, 50 rows should be insufficient
    result_100 = compute_all_indicators(df, min_lookback=100)
    assert result_100 == {}, "Should return empty with lookback=100 for 50 rows"


# ---------------------------------------------------------------------------
# _build_indicator_rows tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_build_indicator_rows_basic_structure():
    """Verify _build_indicator_rows produces correct dict structure."""
    from fin_prediction.data.indicators.calculator import _build_indicator_rows

    # Create mock indicators: 5 rows, 3 indicator arrays
    n = 5
    indicators = {
        "rsi": np.array([np.nan, np.nan, 55.0, 60.0, 65.0]),
        "macd": np.array([np.nan, np.nan, 0.5, 0.7, 0.3]),
        "sma_20": np.array([np.nan, np.nan, 100.0, 101.0, 102.0]),
    }
    dates_list = [date(2024, 1, i + 1) for i in range(n)]

    rows = _build_indicator_rows("AAPL", dates_list, indicators)

    # Should have 3 rows (first 2 are all-NaN, skipped)
    assert len(rows) == 3, f"Expected 3 rows (skipping 2 all-NaN), got {len(rows)}"

    # Verify structure of first kept row
    row = rows[0]
    assert row["date"] == date(2024, 1, 3)
    assert row["ticker"] == "AAPL"
    assert row["rsi"] == 55.0
    assert row["macd"] == 0.5
    assert row["sma_20"] == 100.0

    # Verify all keys present (date, ticker + 3 indicators)
    expected_keys = {"date", "ticker", "rsi", "macd", "sma_20"}
    assert set(row.keys()) == expected_keys, (
        f"Row keys mismatch. Got: {set(row.keys())}"
    )


@pytest.mark.asyncio
async def test_build_indicator_rows_nan_handling():
    """Verify NaN values become None in output dicts."""
    from fin_prediction.data.indicators.calculator import _build_indicator_rows

    indicators = {
        "rsi": np.array([np.nan, 55.0]),
        "macd": np.array([np.nan, 0.5]),
    }
    dates_list = [date(2024, 1, 1), date(2024, 1, 2)]

    rows = _build_indicator_rows("AAPL", dates_list, indicators)

    # First row is all-NaN → skipped, only second row remains
    assert len(rows) == 1
    assert rows[0]["rsi"] == 55.0
    assert rows[0]["macd"] == 0.5


@pytest.mark.asyncio
async def test_build_indicator_rows_partial_nan():
    """Verify partial NaN produces None for NaN values, not skipped."""
    from fin_prediction.data.indicators.calculator import _build_indicator_rows

    indicators = {
        "rsi": np.array([np.nan, 55.0]),
        "macd": np.array([1.0, 0.5]),
    }
    dates_list = [date(2024, 1, 1), date(2024, 1, 2)]

    rows = _build_indicator_rows("AAPL", dates_list, indicators)

    # First row has rsi=NaN but macd valid → kept
    assert len(rows) == 2
    assert rows[0]["rsi"] is None, "Partial NaN should become None"
    assert rows[0]["macd"] == 1.0, "Non-NaN value should survive"


@pytest.mark.asyncio
async def test_build_indicator_rows_empty():
    """Verify empty indicators dict or dates list returns []."""
    from fin_prediction.data.indicators.calculator import _build_indicator_rows

    assert _build_indicator_rows("AAPL", [], {}) == []
    assert _build_indicator_rows("AAPL", [date(2024, 1, 1)], {}) == []


# ---------------------------------------------------------------------------
# compute_and_store_indicators tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_compute_and_store_indicators_skips_small_data():
    """Verify compute_and_store_indicators returns 0 for < 250 rows."""
    from fin_prediction.data.indicators.calculator import (
        compute_and_store_indicators,
    )

    # Create 100 mock OHLCV row dicts
    rows = [
        {
            "date": date(2024, 1, 1) + timedelta(days=i),
            "ticker": "AAPL",
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.5,
            "volume": 1_000_000,
        }
        for i in range(100)
    ]

    count = await compute_and_store_indicators(None, "AAPL", rows, min_lookback=250)
    assert count == 0, "Should return 0 for insufficient data"


@pytest.mark.asyncio
async def test_compute_and_store_indicators_empty_rows():
    """Verify compute_and_store_indicators returns 0 for empty rows."""
    from fin_prediction.data.indicators.calculator import (
        compute_and_store_indicators,
    )

    count = await compute_and_store_indicators(None, "AAPL", [], min_lookback=250)
    assert count == 0, "Should return 0 for empty rows"


@pytest.mark.asyncio
async def test_compute_and_store_indicators_stores_results(mock_ohlcv_300):
    """Verify compute_and_store_indicators calls repository.store_indicators."""
    talib = pytest.importorskip("talib", reason="TA-Lib not installed")

    from fin_prediction.data.indicators.calculator import (
        compute_and_store_indicators,
    )

    # Convert DataFrame to list of dicts with date column
    rows = mock_ohlcv_300.reset_index().rename(columns={"index": "date"}).to_dict("records")
    for r in rows:
        r["date"] = r["date"].date() if hasattr(r["date"], "date") else r["date"]

    # Mock the repository.store_indicators call
    with patch(
        "fin_prediction.data.indicators.calculator.repository.store_indicators",
        new_callable=AsyncMock,
        return_value=50,
    ) as mock_store:
        session_mock = AsyncMock()
        count = await compute_and_store_indicators(
            session_mock, "AAPL", rows, min_lookback=250,
        )

        # Should have called store_indicators
        mock_store.assert_awaited_once()
        assert count > 0, "Should store at least some indicator rows"


# ---------------------------------------------------------------------------
# Integration test: store_indicators (requires TimescaleDB container)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    True,
    reason="Requires running TimescaleDB container (docker compose up)",
)
@pytest.mark.asyncio
async def test_store_indicators(db_session):
    """Integration test: store indicator rows in TimescaleDB.

    Requires the db_session fixture from conftest.py which creates
    all tables before the test. Skipped by default — run with:
    docker compose up -d && pytest tests/test_indicators.py -k "not skipif"
    """
    from fin_prediction.data.indicators.calculator import (
        _build_indicator_rows,
        compute_all_indicators,
    )
    from fin_prediction.data.storage.repository import store_indicators

    # Create mock data with 300 rows
    rng = np.random.default_rng(42)
    dates = pd.date_range("2024-01-01", periods=300, freq="B")
    df = pd.DataFrame({
        "open": 100.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "high": 102.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "low": 98.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "close": 100.0 + np.cumsum(rng.normal(0, 0.5, 300)),
        "volume": rng.integers(1_000_000, 10_000_000, 300),
    })

    indicators = compute_all_indicators(df, min_lookback=250)
    assert len(indicators) == 25, "Should have 25 indicator arrays"

    indicator_rows = _build_indicator_rows(
        "AAPL",
        [d.date() for d in dates],
        indicators,
    )
    assert len(indicator_rows) > 0, "Should have some indicator rows"

    result = await store_indicators(db_session, indicator_rows)
    assert result == len(indicator_rows), "Should store all indicator rows"
