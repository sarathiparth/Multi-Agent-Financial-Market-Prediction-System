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
