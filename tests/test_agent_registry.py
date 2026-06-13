"""Tests for agent registry and parallel fan-out (ORCH-02, ORCH-03, ORCH-06).

Covers:
- Agent registration, discovery, clearing (Task 1)
- Send API fan-out routing (Task 2)
- End-to-end prediction cycle with real fan-out (Task 3)
"""

import pytest

from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import (
    _AGENT_REGISTRY,
    clear_agents,
    get_registered_agents,
    register_agent,
)


class TestAgentRegistry:
    """ORCH-03: Agent registration and discovery."""

    def setup_method(self):
        """Reset registry before each test."""
        clear_agents()

    def test_register_agent(self):
        """Registering an agent should add it to the registry."""

        def mock_agent(ticker: str) -> AgentReport:
            return AgentReport(
                agent_id="test_agent",
                direction="bullish",
                confidence=0.7,
                reasoning=f"Test analysis for {ticker}",
            )

        register_agent("test_agent", mock_agent)
        agents = get_registered_agents()
        assert "test_agent" in agents
        assert agents["test_agent"] is mock_agent

    def test_discover_agents(self):
        """Multiple registered agents should all be discoverable."""

        def agent_a(ticker):
            return AgentReport(agent_id="a", direction="bullish", confidence=0.6, reasoning="A")

        def agent_b(ticker):
            return AgentReport(agent_id="b", direction="bearish", confidence=0.5, reasoning="B")

        register_agent("agent_a", agent_a)
        register_agent("agent_b", agent_b)

        agents = get_registered_agents()
        assert len(agents) == 2
        assert "agent_a" in agents
        assert "agent_b" in agents

    def test_clear_agents(self):
        """Clearing the registry should remove all agents."""
        register_agent("tmp", lambda t: AgentReport(agent_id="tmp", direction="neutral", confidence=0.5, reasoning=""))
        assert len(get_registered_agents()) == 1

        clear_agents()
        assert len(get_registered_agents()) == 0

    def test_overwrite_registration(self):
        """Re-registering the same agent_id should overwrite (last wins)."""

        def first_fn(ticker):
            return AgentReport(agent_id="dup", direction="bullish", confidence=0.7, reasoning="First")

        def second_fn(ticker):
            return AgentReport(agent_id="dup", direction="bearish", confidence=0.6, reasoning="Second")

        register_agent("dup", first_fn)
        register_agent("dup", second_fn)

        agents = get_registered_agents()
        assert len(agents) == 1
        assert agents["dup"] is second_fn


class TestFanOutRouting:
    """ORCH-02/ORCH-06: Send API fan-out routing from registered agents."""

    def setup_method(self):
        """Reset registry before each test."""
        clear_agents()

    def test_fanout_empty_registry(self):
        """With no registered agents, route_to_agents sends to aggregate with empty reports."""
        from fin_prediction.orchestration.nodes.analysis import route_to_agents
        from fin_prediction.orchestration.blackboard import PredictionBlackboard

        state = PredictionBlackboard(ticker="AAPL")
        result = route_to_agents(state)

        assert len(result) == 1
        send = result[0]
        assert send.node == "aggregate"
        # Should carry full state with empty agent_reports
        assert send.arg["ticker"] == "AAPL"
        assert send.arg["agent_reports"] == []
        assert "market_data_loaded" in send.arg

    def test_fanout_creates_sends(self):
        """With 2 registered agents, route_to_agents returns 2 Sends with correct agent_ids."""
        from fin_prediction.orchestration.nodes.analysis import route_to_agents
        from fin_prediction.orchestration.blackboard import PredictionBlackboard

        register_agent("agent_a", lambda t: AgentReport(agent_id="a", direction="bullish", confidence=0.6, reasoning="A"))
        register_agent("agent_b", lambda t: AgentReport(agent_id="b", direction="bearish", confidence=0.7, reasoning="B"))

        state = PredictionBlackboard(ticker="MSFT")
        result = route_to_agents(state)

        assert len(result) == 2
        agent_ids = {s.arg["agent_id"] for s in result}
        assert agent_ids == {"agent_a", "agent_b"}
        # All Sends should target "run_agent"
        assert all(s.node == "run_agent" for s in result)
        # All Sends should carry the ticker
        assert all(s.arg["ticker"] == "MSFT" for s in result)

    def test_run_agent_executes(self):
        """run_agent should execute the registered function and return AgentReport."""
        from fin_prediction.orchestration.nodes.analysis import run_agent

        def mock_fn(ticker):
            return AgentReport(agent_id="mock", direction="bullish", confidence=0.8, reasoning=f"Analysis of {ticker}")

        register_agent("mock", mock_fn)
        result = run_agent({"ticker": "AAPL", "agent_id": "mock"})

        assert "agent_reports" in result
        assert len(result["agent_reports"]) == 1
        report = result["agent_reports"][0]
        assert report.agent_id == "mock"
        assert report.direction == "bullish"
        assert report.confidence == 0.8
        assert report.reasoning == "Analysis of AAPL"

    def test_run_agent_error_propagation(self):
        """If the agent function raises, run_agent should propagate the exception (D-06)."""
        from fin_prediction.orchestration.nodes.analysis import run_agent

        def failing_fn(ticker):
            raise ValueError("Agent failure")

        register_agent("failing", failing_fn)

        with pytest.raises(ValueError, match="Agent failure"):
            run_agent({"ticker": "AAPL", "agent_id": "failing"})


