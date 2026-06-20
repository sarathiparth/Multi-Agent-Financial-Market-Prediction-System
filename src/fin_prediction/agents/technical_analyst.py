"""Technical Analysis Agent — deterministic, LLM-free signal generator.

Reads the latest pre-computed IndicatorRow from the database, applies
hard-coded threshold rules to all 25 indicator columns, and returns a
structured AgentReport with direction, confidence, and reasoning.

The agent is registered at import time so the orchestration fan-out node
can discover it without graph modifications.
"""

import asyncio
from collections import Counter
from datetime import date
from typing import Literal

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fin_prediction.data.models.indicators import IndicatorRow
from fin_prediction.data.models.ohlcv import GapStatus, OhlcvRow
from fin_prediction.data.storage.engine import get_session
from fin_prediction.data.storage.repository import get_latest_indicators
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import register_agent

logger = structlog.get_logger("fin_prediction")

Signal = Literal["bullish", "bearish", "neutral"]

# ---------------------------------------------------------------------------
# Threshold constants (D-03)
# ---------------------------------------------------------------------------

RSI_OVERBOUGHT = 70.0
RSI_OVERSOLD = 30.0
MACD_BULLISH = 0.0
CCI_OVERBOUGHT = 100.0
CCI_OVERSOLD = -100.0
WILLIAMS_OVERBOUGHT = -20.0
WILLIAMS_OVERSOLD = -80.0
ADX_TRENDING = 25.0
STOCH_OVERBOUGHT = 80.0
STOCH_OVERSOLD = 20.0

# ---------------------------------------------------------------------------
# In-memory last-known bias cache (D-11 / D-12)
# ---------------------------------------------------------------------------

_LAST_BIAS_CACHE: dict[str, str] = {}

# ---------------------------------------------------------------------------
# Vote helpers
# ---------------------------------------------------------------------------


def _bullish() -> tuple[str, str]:
    return "bullish", "bullish"


def _bearish() -> tuple[str, str]:
    return "bearish", "bearish"


def _neutral(reason: str = "") -> tuple[str, str]:
    return "neutral", reason or "neutral"


def _compare(value: float | None, threshold: float, above_bullish: bool = True) -> tuple[str, str]:
    """Compare a value to a threshold and return a vote + reason.

    NULL values always cast neutral. For boolean-style thresholds (above or
    below a level), returns bullish/bearish accordingly.
    """
    if value is None:
        return _neutral()
    if above_bullish:
        if value > threshold:
            return _bullish()
        return _bearish()
    # below is bullish (e.g. RSI oversold)
    if value < threshold:
        return _bullish()
    return _bearish()


def _vote_momentum(row: IndicatorRow) -> list[tuple[str, str]]:
    """Cast momentum-indicator votes."""
    votes: list[tuple[str, str]] = []

    # RSI: oversold (<30) bullish, overbought (>70) bearish
    if row.rsi is None:
        votes.append(_neutral())
    elif row.rsi < RSI_OVERSOLD:
        votes.append(("bullish", f"RSI oversold ({row.rsi})"))
    elif row.rsi > RSI_OVERBOUGHT:
        votes.append(("bearish", f"RSI overbought ({row.rsi})"))
    else:
        votes.append(_neutral("RSI neutral"))

    # MACD line
    if row.macd is None:
        votes.append(_neutral())
    elif row.macd > MACD_BULLISH:
        votes.append(("bullish", f"MACD bullish ({row.macd})"))
    else:
        votes.append(("bearish", f"MACD bearish ({row.macd})"))

    # MACD signal
    if row.macd_signal is None:
        votes.append(_neutral())
    elif row.macd_signal > MACD_BULLISH:
        votes.append(("bullish", f"MACD signal bullish ({row.macd_signal})"))
    else:
        votes.append(("bearish", f"MACD signal bearish ({row.macd_signal})"))

    # MACD histogram
    if row.macd_hist is None:
        votes.append(_neutral())
    elif row.macd_hist > MACD_BULLISH:
        votes.append(("bullish", f"MACD histogram bullish ({row.macd_hist})"))
    else:
        votes.append(("bearish", f"MACD histogram bearish ({row.macd_hist})"))

    # ROC
    if row.roc is None:
        votes.append(_neutral())
    elif row.roc > 0:
        votes.append(("bullish", f"ROC positive ({row.roc})"))
    else:
        votes.append(("bearish", f"ROC negative ({row.roc})"))

    # CCI
    if row.cci is None:
        votes.append(_neutral())
    elif row.cci < CCI_OVERSOLD:
        votes.append(("bullish", f"CCI oversold ({row.cci})"))
    elif row.cci > CCI_OVERBOUGHT:
        votes.append(("bearish", f"CCI overbought ({row.cci})"))
    else:
        votes.append(_neutral("CCI neutral"))

    # Williams %R
    if row.williams_r is None:
        votes.append(_neutral())
    elif row.williams_r < WILLIAMS_OVERSOLD:
        votes.append(("bullish", f"Williams %R oversold ({row.williams_r})"))
    elif row.williams_r > WILLIAMS_OVERBOUGHT:
        votes.append(("bearish", f"Williams %R overbought ({row.williams_r})"))
    else:
        votes.append(_neutral("Williams %R neutral"))

    return votes


