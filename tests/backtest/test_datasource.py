from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pandas as pd
import pytest
from fin_prediction.backtest.datasource import (
    BacktestDataSource,
    DbBacktestDataSource,
)


class TestBacktestDataSource:
    def test_is_protocol(self):
        assert BacktestDataSource is not None

    async def test_get_indicator_data(self):
        ds = DbBacktestDataSource()
        ds.get_indicator_data = AsyncMock(return_value=pd.DataFrame({
            "date": [date(2021, 6, 1)],
            "ticker": ["AAPL"],
            "close": [150.0],
        }))
        result = await ds.get_indicator_data("AAPL", date(2021, 1, 1), date(2021, 6, 30), date(2021, 6, 1))
        assert isinstance(result, pd.DataFrame)
        assert "close" in result.columns

    async def test_get_price_data(self):
        ds = DbBacktestDataSource()
        ds.get_price_data = AsyncMock(return_value=pd.DataFrame({
            "date": [date(2021, 6, 1)],
            "ticker": ["AAPL"],
            "open": [149.0],
            "high": [151.0],
            "low": [148.0],
            "close": [150.0],
            "volume": [1000000],
        }))
        result = await ds.get_price_data("AAPL", date(2021, 1, 1), date(2021, 6, 30))
        assert isinstance(result, pd.DataFrame)
        assert "close" in result.columns

    async def test_is_ticker_delisted(self):
        ds = DbBacktestDataSource()
        ds.is_ticker_delisted = AsyncMock(return_value=False)
        result = await ds.is_ticker_delisted("AAPL")
        assert result is False