class TestEndToEndCycle:
    """ORCH-02/ORCH-06: End-to-end prediction cycle with parallel fan-out."""

    def setup_method(self):
        """Reset registry before each test."""
        clear_agents()

    def test_full_cycle_with_agents(self):
        """With 2 registered agents, prediction cycle collects both reports."""
        from fin_prediction.orchestration.graph import run_prediction_cycle

        def analyst_a(ticker):
            return AgentReport(
                agent_id="analyst_a",
                direction="bullish",
                confidence=0.8,
                reasoning=f"{ticker} shows strong momentum",
            )

        def analyst_b(ticker):
            return AgentReport(
                agent_id="analyst_b",
                direction="bearish",
                confidence=0.6,
                reasoning=f"{ticker} has elevated volatility",
            )

        register_agent("analyst_a", analyst_a)
        register_agent("analyst_b", analyst_b)

        blackboard = run_prediction_cycle("AAPL", db_path=":memory:")

        assert len(blackboard.agent_reports) == 2
        report_ids = {r.agent_id for r in blackboard.agent_reports}
        assert report_ids == {"analyst_a", "analyst_b"}
        assert blackboard.ticker == "AAPL"
        # Verify reports have correct direction
        for report in blackboard.agent_reports:
            if report.agent_id == "analyst_a":
                assert report.direction == "bullish"
                assert report.confidence == 0.8
            elif report.agent_id == "analyst_b":
                assert report.direction == "bearish"
                assert report.confidence == 0.6

    def test_full_cycle_no_agents(self):
        """With no registered agents, cycle completes with empty reports."""
        from fin_prediction.orchestration.graph import run_prediction_cycle

        blackboard = run_prediction_cycle("MSFT", db_path=":memory:")

        assert blackboard.ticker == "MSFT"
        assert isinstance(blackboard.agent_reports, list)
        assert len(blackboard.agent_reports) == 0
        # Downstream nodes still execute
        assert blackboard.ensemble_result.recommendation == "neutral"
        assert blackboard.error is None

    def test_agent_reports_appended(self):
        """All 3 agent reports appear in output (Pitfall 2: reducer appends, not overwrites)."""
        from fin_prediction.orchestration.graph import run_prediction_cycle

        def make_agent(aid: str):
            return lambda t: AgentReport(agent_id=aid, direction="neutral", confidence=0.5, reasoning=f"{aid} report")

        register_agent("agent_1", make_agent("agent_1"))
        register_agent("agent_2", make_agent("agent_2"))
        register_agent("agent_3", make_agent("agent_3"))

        blackboard = run_prediction_cycle("GOOGL", db_path=":memory:")

        assert len(blackboard.agent_reports) == 3
        assert blackboard.agent_reports[0].agent_id == "agent_1"
        assert blackboard.agent_reports[1].agent_id == "agent_2"
        assert blackboard.agent_reports[2].agent_id == "agent_3"