def _vote_trend(row: IndicatorRow, close: float) -> list[tuple[str, str]]:
    """Cast trend / moving-average votes."""
    votes: list[tuple[str, str]] = []

    # SMA 20
    if row.sma_20 is None:
        votes.append(_neutral())
    elif close > row.sma_20:
        votes.append(("bullish", f"price above SMA20 ({row.sma_20})"))
    else:
        votes.append(("bearish", f"price below SMA20 ({row.sma_20})"))

    # EMA 20
    if row.ema_20 is None:
        votes.append(_neutral())
    elif close > row.ema_20:
        votes.append(("bullish", f"price above EMA20 ({row.ema_20})"))
    else:
        votes.append(("bearish", f"price below EMA20 ({row.ema_20})"))

    # ADX: >25 trending with price relative to SMA20 -> bullish/bearish, else neutral
    if row.adx is None:
        votes.append(_neutral())
    elif row.adx > ADX_TRENDING:
        if row.sma_20 is not None:
            if close > row.sma_20:
                votes.append(("bullish", f"ADX trending bullish ({row.adx} with price > SMA20)"))
            else:
                votes.append(("bearish", f"ADX trending bearish ({row.adx} with price <= SMA20)"))
        else:
            votes.append(_neutral(f"ADX trending but SMA20 missing ({row.adx})"))
    else:
        votes.append(_neutral(f"ADX weak ({row.adx})"))

    return votes


def _vote_bollinger(row: IndicatorRow, close: float) -> list[tuple[str, str]]:
    """Cast Bollinger Band votes."""
    votes: list[tuple[str, str]] = []

    # Upper band: close above upper → bearish (overbought)
    if row.bb_upper is None:
        votes.append(_neutral())
    elif close > row.bb_upper:
        votes.append(("bearish", f"price above BB upper ({row.bb_upper})"))
    else:
        votes.append(_neutral(f"price below BB upper ({row.bb_upper})"))

    # Middle band: close above middle → bullish
    if row.bb_middle is None:
        votes.append(_neutral())
    elif close > row.bb_middle:
        votes.append(("bullish", f"price above BB middle ({row.bb_middle})"))
    else:
        votes.append(("bearish", f"price below BB middle ({row.bb_middle})"))

    # Lower band: close below lower → bullish (oversold)
    if row.bb_lower is None:
        votes.append(_neutral())
    elif close < row.bb_lower:
        votes.append(("bullish", f"price below BB lower ({row.bb_lower})"))
    else:
        votes.append(_neutral(f"price above BB lower ({row.bb_lower})"))

    return votes


def _vote_volatility(row: IndicatorRow, close: float) -> list[tuple[str, str]]:
    """Cast volatility-indicator votes."""
    votes: list[tuple[str, str]] = []

    # ATR: no directional signal
    votes.append(_neutral(f"ATR ({row.atr})" if row.atr is not None else "ATR missing"))

    # Keltner upper: close above upper → bearish
    if row.keltner_upper is None:
        votes.append(_neutral())
    elif close > row.keltner_upper:
        votes.append(("bearish", f"price above Keltner upper ({row.keltner_upper})"))
    else:
        votes.append(_neutral(f"price below Keltner upper ({row.keltner_upper})"))

    # Keltner lower: close below lower → bullish
    if row.keltner_lower is None:
        votes.append(_neutral())
    elif close < row.keltner_lower:
        votes.append(("bullish", f"price below Keltner lower ({row.keltner_lower})"))
    else:
        votes.append(_neutral(f"price above Keltner lower ({row.keltner_lower})"))

    return votes


