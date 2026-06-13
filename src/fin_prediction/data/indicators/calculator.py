"""TA-Lib indicator computation for 15 technical indicators.

Provides compute_all_indicators() that computes all indicators from OHLCV
DataFrames using TA-Lib, _build_indicator_rows() that converts numpy arrays
to DB-ready dicts, and compute_and_store_indicators() that coordinates
computation and storage into the indicators hypertable.

Per D-19: TA-Lib for indicator computation.
Per D-20: 15 indicators (RSI, MACD, BB, SMA, EMA, ADX, Stoch, OBV, ATR,
           Ichimoku, ROC, CCI, Williams %R, VWAP, Keltner Channels).
Per D-21: Indicators computed on ingestion and stored.
Per D-22: 250-day minimum lookback enforced before computation.
Per D-23: Wide schema (one column per indicator).
"""

from datetime import date
from typing import Any

import numpy as np
import pandas as pd
import structlog
import talib

from fin_prediction.data.storage import repository

logger = structlog.get_logger("fin_prediction")

# Indicator names matching IndicatorRow model columns (25 indicators)
INDICATOR_COLUMNS: list[str] = [
    "rsi",
    "macd",
    "macd_signal",
    "macd_hist",
    "roc",
    "cci",
    "williams_r",
    "sma_20",
    "ema_20",
    "adx",
    "bb_upper",
    "bb_middle",
    "bb_lower",
    "atr",
    "keltner_upper",
    "keltner_lower",
    "obv",
    "vwap",
    "stoch_k",
    "stoch_d",
    "ichimoku_tenkan",
    "ichimoku_kijun",
    "ichimoku_senkou_a",
    "ichimoku_senkou_b",
    "ichimoku_chikou",
]


def compute_all_indicators(
    df: pd.DataFrame,
    min_lookback: int = 250,
) -> dict[str, np.ndarray]:
    """Compute all 15 technical indicators from an OHLCV DataFrame.

    Args:
        df: DataFrame with columns: open, high, low, close, volume.
            Must be sorted ascending by date (typically from OHLCV ingestion).
        min_lookback: Minimum number of rows required (D-22 enforcement).
                      Default 250 trading days.

    Returns:
        Dict mapping indicator name -> numpy array of shape (len(df),).
        Returns empty dict if len(df) < min_lookback.
        Values near the start of each array may be NaN due to TA-Lib's
        internal lookback periods.
    """
    # Extract numpy arrays as np.float64 (TA-Lib requires float64)
    close = df["close"].values.astype(np.float64)
    high = df["high"].values.astype(np.float64)
    low = df["low"].values.astype(np.float64)
    volume = df["volume"].values.astype(np.float64)
    _ = df["open"].values.astype(np.float64)  # kept for future use

    # D-22: Enforce minimum lookback
    if len(close) < min_lookback:
        logger.warning(
            "indicator_insufficient_lookback",
            rows=len(close),
            min_lookback=min_lookback,
        )
        return {}

    result: dict[str, np.ndarray] = {}

    # --- Momentum Indicators ---
    result["rsi"] = talib.RSI(close, timeperiod=14)
    result["roc"] = talib.ROC(close, timeperiod=10)
    result["cci"] = talib.CCI(high, low, close, timeperiod=20)
    result["williams_r"] = talib.WILLR(high, low, close, timeperiod=14)

    # MACD (3 arrays)
    macd, macd_signal, macd_hist = talib.MACD(
        close, fastperiod=12, slowperiod=26, signalperiod=9,
    )
    result["macd"] = macd
    result["macd_signal"] = macd_signal
    result["macd_hist"] = macd_hist

    # --- Trend Indicators ---
    result["sma_20"] = talib.SMA(close, timeperiod=20)
    result["ema_20"] = talib.EMA(close, timeperiod=20)
    result["adx"] = talib.ADX(high, low, close, timeperiod=14)

    # --- Bollinger Bands (3 arrays) ---
    bb_upper, bb_middle, bb_lower = talib.BBANDS(
        close, timeperiod=20, nbdevup=2, nbdevdn=2,
    )
    result["bb_upper"] = bb_upper
    result["bb_middle"] = bb_middle
    result["bb_lower"] = bb_lower

    # --- Volatility ---
    result["atr"] = talib.ATR(high, low, close, timeperiod=14)

    # Keltner Channels (EMA 20 +/- ATR 10 * 2)
    ema_20_val = talib.EMA(close, timeperiod=20)
    atr_10 = talib.ATR(high, low, close, timeperiod=10)
    result["keltner_upper"] = ema_20_val + atr_10 * 2
    result["keltner_lower"] = ema_20_val - atr_10 * 2

    # --- Volume Indicators ---
    result["obv"] = talib.OBV(close, volume)

    # VWAP: cumulative(typical_price * volume) / cumulative(volume)
    typical_price = (high + low + close) / 3.0
    with np.errstate(divide="ignore", invalid="ignore"):
        cum_tp_vol = np.cumsum(typical_price * volume)
        cum_vol = np.cumsum(volume)
        vwap = np.where(cum_vol > 0, cum_tp_vol / cum_vol, np.nan)
    result["vwap"] = vwap

    # --- Stochastic ---
    stoch_k, stoch_d = talib.STOCH(
        high, low, close, fastk_period=14, slowk_period=3, slowd_period=3,
    )
    result["stoch_k"] = stoch_k
    result["stoch_d"] = stoch_d

    # --- Ichimoku Cloud (5 arrays) ---
    tenkan = (talib.MAX(high, 9) + talib.MIN(low, 9)) / 2.0
    kijun = (talib.MAX(high, 26) + talib.MIN(low, 26)) / 2.0

    # Senkou Span A: midpoint of tenkan & kijun, shifted forward 26 periods
    senkou_a = np.roll((tenkan + kijun) / 2.0, 26)
    senkou_a[:26] = np.nan

    # Senkou Span B: midpoint of 52-period high/low, shifted forward 26 periods
    senkou_b = np.roll(
        (talib.MAX(high, 52) + talib.MIN(low, 52)) / 2.0, 26,
    )
    senkou_b[:26] = np.nan

    # Chikou Span: close shifted backward 26 periods
    chikou = np.roll(close, -26)
    chikou[-26:] = np.nan

    result["ichimoku_tenkan"] = tenkan
    result["ichimoku_kijun"] = kijun
    result["ichimoku_senkou_a"] = senkou_a
    result["ichimoku_senkou_b"] = senkou_b
    result["ichimoku_chikou"] = chikou

    logger.debug(
        "indicators_computed",
        arrays=len(result),
        rows=len(close),
    )
    return result


