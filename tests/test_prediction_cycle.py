"""Tests for the orchestration layer (ORCH-01 through ORCH-04).

This file covers:
- ORCH-04: PredictionBlackboard schema validation
- ORCH-01: Graph structure and node registration (added in Task 2)
"""

import pytest

from fin_prediction.orchestration.blackboard import (
    AgentReport,
    EnsembleResult,
    PredictionBlackboard,
    RiskAssessment,
)


class TestBlackboardSchema:
    """ORCH-04: PredictionBlackboard schema validation."""

    def test_blackboard_schema_valid_agent_report(self):
        """A valid AgentReport should be constructable without error."""
        report = AgentReport(
            agent_id="test_agent",
            direction="bullish",
            confidence=0.8,
            reasoning="Strong earnings growth",
        )
        assert report.agent_id == "test_agent"
        assert report.direction == "bullish"
        assert report.confidence == 0.8
        assert report.reasoning == "Strong earnings growth"

    def test_blackboard_schema_invalid_confidence(self):
        """Confidence outside [0.0, 1.0] should raise ValueError."""
        with pytest.raises(ValueError):
            AgentReport(
                agent_id="test",
                direction="bullish",
                confidence=1.5,
                reasoning="Too confident",
            )

    def test_blackboard_schema_invalid_direction(self):
        """Invalid direction string should raise ValueError."""
        with pytest.raises(ValueError):
            AgentReport(
                agent_id="test",
                direction="invalid",
                confidence=0.5,
                reasoning="Invalid direction",
            )

    def test_blackboard_full_blackboard(self):
        """Create a PredictionBlackboard with ticker and verify append semantics."""
        blackboard = PredictionBlackboard(ticker="AAPL")

        # Initial state
        assert blackboard.ticker == "AAPL"
        assert blackboard.market_data_loaded is False
        assert blackboard.agent_reports == []
        assert blackboard.debate_history == []

        # Add an agent report
        report = AgentReport(
            agent_id="agent_a",
            direction="bullish",
            confidence=0.8,
            reasoning="Test report",
        )
        blackboard.agent_reports.append(report)
        assert len(blackboard.agent_reports) == 1
        assert blackboard.agent_reports[0].agent_id == "agent_a"

        # Add another — verify append semantics
        report2 = AgentReport(
            agent_id="agent_b",
            direction="bearish",
            confidence=0.6,
            reasoning="Second report",
        )
        blackboard.agent_reports.append(report2)
        assert len(blackboard.agent_reports) == 2

        # Default factories work
        assert isinstance(blackboard.ensemble_result, EnsembleResult)
        assert isinstance(blackboard.risk_assessment, RiskAssessment)

    def test_blackboard_schema_default_factories(self):
        """Default factories for nested models should work."""
        blackboard = PredictionBlackboard(ticker="MSFT")
        assert isinstance(blackboard.ensemble_result, EnsembleResult)
        assert isinstance(blackboard.risk_assessment, RiskAssessment)
        # Default ensemble result
        assert blackboard.ensemble_result.recommendation == "neutral"
        assert blackboard.ensemble_result.confidence_score == 0.0

    def test_blackboard_schema_frozen_report(self):
        """AgentReport should be frozen (immutable)."""
        report = AgentReport(
            agent_id="test",
            direction="bullish",
            confidence=0.5,
            reasoning="Test",
        )
        with pytest.raises(ValueError, match="frozen_instance"):
            report.agent_id = "changed"