def _vote_volume(row: IndicatorRow, close: float, obv_sma_20: float | None = None) -> list[tuple[str, str]]:
    """Cast volume-indicator votes."""
    votes: list[tuple[str, str]] = []

    # OBV: compare current OBV to its 20-day SMA (Phase 4.1)
    if row.obv is None:
        votes.append(_neutral("OBV missing"))
    elif obv_sma_20 is not None:
        if row.obv > obv_sma_20:
            votes.append(("bullish", f"OBV above 20-day SMA ({row.obv:.0f} > {obv_sma_20:.0f})"))
        else:
            votes.append(("bearish", f"OBV below 20-day SMA ({row.obv:.0f} <= {obv_sma_20:.0f})"))
    else:
        votes.append(_neutral(f"OBV neutral ({row.obv:.0f}, SMA missing)"))

    # VWAP
    if row.vwap is None:
        votes.append(_neutral())
    elif close > row.vwap:
        votes.append(("bullish", f"price above VWAP ({row.vwap})"))
    else:
        votes.append(("bearish", f"price below VWAP ({row.vwap})"))

    return votes


def _vote_stochastic(row: IndicatorRow) -> list[tuple[str, str]]:
    """Cast stochastic oscillator votes."""
    votes: list[tuple[str, str]] = []

    for name, value in (("%K", row.stoch_k), ("%D", row.stoch_d)):
        if value is None:
            votes.append(_neutral())
        elif value < STOCH_OVERSOLD:
            votes.append(("bullish", f"Stochastic {name} oversold ({value})"))
        elif value > STOCH_OVERBOUGHT:
            votes.append(("bearish", f"Stochastic {name} overbought ({value})"))
        else:
            votes.append(_neutral(f"Stochastic {name} neutral ({value})"))

    return votes


def _vote_ichimoku(row: IndicatorRow, close: float) -> list[tuple[str, str]]:
    """Cast Ichimoku Cloud votes."""
    votes: list[tuple[str, str]] = []

    # Tenkan vs Kijun
    if row.ichimoku_tenkan is None or row.ichimoku_kijun is None:
        votes.append(_neutral())
    elif row.ichimoku_tenkan > row.ichimoku_kijun:
        votes.append(("bullish", f"Tenkan above Kijun ({row.ichimoku_tenkan} > {row.ichimoku_kijun})"))
    else:
        votes.append(("bearish", f"Tenkan below Kijun ({row.ichimoku_tenkan} < {row.ichimoku_kijun})"))

    # Kijun baseline: price above Kijun -> bullish, below -> bearish (Phase 4.1)
    if row.ichimoku_kijun is None:
        votes.append(_neutral())
    elif close > row.ichimoku_kijun:
        votes.append(("bullish", f"price above Ichimoku Kijun ({row.ichimoku_kijun})"))
    else:
        votes.append(("bearish", f"price below Ichimoku Kijun ({row.ichimoku_kijun})"))

    # Senkou Span A
    if row.ichimoku_senkou_a is None:
        votes.append(_neutral())
    elif close > row.ichimoku_senkou_a:
        votes.append(("bullish", f"price above Senkou A ({row.ichimoku_senkou_a})"))
    else:
        votes.append(("bearish", f"price below Senkou A ({row.ichimoku_senkou_a})"))

    # Senkou Span B
    if row.ichimoku_senkou_b is None:
        votes.append(_neutral())
    elif close > row.ichimoku_senkou_b:
        votes.append(("bullish", f"price above Senkou B ({row.ichimoku_senkou_b})"))
    else:
        votes.append(("bearish", f"price below Senkou B ({row.ichimoku_senkou_b})"))

    # Chikou span: no standalone directional vote
    votes.append(_neutral(f"Chikou ({row.ichimoku_chikou})"))

    return votes


# ---------------------------------------------------------------------------
# Evaluation and reasoning
# ---------------------------------------------------------------------------


