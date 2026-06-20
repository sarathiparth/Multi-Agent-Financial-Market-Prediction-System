"""Sync backtest runner with CPCV walk-forward (D-13).

Uses sync SQLAlchemy sessions for all database queries and
graph.invoke() for prediction cycles (no async overhead). Each
cycle runs inside the calling thread, so graph nodes that call
asyncio.run() can freely create their own event loops.
"""

from datetime import date

import numpy as np
import structlog
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy import select

from fin_prediction.backtest.calibration import compute_calibration_table
from fin_prediction.backtest.config import BacktestConfig
from fin_prediction.backtest.cpcv import generate_folds
from fin_prediction.backtest.models import (
    BacktestResult,
    CycleResult,
    FoldResult,
    compute_metrics,
)
from fin_prediction.backtest.persistence import persist_backtest_result
from fin_prediction.config.settings import Settings
from fin_prediction.data.models.ohlcv import GapStatus, OhlcvRow
from fin_prediction.data.storage.engine import get_sync_session

logger = structlog.get_logger("fin_prediction")


def _ensure_tables(settings: Settings) -> None:
    """Create all DB tables if they don't exist (idempotent)."""
    import asyncio

    # Import all model modules to register them with Base.metadata
    from fin_prediction.backtest import db_models  # noqa: F401
    from fin_prediction.data.models.base import Base
    from fin_prediction.orchestration import persistence  # noqa: F401

    from sqlalchemy.ext.asyncio import create_async_engine

    async def _create():
        engine = create_async_engine(settings.database.url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(_create())


def run_backtest(
    ticker: str,
    start_date: date,
    end_date: date,
    config: BacktestConfig,
) -> BacktestResult:
    """Run a CPCV walk-forward backtest for the given ticker (sync)."""
    import fin_prediction.agents  # noqa: F401 (agent registration side-effect)

    settings = Settings.load()
    _ensure_tables(settings)

    trading_dates = _get_trading_dates(settings, ticker, start_date, end_date)
    if len(trading_dates) < 2:
        raise ValueError(
            f"Not enough trading dates for {ticker} between {start_date} and {end_date}"
        )

    folds = generate_folds(trading_dates, config)
    if not folds:
        raise ValueError("No valid folds generated with current config")

    fold_results = []
    all_cycle_results = []
    all_confidences = []
    all_outcomes = []

    for fold_idx, (train_idx, test_idx) in enumerate(folds):
        fold = _run_fold(settings, ticker, trading_dates, train_idx, test_idx, fold_idx)
        fold_results.append(fold)
        all_cycle_results.extend(fold.cycle_results)

        for cr in fold.cycle_results:
            all_confidences.append(cr.confidence_score)
            all_outcomes.append(1.0 if cr.was_correct else 0.0)

    confidences_arr = np.array(all_confidences)
    outcomes_arr = np.array(all_outcomes, dtype=float)
    calibration = compute_calibration_table(confidences_arr, outcomes_arr)

    summary = compute_metrics(all_cycle_results)

    result = BacktestResult(
        ticker=ticker,
        start_date=start_date,
        end_date=end_date,
        config=config.model_dump(),
        calibration=calibration,
        summary=summary,
        fold_results=fold_results,
        total_cycles=len(all_cycle_results),
    )

    if config.save:
        import asyncio

        asyncio.run(persist_backtest_result(result, config))

    return result


def _get_trading_dates(
    settings: Settings,
    ticker: str,
    start_date: date,
    end_date: date,
) -> list[date]:
    with get_sync_session(settings) as session:
        query = (
            select(OhlcvRow.date)
            .where(
                OhlcvRow.ticker == ticker,
                OhlcvRow.date >= start_date,
                OhlcvRow.date <= end_date,
                OhlcvRow.status.in_([GapStatus.PRESENT]),
            )
            .order_by(OhlcvRow.date)
            .distinct()
        )
        result = session.execute(query)
        return [row[0] for row in result.fetchall()]


def _run_fold(
    settings: Settings,
    ticker: str,
    trading_dates: list[date],
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    fold_index: int,
) -> FoldResult:
    from fin_prediction.orchestration.graph import build_prediction_graph
    from fin_prediction.orchestration.blackboard import PredictionBlackboard

    test_dates = [trading_dates[i] for i in test_idx]
    train_dates = [trading_dates[i] for i in train_idx]

    cycle_results: list[CycleResult] = []
    fold_id = f"fold-{fold_index}"

    checkpointer = MemorySaver()
    builder = build_prediction_graph()
    graph = builder.compile(checkpointer=checkpointer)

    for test_date in test_dates:
        cycle_id = f"{fold_id}-{test_date.isoformat()}"
        try:
            result = graph.invoke(
                PredictionBlackboard(
                    ticker=ticker,
                    cycle_id=cycle_id,
                    as_of_date=test_date,
                ),
                config={"configurable": {"thread_id": cycle_id}},
            )
            blackboard = PredictionBlackboard(**result)

            actual_direction, actual_return = _get_actual_direction(
                settings, ticker, test_date
            )

            ensemble = blackboard.ensemble_result
            predicted_direction = (
                blackboard.predicted_direction
                or ensemble.direction
                or "neutral"
            )
            confidence_score = ensemble.confidence_score

            is_correct = (
                predicted_direction == actual_direction
                if actual_direction != "unknown"
                else False
            )

            risk = blackboard.risk_assessment
            volatility = risk.volatility if risk else 0.0
            var_val = risk.value_at_risk if risk else 0.0
            position_size_pct = risk.position_size_pct if risk else 0.0

            direction_sign = {"bullish": 1.0, "bearish": -1.0, "neutral": 0.0}.get(
                predicted_direction, 0.0
            )
            strategy_return = direction_sign * position_size_pct * actual_return

            cycle_results.append(CycleResult(
                test_date=test_date,
                predicted_direction=predicted_direction or "neutral",
                confidence_score=confidence_score or 0.0,
                actual_direction=actual_direction or "unknown",
                was_correct=is_correct,
                volatility=volatility,
                value_at_risk=var_val,
                actual_return=actual_return,
                position_size_pct=position_size_pct,
                strategy_return=strategy_return,
                fold_index=fold_index,
                cycle_id=cycle_id,
            ))
        except Exception as exc:
            logger.warning(
                "fold_cycle_failed",
                fold_index=fold_index,
                test_date=str(test_date),
                error=str(exc),
            )
            continue

    metrics = compute_metrics(cycle_results)
    return FoldResult(
        fold_index=fold_index,
        metrics=metrics,
        cycle_results=cycle_results,
        train_start=train_dates[0] if train_dates else None,
        train_end=train_dates[-1] if train_dates else None,
        test_start=test_dates[0] if test_dates else None,
        test_end=test_dates[-1] if test_dates else None,
    )


def _get_actual_direction(
    settings: Settings,
    ticker: str,
    as_of_date: date | None = None,
    lookahead: int = 1,
) -> tuple[str, float]:
    """Return the actual market direction and return for a ticker as of a date.

    Args:
        settings: Application settings (for sync DB access).
        ticker: Ticker symbol.
        as_of_date: Reference date.  If None, uses the latest present date in
            the database for backward-compatible "live" lookups.
        lookahead: Number of trading days ahead to compare (default 1).

    Returns:
        Tuple of (direction, return).  Direction is "bullish", "bearish",
        "neutral", or "unknown" when insufficient data exists.
    """
    with get_sync_session(settings) as session:
        if as_of_date is None:
            latest_result = session.execute(
                select(OhlcvRow.date)
                .where(
                    OhlcvRow.ticker == ticker,
                    OhlcvRow.status == GapStatus.PRESENT,
                )
                .order_by(OhlcvRow.date.desc())
                .limit(1)
            )
            latest_row = latest_result.scalar_one_or_none()
            if latest_row is None:
                return "unknown", 0.0
            as_of_date = latest_row

        query = (
            select(OhlcvRow.date, OhlcvRow.close)
            .where(
                OhlcvRow.ticker == ticker,
                OhlcvRow.date >= as_of_date,
                OhlcvRow.status.in_([GapStatus.PRESENT]),
            )
            .order_by(OhlcvRow.date)
            .limit(lookahead + 1)
        )
        result = session.execute(query)
        rows = result.fetchall()

    if len(rows) < 2:
        return "unknown", 0.0

    close_now = float(rows[0][1])
    close_next = float(rows[-1][1])

    if close_now == 0:
        return "unknown", 0.0

    ret = (close_next - close_now) / close_now

    if ret > 0.005:
        direction = "bullish"
    elif ret < -0.005:
        direction = "bearish"
    else:
        direction = "neutral"

    return direction, round(ret, 6)
