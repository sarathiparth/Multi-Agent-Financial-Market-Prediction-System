"""Store completed prediction cycle state to TimescaleDB for audit (ORCH-07).

The output node calls store_prediction_cycle() after a successful
cycle to capture the final blackboard snapshot for queryable audit
trails. This supplements LangGraph's SqliteSaver checkpointing.
"""
from datetime import datetime, timezone

import structlog
from sqlalchemy import Column, DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from fin_prediction.data.models.base import Base

logger = structlog.get_logger("fin_prediction")


class PredictionCycleRow(Base):
    """Audit trail row for completed prediction cycles (ORCH-07).

    Stores the complete blackboard snapshot as JSONB, enabling
    queryable audit trails and reproducibility for Phase 6 backtesting.
    """
    __tablename__ = "prediction_cycles"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    ticker: str = Column(String(10), nullable=False)
    cycle_id: str = Column(String(64), nullable=False, unique=True)
    blackboard_snapshot: dict = Column(JSONB, nullable=False)
    created_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


async def store_prediction_cycle(
    session: AsyncSession,
    ticker: str,
    cycle_id: str,
    blackboard_snapshot: dict,
) -> int:
    """Store a completed prediction cycle to the audit table.

    Uses INSERT ... ON CONFLICT DO NOTHING for idempotent inserts.
    If the same cycle_id already exists, silently skips (idempotent).

    Args:
        session: Active async database session.
        ticker: Ticker symbol for the prediction.
        cycle_id: Unique cycle identifier.
        blackboard_snapshot: Complete blackboard state as dict (from model_dump()).

    Returns:
        Number of rows inserted (0 if skipped due to conflict).
    """
    stmt = pg_insert(PredictionCycleRow).values(
        ticker=ticker,
        cycle_id=cycle_id,
        blackboard_snapshot=blackboard_snapshot,
    ).on_conflict_do_nothing(
        index_elements=["cycle_id"],
    )

    await session.execute(stmt)
    await session.commit()

    logger.info("prediction_cycle_stored", ticker=ticker, cycle_id=cycle_id)
    return 1