def _evaluate(row: IndicatorRow, close: float, ticker: str, obv_sma_20: float | None = None) -> tuple[str | None, float, str]:
    """Apply threshold rules to all 25 IndicatorRow columns and return signal.

    Args:
        row: Latest IndicatorRow for the ticker.
        close: Latest closing price for the ticker.
        ticker: Ticker symbol (for reasoning text).
        obv_sma_20: Optional 20-day SMA of OBV to check OBV trend.

    Returns:
        Tuple of (direction, confidence, reasoning). ``direction`` is ``None``
        when votes are tied so the caller can resolve via last-known bias.
    """
    votes: list[tuple[str, str]] = []
    votes.extend(_vote_momentum(row))
    votes.extend(_vote_trend(row, close))
    votes.extend(_vote_bollinger(row, close))
    votes.extend(_vote_volatility(row, close))
    votes.extend(_vote_volume(row, close, obv_sma_20))
    votes.extend(_vote_stochastic(row))
    votes.extend(_vote_ichimoku(row, close))

    # Sanity check: exactly 25 votes
    if len(votes) != 25:
        logger.warning(
            "technical_analyst_vote_count_mismatch",
            ticker=ticker,
            vote_count=len(votes),
        )

    directions = [v[0] for v in votes]
    reasons = [v[1] for v in votes]
    counts = Counter(directions)
    total = len(directions)

    bullish_count = counts.get("bullish", 0)
    bearish_count = counts.get("bearish", 0)
    neutral_count = counts.get("neutral", 0)

    # Strict plurality: winner must exceed BOTH other categories
    max_count = max(bullish_count, bearish_count, neutral_count)
    direction: str | None
    if bullish_count > bearish_count and bullish_count > neutral_count:
        direction = "bullish"
    elif bearish_count > bullish_count and bearish_count > neutral_count:
        direction = "bearish"
    elif neutral_count > bullish_count and neutral_count > bearish_count:
        # True neutral plurality
        direction = "neutral"
    else:
        # Tie — let caller resolve via last-known bias.  Confidence is the
        # share of the strongest camp, so a resolved signal still carries
        # meaningful strength instead of collapsing to zero.
        direction = None
    confidence = max_count / total if total else 0.0

    bullish_reasons = [r for d, r in zip(directions, reasons) if d == "bullish"]
    bearish_reasons = [r for d, r in zip(directions, reasons) if d == "bearish"]

    reasoning = _build_reasoning(
        ticker=ticker,
        counts=counts,
        bullish_reasons=bullish_reasons,
        bearish_reasons=bearish_reasons,
        total=total,
    )

    return direction, confidence, reasoning


def _build_reasoning(
    ticker: str,
    counts: Counter,
    bullish_reasons: list[str],
    bearish_reasons: list[str],
    total: int,
) -> str:
    """Build a concise reasoning string from vote counts and key signals."""
    bullish_count = counts.get("bullish", 0)
    bearish_count = counts.get("bearish", 0)
    neutral_count = counts.get("neutral", 0)

    winning_share = max(bullish_count, bearish_count, neutral_count) / total if total else 0.0
    if winning_share >= 0.8:
        band = "high confidence"
    elif winning_share >= 0.6:
        band = "medium confidence"
    elif winning_share > 0.5:
        band = "low confidence"
    else:
        band = "neutral"

    notes: list[str] = []
    notes.extend(bullish_reasons[:5])
    notes.extend(bearish_reasons[:5])
    notes_text = "; ".join(notes) if notes else "no strong signals"

    reasoning = (
        f"Technical analysis for {ticker}: {bullish_count} bullish, {bearish_count} bearish, "
        f"{neutral_count} neutral votes out of {total} indicators ({band}). "
        f"Key signals: {notes_text}."
    )
    return reasoning[:10000]


# ---------------------------------------------------------------------------
# Last-known bias helpers
# ---------------------------------------------------------------------------


def _last_known_bias(ticker: str) -> str | None:
    """Return the cached last-known technical analyst direction for a ticker.

    This synchronous helper is used by callers that do not have an active
    database session. For tie resolution inside the async analysis core, use
    ``_fetch_last_known_bias`` directly.
    """
    return _LAST_BIAS_CACHE.get(ticker)


async def _fetch_last_known_bias(session: AsyncSession, ticker: str) -> str | None:
    """Query prediction_cycles for the most recent technical analyst direction.

    Returns the cached value if present to avoid redundant DB queries.
    Any failure returns ``None`` so the caller can fall back to neutral.
    """
    if ticker in _LAST_BIAS_CACHE:
        return _LAST_BIAS_CACHE[ticker]

    from fin_prediction.orchestration.persistence import PredictionCycleRow

    try:
        query = (
            select(PredictionCycleRow)
            .where(PredictionCycleRow.ticker == ticker)
            .order_by(PredictionCycleRow.created_at.desc())
            .limit(1)
        )
        result = await session.execute(query)
        row = result.scalar_one_or_none()
        if row is None or not row.blackboard_snapshot:
            return None

        agent_reports = row.blackboard_snapshot.get("agent_reports", [])
        for report in agent_reports:
            if report.get("agent_id") == "technical_analyst":
                direction = report.get("direction")
                if direction in {"bullish", "bearish", "neutral"}:
                    _LAST_BIAS_CACHE[ticker] = direction
                    return direction
    except Exception:
        logger.warning("last_known_bias_fetch_failed", ticker=ticker)
    return None


