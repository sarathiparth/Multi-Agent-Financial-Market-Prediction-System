"""OHLCV market data model with GapStatus enum and point-in-time integrity.

Defines the OhlcvRow ORM model for the 'market_data' hypertable and the
GapStatus enum for tracking data quality and missing data intervals.

Per D-02: Single hypertable for all tickers — partitioned by time with
ticker as partition dimension.
Per D-06: Row-level available_at timestamp on each OHLCV row.
Per D-13: Gap marker rows with status enum.
"""

import enum
from datetime import timezone as tz

from sqlalchemy import BigInteger, Column, Date, DateTime, Enum, Float, String, func

from fin_prediction.data.models.base import Base


class GapStatus(enum.Enum):
    """Classification of data availability for a given (date, ticker) pair.

    Members:
        PRESENT: Real OHLCV data exists for this date/ticker.
        WEEKEND: Date falls on a weekend — no trading expected.
        HOLIDAY: Exchange holiday — no trading expected.
        SOURCE_UNAVAILABLE: Data source fetch failed (API error, rate limit, etc.).
        DATA_GAP: Expected trading day but no data available and no known reason.
    """

    PRESENT = "present"
    WEEKEND = "weekend"
    HOLIDAY = "holiday"
    SOURCE_UNAVAILABLE = "source_unavailable"
    DATA_GAP = "data_gap"


class OhlcvRow(Base):
    """OHLCV market data row with point-in-time integrity.

    Maps to the 'market_data' TimescaleDB hypertable.
    Composite primary key (date, ticker) satisfies TimescaleDB requirement
    that the partition column is part of any unique/PK constraint.

    The available_at column is set by the database on INSERT via server_default
    (func.now()), ensuring point-in-time integrity for as-of queries.
    """

    __tablename__ = "market_data"

    date: Column[Date] = Column(
        Date,
        primary_key=True,
        comment="Trading date (part of composite PK with ticker)",
    )
    ticker: Column[String] = Column(
        String(10),
        primary_key=True,
        comment="Ticker symbol (part of composite PK with date)",
    )
    open: Column[float] = Column(Float, nullable=False, comment="Opening price")
    high: Column[float] = Column(Float, nullable=False, comment="Highest price during the session")
    low: Column[float] = Column(Float, nullable=False, comment="Lowest price during the session")
    close: Column[float] = Column(Float, nullable=False, comment="Closing price")
    volume: Column[int] = Column(BigInteger, nullable=False, comment="Trading volume")
    available_at: Column[DateTime] = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Point-in-time integrity timestamp (set by DB on INSERT)",
    )
    status: Column[GapStatus] = Column(
        Enum(GapStatus),
        nullable=False,
        default=GapStatus.PRESENT,
        comment="Data quality/gap classification (PRESENT for real data)",
    )

    __table_args__: dict = {"comment": "OHLCV market data with point-in-time integrity"}
