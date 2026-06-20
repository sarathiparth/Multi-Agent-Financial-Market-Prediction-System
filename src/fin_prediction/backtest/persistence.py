import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from fin_prediction.backtest.db_models import (
    BacktestCalibrationRow,
    BacktestCycleResultRow,
    BacktestResultRow,
    BacktestRunRow,
)
from fin_prediction.backtest.models import BacktestResult, FoldResult

logger = structlog.get_logger("fin_prediction")


async def store_backtest_result(
    session: AsyncSession,
    result: BacktestResult,
    mode: str,
    n_groups: int | None = None,
    n_test_groups: int | None = None,
    purge: int = 20,
    embargo: int = 20,
) -> int:
    run_row = BacktestRunRow(
        ticker=result.ticker,
        start_date=result.start_date,
        end_date=result.end_date,
        config_json=result.config,
        mode=mode,
        n_groups=n_groups,
        n_test_groups=n_test_groups,
        purge=purge,
        embargo=embargo,
    )
    session.add(run_row)
    await session.flush()
    run_id = run_row.id
    logger.info("backtest_run_stored", run_id=run_id, ticker=result.ticker)
    return run_id


async def store_fold_metrics_batch(
    session: AsyncSession,
    run_id: int,
    fold_results: list[FoldResult],
) -> None:
    rows = []
    for fold in fold_results:
        rows.append(
            BacktestResultRow(
                run_id=run_id,
                fold_index=fold.fold_index,
                sharpe_ratio=fold.metrics.get("sharpe_ratio"),
                max_drawdown=fold.metrics.get("max_drawdown"),
                calmar_ratio=fold.metrics.get("calmar_ratio"),
                win_rate=fold.metrics.get("win_rate"),
                profit_factor=fold.metrics.get("profit_factor"),
                total_cycles=len(fold.cycle_results),
            )
        )
    session.add_all(rows)
    logger.info("fold_metrics_stored", run_id=run_id, n_folds=len(fold_results))


async def store_cycle_results_batch(
    session: AsyncSession,
    run_id: int,
    fold_results: list[FoldResult],
) -> None:
    rows = []
    for fold in fold_results:
        for cr in fold.cycle_results:
            rows.append(
                BacktestCycleResultRow(
                    run_id=run_id,
                    fold_index=fold.fold_index,
                    cycle_id=cr.cycle_id,
                    test_date=cr.test_date,
                    predicted_direction=cr.predicted_direction,
                    confidence_score=cr.confidence_score,
                    actual_direction=cr.actual_direction,
                    actual_return=cr.actual_return,
                    was_correct=cr.was_correct,
                    volatility=cr.volatility,
                    value_at_risk=cr.value_at_risk,
                    position_size="",
                )
            )
    session.add_all(rows)
    logger.info("cycle_results_stored", run_id=run_id, n_cycles=len(rows))


async def store_calibration_batch(
    session: AsyncSession,
    run_id: int,
    calibration: dict,
) -> None:
    rows = []
    for i, bin_entry in enumerate(calibration.get("per_bin", [])):
        rows.append(
            BacktestCalibrationRow(
                run_id=run_id,
                bin_label=bin_entry["bin"],
                bin_index=i,
                count=bin_entry["count"],
                avg_confidence=bin_entry.get("confidence"),
                accuracy=bin_entry.get("accuracy"),
                calibration_error=bin_entry.get("error"),
            )
        )
    session.add_all(rows)
    logger.info("calibration_stored", run_id=run_id, n_bins=len(rows))


async def persist_backtest_result(
    result: BacktestResult,
    config: BacktestConfig,
) -> int | None:
    """Persist a full BacktestResult to the database in one transaction.

    Used by both the CLI and the sync runner when ``config.save`` is True.
    Returns the generated ``run_id`` or ``None`` if persistence fails.
    """
    from fin_prediction.config.settings import Settings
    from fin_prediction.data.storage.engine import close_engine, get_session, init_engine

    settings = Settings.load()
    await init_engine(settings)
    try:
        async with get_session() as session:
            mode = "quick" if config.quick else "cpcv"
            run_id = await store_backtest_result(
                session,
                result,
                mode=mode,
                n_groups=config.n_groups,
                n_test_groups=config.n_test_groups,
                purge=config.purge,
                embargo=config.embargo,
            )
            await store_fold_metrics_batch(session, run_id, result.fold_results)
            await store_cycle_results_batch(session, run_id, result.fold_results)
            await store_calibration_batch(session, run_id, result.calibration)
            await session.commit()
        logger.info("backtest_persisted", run_id=run_id, ticker=result.ticker)
        return run_id
    finally:
        await close_engine()
