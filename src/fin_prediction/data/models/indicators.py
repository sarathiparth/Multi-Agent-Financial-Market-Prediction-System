"""Technical indicators model — wide schema, one column per indicator.

Defines the IndicatorRow ORM model for the 'indicators' hypertable.
Wide schema per D-23: one column per indicator, one row per ticker
per day. All 15 indicators from D-20 are mapped to individual columns.

Per D-03: Separate hypertable for stored technical indicators.
Ichimoku uses 5 columns (tenkan, kijun, senkou_a, senkou_b, chikou).
"""

from sqlalchemy import Column, Date, DateTime, Float, String, func

from fin_prediction.data.models.base import Base


class IndicatorRow(Base):
    """Technical indicators row — wide schema.

    Maps to the 'indicators' TimescaleDB hypertable.
    Composite primary key (date, ticker) satisfies TimescaleDB requirement
    that the partition column is part of any unique/PK constraint.

    All columns except PKs and computed_at are nullable Float — indicators
    may not be computable for rows with insufficient lookback data.
    """

    __tablename__ = "indicators"

    # Composite primary key (same pattern as OhlcvRow)
    date: Column[Date] = Column(
        Date,
        primary_key=True,
        comment="Trading date (part of composite PK with ticker)",
    )
    ticker: Column[str] = Column(
        String(10),
        primary_key=True,
        comment="Ticker symbol (part of composite PK with date)",
    )

    # --- Momentum Indicators ---
    rsi: Column[float | None] = Column(Float, nullable=True, comment="Relative Strength Index (14)")
    macd: Column[float | None] = Column(
        Float, nullable=True, comment="MACD line (12, 26, 9)"
    )
    macd_signal: Column[float | None] = Column(
        Float, nullable=True, comment="MACD signal line"
    )
    macd_hist: Column[float | None] = Column(
        Float, nullable=True, comment="MACD histogram"
    )
    roc: Column[float | None] = Column(
        Float, nullable=True, comment="Rate of Change (10)"
    )
    cci: Column[float | None] = Column(
        Float, nullable=True, comment="Commodity Channel Index (20)"
    )
    williams_r: Column[float | None] = Column(
        Float, nullable=True, comment="Williams %R (14)"
    )

    # --- Trend Indicators ---
    sma_20: Column[float | None] = Column(
        Float, nullable=True, comment="Simple Moving Average (20)"
    )
    ema_20: Column[float | None] = Column(
        Float, nullable=True, comment="Exponential Moving Average (20)"
    )
    adx: Column[float | None] = Column(
        Float, nullable=True, comment="Average Directional Index (14)"
    )

    # --- Bollinger Bands ---
    bb_upper: Column[float | None] = Column(
        Float, nullable=True, comment="Bollinger Band upper (20, 2)"
    )
    bb_middle: Column[float | None] = Column(
        Float, nullable=True, comment="Bollinger Band middle/SMA (20)"
    )
    bb_lower: Column[float | None] = Column(
        Float, nullable=True, comment="Bollinger Band lower (20, 2)"
    )

    # --- Volatility Indicators ---
    atr: Column[float | None] = Column(
        Float, nullable=True, comment="Average True Range (14)"
    )
    keltner_upper: Column[float | None] = Column(
        Float, nullable=True, comment="Keltner Channel upper (EMA 20, ATR 10 × 2)"
    )
    keltner_lower: Column[float | None] = Column(
        Float, nullable=True, comment="Keltner Channel lower (EMA 20, ATR 10 × 2)"
    )

    # --- Volume Indicators ---
    obv: Column[float | None] = Column(
        Float, nullable=True, comment="On-Balance Volume"
    )
    vwap: Column[float | None] = Column(
        Float, nullable=True, comment="Volume-Weighted Average Price"
    )

    # --- Stochastic ---
    stoch_k: Column[float | None] = Column(
        Float, nullable=True, comment="Stochastic %K (14, 3)"
    )
    stoch_d: Column[float | None] = Column(
        Float, nullable=True, comment="Stochastic %D (14, 3, 3)"
    )

    # --- Ichimoku Cloud (5 lines) ---
    ichimoku_tenkan: Column[float | None] = Column(
        Float, nullable=True, comment="Ichimoku Tenkan-sen (conversion line, 9)"
    )
    ichimoku_kijun: Column[float | None] = Column(
        Float, nullable=True, comment="Ichimoku Kijun-sen (base line, 26)"
    )
    ichimoku_senkou_a: Column[float | None] = Column(
        Float, nullable=True, comment="Ichimoku Senkou Span A (leading span, 26)"
    )
    ichimoku_senkou_b: Column[float | None] = Column(
        Float, nullable=True, comment="Ichimoku Senkou Span B (leading span, 52)"
    )
    ichimoku_chikou: Column[float | None] = Column(
        Float, nullable=True, comment="Ichimoku Chikou Span (lagging span, 26)"
    )

    # --- Timestamp ---
    computed_at: Column[DateTime] = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Timestamp when indicators were computed",
    )

    __table_args__: dict = {
        "comment": "Technical indicators — wide schema, one row per ticker per day"
    }
