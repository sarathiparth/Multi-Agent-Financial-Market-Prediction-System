"""Tests for cycle state persistence to TimescaleDB (ORCH-07).

Covers:
- store_prediction_cycle inserts and retrieves correctly
- Idempotent insert: same cycle_id does not duplicate
- Blackboard snapshot preserves nested Pydantic model structure

Requires a running TimescaleDB container. Skipped by default — run with:
    docker compose up -d && pytest tests/test_persistence.py -k "not skipif"
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from fin_prediction.orchestration.blackboard import (
    AgentReport,
    EnsembleResult,
    PredictionBlackboard,
    RiskAssessment,
)
from fin_prediction.orchestration.persistence import (
    PredictionCycleRow,
    store_prediction_cycle,
)


# ---------------------------------------------------------------------------
# Integration tests (require TimescaleDB container)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    True,
    reason="Requires running TimescaleDB container (docker compose up)",
)
@pytest.mark.asyncio
async def test_store_prediction_cycle(db_session):
    """Verify a prediction cycle is stored and retrievable."""
    ticker = "AAPL"
    cycle_id = f"test-{int(datetime.now(timezone.utc).timestamp())}"
    blackboard = PredictionBlackboard(ticker=ticker, cycle_id=cycle_id)
    blackboard.agent_reports.append(
        AgentReport(
            agent_id="test_agent",
            direction="bullish",
            confidence=0.7,
            reasoning="Strong quarterly earnings growth",
        )
    )

    row_count = await store_prediction_cycle(
        db_session,
        ticker=ticker,
        cycle_id=cycle_id,
        blackboard_snapshot=blackboard.model_dump(mode="json"),
    )
    assert row_count == 1

    # Verify the row exists and fields are correct
    result = await db_session.execute(
        select(PredictionCycleRow).where(PredictionCycleRow.cycle_id == cycle_id)
    )
    row = result.scalar_one()
    assert row.ticker == "AAPL"
    assert row.cycle_id == cycle_id
    assert row.blackboard_snapshot is not None
    assert row.created_at is not None


@pytest.mark.skipif(
    True,
    reason="Requires running TimescaleDB container (docker compose up)",
)
@pytest.mark.asyncio
async def test_store_prediction_cycle_idempotent(db_session):
    """Storing the same cycle_id twice should not create duplicate rows."""
    ticker = "MSFT"
    cycle_id = f"dup-test-{int(datetime.now(timezone.utc).timestamp())}"
    snapshot = PredictionBlackboard(ticker=ticker, cycle_id=cycle_id).model_dump(mode="json")

    # First insert
    row_count_1 = await store_prediction_cycle(
        db_session,
        ticker=ticker,
        cycle_id=cycle_id,
        blackboard_snapshot=snapshot,
    )
    assert row_count_1 == 1

    # Second insert with same cycle_id — should be idempotent
    row_count_2 = await store_prediction_cycle(
        db_session,
        ticker=ticker,
        cycle_id=cycle_id,
        blackboard_snapshot=snapshot,
    )
    assert row_count_2 == 1  # Returns 1 but row count stays at 1 due to ON CONFLICT DO NOTHING

    # Verify only one row exists
    result = await db_session.execute(
        select(PredictionCycleRow).where(PredictionCycleRow.cycle_id == cycle_id)
    )
    rows = result.all()
    assert len(rows) == 1


@pytest.mark.skipif(
    True,
    reason="Requires running TimescaleDB container (docker compose up)",
)
@pytest.mark.asyncio
async def test_blackboard_snapshot_content(db_session):
    """Verify blackboard_snapshot preserves nested Pydantic model structure."""
    ticker = "GOOGL"
    cycle_id = f"snap-test-{int(datetime.now(timezone.utc).timestamp())}"
    blackboard = PredictionBlackboard(ticker=ticker, cycle_id=cycle_id)

    # Add agent reports with various signals
    blackboard.agent_reports.append(
        AgentReport(
            agent_id="technical_agent",
            direction="bullish",
            confidence=0.8,
            reasoning="RSI oversold, MACD crossover",
        )
    )
    blackboard.agent_reports.append(
        AgentReport(
            agent_id="sentiment_agent",
            direction="bearish",
            confidence=0.6,
            reasoning="Negative news sentiment",
        )
    )
    blackboard.ensemble_result = EnsembleResult(
        recommendation="buy",
        confidence_score=70.0,
        audit_trail="Weighted average of 2 agents: 0.8 bullish, 0.6 bearish",
    )

    snapshot = blackboard.model_dump(mode="json")
    row_count = await store_prediction_cycle(
        db_session,
        ticker=ticker,
        cycle_id=cycle_id,
        blackboard_snapshot=snapshot,
    )
    assert row_count == 1

    # Retrieve and verify nested structure
    result = await db_session.execute(
        select(PredictionCycleRow).where(PredictionCycleRow.cycle_id == cycle_id)
    )
    row = result.scalar_one()
    stored = row.blackboard_snapshot

    # Verify top-level fields
    assert stored["ticker"] == "GOOGL"
    assert stored["cycle_id"] == cycle_id

    # Verify agent_reports is preserved as a list of dicts
    assert "agent_reports" in stored
    assert len(stored["agent_reports"]) == 2
    assert stored["agent_reports"][0]["agent_id"] == "technical_agent"
    assert stored["agent_reports"][0]["direction"] == "bullish"
    assert stored["agent_reports"][1]["agent_id"] == "sentiment_agent"
    assert stored["agent_reports"][1]["direction"] == "bearish"

    # Verify ensemble_result is preserved
    assert "ensemble_result" in stored
    assert stored["ensemble_result"]["recommendation"] == "buy"
    assert stored["ensemble_result"]["confidence_score"] == 70.0
    assert "audit_trail" in stored["ensemble_result"]

    # Verify risk_assessment default structure
    assert "risk_assessment" in stored
    assert stored["risk_assessment"]["volatility"] == 0.0
