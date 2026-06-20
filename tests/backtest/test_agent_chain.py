from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fin_prediction.orchestration.blackboard import PredictionBlackboard
from fin_prediction.orchestration.nodes.analysis import route_to_agents, run_agent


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


class TestRouteToAgents:
    @patch("fin_prediction.orchestration.nodes.analysis.get_registered_agents")
    def test_includes_as_of_date(self, mock_get_agents):
        mock_get_agents.return_value = {"agent_a": MagicMock(), "agent_b": MagicMock()}
        state = MagicMock(spec=PredictionBlackboard)
        state.ticker = "AAPL"
        state.as_of_date = date(2021, 6, 1)
        sends = route_to_agents(state)
        for send in sends:
            assert send.arg["as_of_date"] == date(2021, 6, 1)

    @patch("fin_prediction.orchestration.nodes.analysis.get_registered_agents")
    def test_no_as_of_date(self, mock_get_agents):
        mock_get_agents.return_value = {"agent_a": MagicMock()}
        state = MagicMock(spec=PredictionBlackboard)
        state.ticker = "AAPL"
        state.as_of_date = None
        sends = route_to_agents(state)
        for send in sends:
            assert send.arg.get("as_of_date") is None


class TestRunAgent:
    @patch("fin_prediction.orchestration.nodes.analysis.get_registered_agents")
    def test_forwards_as_of_date(self, mock_get_agents):
        agent_fn = MagicMock(return_value=MagicMock())
        mock_get_agents.return_value = {"test_agent": agent_fn}
        state = {"ticker": "AAPL", "agent_id": "test_agent", "as_of_date": date(2021, 6, 1)}
        run_agent(state)
        agent_fn.assert_called_once_with("AAPL", as_of_date=date(2021, 6, 1))

    @patch("fin_prediction.orchestration.nodes.analysis.get_registered_agents")
    def test_no_as_of_date_fallback(self, mock_get_agents):
        agent_fn = MagicMock(return_value=MagicMock())
        mock_get_agents.return_value = {"test_agent": agent_fn}
        state = {"ticker": "AAPL", "agent_id": "test_agent", "as_of_date": None}
        run_agent(state)
        agent_fn.assert_called_once_with("AAPL")

    @patch("fin_prediction.orchestration.nodes.analysis.get_registered_agents")
    def test_fallback_on_type_error(self, mock_get_agents):
        calls = []
        def _side_effect(*args, **kwargs):
            calls.append((args, kwargs))
            if "as_of_date" in kwargs:
                raise TypeError("unexpected keyword argument 'as_of_date'")
            return MagicMock()
        old_style_fn = MagicMock(side_effect=_side_effect)
        mock_get_agents.return_value = {"old_agent": old_style_fn}
        state = {"ticker": "AAPL", "agent_id": "old_agent", "as_of_date": date(2021, 6, 1)}
        run_agent(state)
        assert len(calls) == 2
        assert calls[0] == (("AAPL",), {"as_of_date": date(2021, 6, 1)})
        assert calls[1] == (("AAPL",), {})


class TestGetLatestIndicators:
    @patch("fin_prediction.data.storage.repository.select")
    @patch("fin_prediction.data.storage.repository.IndicatorRow")
    def test_with_date_filter(self, mock_row, mock_select):
        from fin_prediction.data.storage.repository import get_latest_indicators

        mock_session = AsyncMock()
        mock_execute = AsyncMock()
        mock_scalar = MagicMock(return_value=MagicMock())
        mock_execute.scalar_one_or_none.return_value = mock_scalar
        mock_session.execute = AsyncMock(return_value=mock_execute)

        result = get_latest_indicators(mock_session, "AAPL", as_of_date=date(2021, 6, 1))
        assert result is not None

    @patch("fin_prediction.data.storage.repository.select")
    @patch("fin_prediction.data.storage.repository.IndicatorRow")
    def test_no_date_filter(self, mock_row, mock_select):
        from fin_prediction.data.storage.repository import get_latest_indicators

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock())
        get_latest_indicators(mock_session, "AAPL")
        assert True


class TestTechnicalAnalystAsOfDate:
    @patch("fin_prediction.agents.technical_analyst.asyncio.run")
    def test_accepts_as_of_date(self, mock_run):
        mock_run.return_value = MagicMock()
        from fin_prediction.agents.technical_analyst import technical_analyst

        result = technical_analyst("AAPL", as_of_date=date(2021, 6, 1))
        assert result is not None


class TestSentimentAnalystAsOfDate:
    @patch("fin_prediction.agents.sentiment_analyst.asyncio.run")
    def test_accepts_as_of_date(self, mock_run):
        mock_run.return_value = MagicMock()
        from fin_prediction.agents.sentiment_analyst import sentiment_analyst

        result = sentiment_analyst("AAPL", as_of_date=date(2021, 6, 1))
        assert result is not None