# ---------------------------------------------------------------------------
# Core analysis
# ---------------------------------------------------------------------------


def _safe_report(ticker: str, reason: str) -> AgentReport:
    """Return a safe neutral report with the given reasoning text."""
    return AgentReport(
        agent_id="technical_analyst",
        direction="neutral",
        confidence=0.0,
        reasoning=reason,
    )


async def _analyze(ticker: str, as_of_date: date | None = None) -> AgentReport:
    """Async core: fetch latest indicators + price, evaluate, return report."""
    log = logger.bind(agent_id="technical_analyst", ticker=ticker)
    log.info("technical_analysis_start")

    try:
        async with get_session() as session:
            row = await get_latest_indicators(session, ticker, as_of_date=as_of_date)
            close = await _get_latest_close(session, ticker, as_of_date=as_of_date)

            obv_sma_20 = await _get_obv_sma_20(session, ticker, as_of_date=as_of_date)
            direction, confidence, reasoning = _evaluate(row, close, ticker, obv_sma_20)
            if direction is None:
                # Tie — resolve via last-known bias from persisted cycles.
                # Preserve the plurality-share confidence computed above so the
                # resolved signal is not reported as zero-confidence.
                direction = await _fetch_last_known_bias(session, ticker)
                if direction is None:
                    direction = "neutral"

            # Cache the final direction for future tie resolution
            _LAST_BIAS_CACHE[ticker] = direction

            report = AgentReport(
                agent_id="technical_analyst",
                direction=direction,  # type: ignore[arg-type]
                confidence=confidence,
                reasoning=reasoning,
            )
            log.info("technical_analysis_complete", direction=direction, confidence=confidence)
            return report

    except Exception:
        log.exception("technical_analysis_failed", ticker=ticker)
        return _safe_report(ticker, f"Technical analysis failed for {ticker}; returning neutral.")


async def _get_obv_sma_20(session: AsyncSession, ticker: str, as_of_date: date | None = None) -> float | None:
    """Calculate the 20-day simple moving average of OBV."""
    query = (
        select(IndicatorRow.obv)
        .where(IndicatorRow.ticker == ticker)
    )
    if as_of_date is not None:
        query = query.where(IndicatorRow.date <= as_of_date)
    query = query.order_by(IndicatorRow.date.desc()).limit(20)
    result = await session.execute(query)
    obvs = result.scalars().all()
    valid_obvs = [o for o in obvs if o is not None]
    if len(valid_obvs) < 10:
        return None
    return float(sum(valid_obvs) / len(valid_obvs))


async def _get_latest_close(session: AsyncSession, ticker: str, as_of_date: date | None = None) -> float | None:
    """Fetch the latest present closing price for a ticker."""
    query = (
        select(OhlcvRow.close)
        .where(
            OhlcvRow.ticker == ticker,
            OhlcvRow.status == GapStatus.PRESENT,
        )
    )
    if as_of_date is not None:
        query = query.where(OhlcvRow.date <= as_of_date)
    query = query.order_by(OhlcvRow.date.desc()).limit(1)
    result = await session.execute(query)
    return result.scalar_one_or_none()


def technical_analyst(ticker: str, as_of_date: date | None = None) -> AgentReport:
    """Synchronous entry point used by the orchestration graph.

    Bridges the sync LangGraph node execution to the async analysis core.
    A dedicated thread is used when a loop is already running so we never
    schedule a coroutine on the same loop we are blocking (which would
    deadlock and emit "never awaited" RuntimeWarnings).
    """
    coro = _analyze(ticker, as_of_date=as_of_date)
    try:
        return asyncio.run(coro)
    except RuntimeError:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()


# ---------------------------------------------------------------------------
# Auto-register at import time
# ---------------------------------------------------------------------------

register_agent("technical_analyst", technical_analyst)
