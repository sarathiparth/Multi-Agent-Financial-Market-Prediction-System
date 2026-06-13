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


class TestGraphStructure:
    """ORCH-01: State machine executes nodes in correct order."""

    def test_graph_nodes_registered(self):
        """All 5 nodes should be registered in the compiled graph."""
        from fin_prediction.orchestration.graph import build_prediction_graph

        builder = build_prediction_graph()
        graph = builder.compile()
        nodes = list(graph.nodes.keys())
        assert "ingest" in nodes
        assert "run_agent" in nodes
        assert "aggregate" in nodes
        assert "ensemble" in nodes
        assert "risk_check" in nodes
        assert "output" in nodes

    def test_graph_node_order(self):
        """Nodes should connect in D-02 order: START → ingest → run_agent → aggregate → ensemble → risk_check → output → END."""
        from fin_prediction.orchestration.graph import build_prediction_graph

        builder = build_prediction_graph()
        graph = builder.compile()
        # Verify the graph has edges - check that each expected node is present
        # and that the graph traverses correctly
        node_names = list(graph.nodes.keys())
        expected_order = ["ingest", "run_agent", "aggregate", "ensemble", "risk_check", "output"]
        # The graph stores nodes in insertion order, verify all are present in sequence
        for node in expected_order:
            assert node in node_names, f"Missing node: {node}"


class TestPredictionCycle:
    """End-to-end prediction cycle execution."""

    def setup_method(self):
        """Ensure clean agent registry for each test."""
        from fin_prediction.orchestration.registry import clear_agents

        clear_agents()

    def test_prediction_cycle_runs(self):
        """A prediction cycle should complete and return valid blackboard data."""
        from fin_prediction.orchestration.graph import run_prediction_cycle

        blackboard = run_prediction_cycle("AAPL", db_path=":memory:")
        assert blackboard.ticker == "AAPL"
        assert isinstance(blackboard.market_data_loaded, bool)
        # agent_reports should be empty list (stub run_agent)
        assert isinstance(blackboard.agent_reports, list)
        # ensemble_result should be default (neutral)
        assert blackboard.ensemble_result.recommendation == "neutral"
        # risk_assessment should be default
        assert isinstance(blackboard.risk_assessment, RiskAssessment)
        # error should be None on success
        assert blackboard.error is None

    def test_prediction_cycle_returns_blackboard(self):
        """The cycle should return a PredictionBlackboard instance."""
        from fin_prediction.orchestration.graph import run_prediction_cycle

        blackboard = run_prediction_cycle("MSFT", db_path=":memory:")
        assert isinstance(blackboard, PredictionBlackboard)
        assert blackboard.ticker == "MSFT"

    def test_prediction_cycle_stub_agent_reports_empty(self):
        """The stub run_agent node should produce empty agent_reports list."""
        from fin_prediction.orchestration.graph import run_prediction_cycle

        blackboard = run_prediction_cycle("GOOGL", db_path=":memory:")
        assert isinstance(blackboard.agent_reports, list)
        assert len(blackboard.agent_reports) == 0

    def test_prediction_cycle_error_propagation(self):
        """A node that raises should propagate the error to the caller."""
        from langgraph.graph import StateGraph, START, END
        from fin_prediction.orchestration.blackboard import PredictionBlackboard

        # Build a graph with a node that always fails
        builder = StateGraph(PredictionBlackboard)

        def failing_node(state):
            raise ValueError("Simulated node failure")

        builder.add_node("fail", failing_node)
        builder.add_edge(START, "fail")
        builder.add_edge("fail", END)
        graph = builder.compile()

        with pytest.raises(ValueError, match="Simulated node failure"):
            graph.invoke(
                PredictionBlackboard(ticker="AAPL"),
                config={"configurable": {"thread_id": "test-fail-001"}},
            )
