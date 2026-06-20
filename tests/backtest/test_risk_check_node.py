from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fin_prediction.orchestration.blackboard import PredictionBlackboard, RiskAssessment


class TestRiskCheckNode:
    @patch("fin_prediction.orchestration.nodes.risk_check.asyncio.run")
    def test_returns_risk_assessment(self, mock_asyncio_run):
        mock_asyncio_run.return_value = RiskAssessment(
            volatility=0.25,
            value_at_risk=0.035,
            position_size="Volatility-based: 100.0% of portfolio",
        )
        from fin_prediction.orchestration.nodes.risk_check import risk_check_node

        state = PredictionBlackboard(ticker="AAPL", as_of_date=date(2021, 6, 1))
        result = risk_check_node(state)
        assert "risk_assessment" in result
        ra = result["risk_assessment"]
        assert ra.volatility > 0
        assert ra.value_at_risk > 0
        assert "Volatility-based" in ra.position_size

    @patch("fin_prediction.orchestration.nodes.risk_check.asyncio.run")
    def test_handles_missing_price_data(self, mock_asyncio_run):
        mock_asyncio_run.return_value = RiskAssessment(
            volatility=0.0,
            value_at_risk=0.0,
            position_size="Insufficient data for risk computation",
        )
        from fin_prediction.orchestration.nodes.risk_check import risk_check_node

        state = PredictionBlackboard(ticker="AAPL")
        result = risk_check_node(state)
        ra = result["risk_assessment"]
        assert ra.volatility == 0.0
        assert ra.value_at_risk == 0.0


class TestBlackboardAsOfDate:
    def test_defaults_to_none(self):
        bb = PredictionBlackboard(ticker="AAPL", cycle_id="test")
        assert bb.as_of_date is None

    def test_can_set_as_of_date(self):
        bb = PredictionBlackboard(ticker="AAPL", as_of_date=date(2021, 6, 1))
        assert bb.as_of_date == date(2021, 6, 1)

    def test_backward_compatible(self):
        bb = PredictionBlackboard(ticker="AAPL", cycle_id="test")
        assert bb.ticker == "AAPL"
        assert bb.cycle_id == "test"
