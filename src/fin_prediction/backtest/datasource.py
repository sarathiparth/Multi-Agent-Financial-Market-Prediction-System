from datetime import date
from typing import Protocol, runtime_checkable

import pandas as pd


@runtime_checkable
class BacktestDataSource(Protocol):
    async def get_indicator_data(
        self,
        ticker: str,
        start: date,
        end: date,
        as_of_date: date,
    ) -> pd.DataFrame:
        ...

    async def get_price_data(
        self,
        ticker: str,
        start: date,
        end: date,
    ) -> pd.DataFrame:
        ...

    async def is_ticker_delisted(self, ticker: str) -> bool:
        ...


class DbBacktestDataSource:
    async def get_indicator_data(
        self,
        ticker: str,
        start: date,
        end: date,
        as_of_date: date,
    ) -> pd.DataFrame:
        from fin_prediction.data.models.indicators import IndicatorRow
        from fin_prediction.data.storage.engine import get_session
        from sqlalchemy import select

        async with get_session() as session:
            query = (
                select(IndicatorRow)
                .where(
                    IndicatorRow.ticker == ticker,
                    IndicatorRow.date >= start,
                    IndicatorRow.date <= end,
                    IndicatorRow.date <= as_of_date,
                )
                .order_by(IndicatorRow.date)
            )
            result = await session.execute(query)
            rows = result.scalars().all()
        if not rows:
            return pd.DataFrame()
        data = [r.__dict__ for r in rows]
        for d in data:
            d.pop("_sa_instance_state", None)
        return pd.DataFrame(data)

    async def get_price_data(
        self,
        ticker: str,
        start: date,
        end: date,
    ) -> pd.DataFrame:
        from fin_prediction.data.models.ohlcv import OhlcvRow
        from fin_prediction.data.storage.engine import get_session
        from sqlalchemy import select

        async with get_session() as session:
            query = (
                select(OhlcvRow)
                .where(
                    OhlcvRow.ticker == ticker,
                    OhlcvRow.date >= start,
                    OhlcvRow.date <= end,
                )
                .order_by(OhlcvRow.date)
            )
            result = await session.execute(query)
            rows = result.scalars().all()
        if not rows:
            return pd.DataFrame()
        data = [r.__dict__ for r in rows]
        for d in data:
            d.pop("_sa_instance_state", None)
        return pd.DataFrame(data)

    async def is_ticker_delisted(self, ticker: str) -> bool:
        return False