def _build_indicator_rows(
    ticker: str,
    dates: list[date],
    indicators: dict[str, np.ndarray],
) -> list[dict[str, Any]]:
    """Convert indicator arrays to DB-ready row dicts.

    Iterates over the date index and builds one dict per row with
    'date', 'ticker', and one key per indicator column. NaN values
    are converted to None (which SQLAlchemy maps to SQL NULL).

    Rows where ALL indicators are NaN (start of lookback period) are
    skipped to avoid storing all-NULL rows.

    Args:
        ticker: Ticker symbol for the rows.
        dates: List of dates corresponding to each row index.
        indicators: Dict mapping indicator name -> numpy array.

    Returns:
        List of dicts ready for bulk insert via repository.store_indicators().
    """
    if not indicators or not dates:
        return []

    n_rows = len(dates)
    indicator_names = list(indicators.keys())
    rows: list[dict[str, Any]] = []

    for i in range(n_rows):
        row: dict[str, Any] = {
            "date": dates[i],
            "ticker": ticker,
        }

        nan_count = 0
        for name in indicator_names:
            arr = indicators[name]
            value = arr[i] if i < len(arr) else np.nan

            if isinstance(value, (float, np.floating)) and np.isnan(value):
                row[name] = None
                nan_count += 1
            else:
                row[name] = float(value)

        # Skip rows where ALL indicators are NaN (before lookback period)
        if nan_count == len(indicator_names):
            continue

        # Log partial NaN counts at DEBUG level
        if nan_count > 0 and nan_count < len(indicator_names):
            logger.debug(
                "indicator_partial_nan",
                ticker=ticker,
                date=str(dates[i]),
                nan_count=nan_count,
                total=len(indicator_names),
            )

        rows.append(row)

    logger.debug(
        "indicator_rows_built",
        ticker=ticker,
        total_rows=n_rows,
        kept_rows=len(rows),
        skipped_rows=n_rows - len(rows),
    )
    return rows


async def compute_and_store_indicators(
    session,
    ticker: str,
    ohlcv_rows: list[dict],
    min_lookback: int = 250,
) -> int:
    """Compute indicators from OHLCV rows and store in the database.

    Orchestrates the full pipeline:
    1. Build a DataFrame from ohlcv_rows (sorted ascending by date).
    2. Check minimum lookback — skip if insufficient data.
    3. Call compute_all_indicators() for 15 TA-Lib indicators.
    4. Convert numpy arrays to DB-ready dicts via _build_indicator_rows().
    5. Store via repository.store_indicators().
    6. Log count and return.

    Args:
        session: Async database session for storage.
        ticker: Ticker symbol being processed.
        ohlcv_rows: List of OHLCV row dicts (must have date, open, high,
                    low, close, volume keys). Must be sorted ascending by date.
        min_lookback: Minimum rows required for indicator computation.
                      Default 250 trading days (D-22).

    Returns:
        Number of indicator rows stored in the database. Returns 0 if
        insufficient data or no indicators were computed.
    """
    log = logger.bind(ticker=ticker)

    if not ohlcv_rows:
        log.debug("indicator_no_ohlcv_rows")
        return 0

    # Build DataFrame from ohlcv_rows (assumed sorted ascending by date)
    df = pd.DataFrame(ohlcv_rows)

    # Ensure we have the required OHLCV columns
    required = {"open", "high", "low", "close", "volume"}
    available = set(df.columns)
    if not required.issubset(available):
        missing = required - available
        log.warning("indicator_missing_columns", missing=sorted(missing))
        return 0

    # D-22: Enforce minimum lookback
    if len(df) < min_lookback:
        log.warning(
            "indicator_insufficient_lookback",
            rows=len(df),
            min_lookback=min_lookback,
        )
        return 0

    # Compute all 15 indicators
    indicators = compute_all_indicators(df, min_lookback=min_lookback)
    if not indicators:
        log.warning("indicator_computation_returned_empty")
        return 0

    # Extract dates in order (use "date" column, or assume range index for mock data)
    if "date" in df.columns:
        dates_list = df["date"].tolist()
    else:
        # Fallback for mock/test DataFrames without explicit date column
        dates_list = [date.today() for _ in range(len(df))]

    # Convert to DB-ready row dicts
    indicator_rows = _build_indicator_rows(ticker, dates_list, indicators)
    if not indicator_rows:
        log.warning("indicator_no_rows_after_build")
        return 0

    # Store to database (idempotent upsert via on_conflict_do_nothing)
    stored_count = await repository.store_indicators(session, indicator_rows)

    log.info(
        "indicator_stored",
        rows=stored_count,
        total_possible=len(ohlcv_rows),
    )
    return stored_count
