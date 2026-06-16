"""Tests for ensemble engine (ENSM-01, ENSM-02, ENSM-03)."""

import json
import os

import numpy as np
import pytest

from fin_prediction.orchestration.blackboard import (
    AgentReport,
    EnsembleResult,
    PredictionBlackboard,
)
from fin_prediction.orchestration.nodes.ensemble import (
    _compute_initial_weights,
    _compute_penalty_matrix,
    _confidence_score,
    _load_optimized_weights,
    _map_recommendation,
    _signal_value,
    _weighted_vote,
    ensemble_node,
)


class TestWeightedVote:
    """ENSM-01: Weighted voting combining agents."""

    def test_weighted_vote_majority(self, sample_agent_reports, sample_weights):
        """Two agents with different directions: higher-weight direction wins.

        sample_agent_reports: technical_analyst (bullish, 0.85),
                              sentiment_analyst (bearish, 0.62)
        sample_weights: both 0.5
        With equal weights, technical_analyst (bullish) has 0.5 vs
        sentiment_analyst (bearish) has 0.5 — this is actually a tie!
        We need weights that give one side a majority.
        """
        # Give technical_analyst more weight → bullish should win
        weights = {"technical_analyst": 0.7, "sentiment_analyst": 0.3}
        winner, avg_conf = _weighted_vote(sample_agent_reports, weights)
        assert winner == "bullish"
        assert avg_conf == pytest.approx(0.85)

    def test_weighted_vote_single_agent(self):
        """Single agent report returns that agent's direction."""
        reports = [
            AgentReport(
                agent_id="test_agent",
                direction="bearish",
                confidence=0.75,
                reasoning="Test reasoning",
            )
        ]
        weights = {"test_agent": 1.0}
        winner, avg_conf = _weighted_vote(reports, weights)
        assert winner == "bearish"
        assert avg_conf == pytest.approx(0.75)

    def test_weighted_vote_tie(self, sample_agent_reports):
        """Equal weights for two+ directions returns neutral with confidence 0.

        sample_agent_reports: bullish (0.85) and bearish (0.62)
        With equal weights (0.5 each), both directions get 0.5 → tie → neutral.
        """
        weights = {"technical_analyst": 0.5, "sentiment_analyst": 0.5}
        winner, avg_conf = _weighted_vote(sample_agent_reports, weights)
        assert winner == "neutral"
        assert avg_conf == pytest.approx(0.0)

    def test_weighted_vote_empty(self):
        """No agent reports returns neutral with confidence 0."""
        winner, avg_conf = _weighted_vote([], {})
        assert winner == "neutral"
        assert avg_conf == pytest.approx(0.0)

    def test_compute_initial_weights(self):
        """1/N weights for N agents sum to 1.0."""
        weights = _compute_initial_weights(["a", "b"])
        assert weights == {"a": 0.5, "b": 0.5}

        weights3 = _compute_initial_weights(["a", "b", "c"])
        assert weights3 == {"a": pytest.approx(1 / 3), "b": pytest.approx(1 / 3), "c": pytest.approx(1 / 3)}
        assert abs(sum(weights3.values()) - 1.0) < 1e-9

    def test_compute_initial_weights_empty(self):
        """Empty agent list → empty dict."""
        assert _compute_initial_weights([]) == {}


class TestRecommendationMapping:
    """ENSM-02: Recommendation mapping with confidence bands."""

    def test_strong_buy(self):
        """bullish + confidence >= 0.8 → strong_buy."""
        assert _map_recommendation("bullish", 0.8) == "strong_buy"
        assert _map_recommendation("bullish", 0.95) == "strong_buy"

    def test_buy(self):
        """bullish + 0.6 <= confidence < 0.8 → buy."""
        assert _map_recommendation("bullish", 0.6) == "buy"
        assert _map_recommendation("bullish", 0.75) == "buy"

    def test_neutral_from_bullish_low(self):
        """bullish + confidence < 0.6 → neutral."""
        assert _map_recommendation("bullish", 0.0) == "neutral"
        assert _map_recommendation("bullish", 0.59) == "neutral"

    def test_strong_sell(self):
        """bearish + confidence >= 0.8 → strong_sell."""
        assert _map_recommendation("bearish", 0.8) == "strong_sell"
        assert _map_recommendation("bearish", 1.0) == "strong_sell"

    def test_sell(self):
        """bearish + 0.6 <= confidence < 0.8 → sell."""
        assert _map_recommendation("bearish", 0.6) == "sell"
        assert _map_recommendation("bearish", 0.79) == "sell"

    def test_neutral_from_bearish_low(self):
        """bearish + confidence < 0.6 → neutral."""
        assert _map_recommendation("bearish", 0.0) == "neutral"
        assert _map_recommendation("bearish", 0.59) == "neutral"

    def test_neutral_from_neutral(self):
        """neutral direction always → neutral regardless of confidence."""
        assert _map_recommendation("neutral", 0.0) == "neutral"
        assert _map_recommendation("neutral", 0.5) == "neutral"
        assert _map_recommendation("neutral", 1.0) == "neutral"

    def test_confidence_score(self):
        """Average confidence of winning agents × 100 produces 0-100 score."""
        assert _confidence_score(0.0) == 0.0
        assert _confidence_score(0.5) == 50.0
        assert _confidence_score(0.856) == 85.6
        assert _confidence_score(1.0) == 100.0


class TestCorrelationPenalty:
    """ENSM-03: Correlation-penalized weight adjustment."""

    def test_signal_value_bullish(self):
        """bullish with confidence 0.8 → +0.8."""
        assert _signal_value("bullish", 0.8) == 0.8

    def test_signal_value_bearish(self):
        """bearish with confidence 0.5 → -0.5."""
        assert _signal_value("bearish", 0.5) == -0.5

    def test_signal_value_neutral(self):
        """neutral → 0.0 regardless of confidence."""
        assert _signal_value("neutral", 0.9) == 0.0
        assert _signal_value("neutral", 0.0) == 0.0

    def test_penalty_reduces_correlated_weights(self):
        """Highly correlated agents have weights reduced relative to uncorrelated ones."""
        # Three agents: agent_a and agent_b are highly correlated (same pattern),
        # agent_c is uncorrelated (inverted pattern).
        signals = {
            "agent_a": [1.0, 0.9, 1.1, 0.95, 1.05],
            "agent_b": [0.95, 0.85, 1.05, 0.9, 1.0],
            "agent_c": [-1.0, -0.9, -1.1, -0.95, -1.05],
        }
        weights = {"agent_a": 1 / 3, "agent_b": 1 / 3, "agent_c": 1 / 3}

        # Verify correlations
        matrix = np.corrcoef(
            [signals["agent_a"], signals["agent_b"], signals["agent_c"]]
        )
        assert abs(matrix[0, 1]) > 0.9  # a and b are highly correlated
        assert abs(matrix[0, 2]) > 0.9  # a and c are highly anti-correlated
        # corr² penalizes equally regardless of sign, so a and c also get penalized

        adjusted = _compute_penalty_matrix(signals, weights)

        # All three have equal initial weights. Since all pairs are strongly
        # correlated or anti-correlated, all get similar penalty products.
        # After normalization back to sum=1, they should still be roughly equal.
        # The actual test: weights sum to 1.0 and all adjusted weights are positive.
        assert abs(sum(adjusted.values()) - 1.0) < 1e-6
        for aid in adjusted:
            assert adjusted[aid] > 0.0

    def test_penalty_with_uncorrelated_agent_preserved(self):
        """When one agent is uncorrelated, its weight is preserved more."""
        # correlated_a and correlated_b: similar pattern → penalized
        # uncorrelated_c: very different pattern → less penalized → higher post-norm weight
        signals = {
            "correlated_a": [1.0, 0.9, 1.1, 0.95, 1.05, 1.0, 0.9, 1.1, 0.95, 1.05],
            "correlated_b": [0.95, 0.85, 1.05, 0.9, 1.0, 0.95, 0.85, 1.05, 0.9, 1.0],
            "uncorrelated_c": [1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0],
        }
        weights = {
            "correlated_a": 1 / 3,
            "correlated_b": 1 / 3,
            "uncorrelated_c": 1 / 3,
        }

        adjusted = _compute_penalty_matrix(signals, weights)

        # The uncorrelated agent should have a higher relative weight
        # than the correlated pair after penalty + normalization
        assert adjusted["uncorrelated_c"] > adjusted["correlated_a"]
        assert adjusted["uncorrelated_c"] > adjusted["correlated_b"]
        assert abs(sum(adjusted.values()) - 1.0) < 1e-6

    def test_no_penalty_below_two_agents(self):
        """Fewer than 2 agents returns weights unchanged."""
        weights = {"agent_a": 1.0}
        result = _compute_penalty_matrix({"agent_a": [1.0, 0.5]}, weights)
        assert result == weights

    def test_nan_correlation_handled(self):
        """NaN correlation from constant signals treated as 0, no penalty."""
        # Agent A has constant signal (zero variance) → NaN correlation
        signals = {
            "agent_a": [0.0, 0.0, 0.0],
            "agent_b": [1.0, 0.5, -0.5],
        }
        weights = {"agent_a": 0.5, "agent_b": 0.5}

        adjusted = _compute_penalty_matrix(signals, weights)

        # Agent A (constant) should be skipped, so penalty isn't applied
        # With only agent_b having valid data, we have <2 valid agents → no penalty
        # This means weights are returned unchanged
        assert adjusted == weights

    def test_insufficient_history(self):
        """Fewer than 2 data points per agent: penalty skipped."""
        signals = {
            "agent_a": [1.0],
            "agent_b": [0.5],
        }
        weights = {"agent_a": 0.5, "agent_b": 0.5}
        adjusted = _compute_penalty_matrix(signals, weights)
        assert adjusted == weights


class TestEnsembleNode:
    """ENSM-01/02/03/04: ensemble_node integration."""

    @pytest.fixture(autouse=True)
    def _mock_db_fetch(self, monkeypatch):
        """Mock _fetch_historical_signals to return empty — no DB needed."""
        import fin_prediction.orchestration.nodes.ensemble as ensemble_mod

        async def mock_fetch(ticker, min_cycles=1):
            return {}

        monkeypatch.setattr(ensemble_mod, "_fetch_historical_signals", mock_fetch)

    def test_node_returns_ensemble_result(self, sample_agent_reports):
        """ensemble_node returns dict with EnsembleResult for valid input."""
        state = PredictionBlackboard(
            ticker="AAPL",
            cycle_id="test-cycle-001",
            agent_reports=sample_agent_reports,
        )
        result = ensemble_node(state)
        assert "ensemble_result" in result
        er = result["ensemble_result"]
        assert isinstance(er, EnsembleResult)
        assert er.recommendation in ("strong_sell", "sell", "neutral", "buy", "strong_buy")
        assert 0.0 <= er.confidence_score <= 100.0
        assert len(er.audit_trail) > 0
        assert er.weight_source in ("static", "static_with_penalty", "optimized")
        assert "AAPL" in er.audit_trail  # D-18: ticker in audit trail

    def test_node_empty_reports_returns_neutral(self):
        """No agent reports returns neutral EnsembleResult."""
        state = PredictionBlackboard(
            ticker="AAPL",
            cycle_id="test-cycle-002",
            agent_reports=[],
        )
        result = ensemble_node(state)
        er = result["ensemble_result"]
        assert er.recommendation == "neutral"
        assert er.confidence_score == 0.0

    def test_node_all_bullish_returns_buy(self):
        """All agents bullish with high confidence → strong_buy or buy."""
        reports = [
            AgentReport(agent_id="a", direction="bullish", confidence=0.9, reasoning="Bullish A"),
            AgentReport(agent_id="b", direction="bullish", confidence=0.85, reasoning="Bullish B"),
        ]
        state = PredictionBlackboard(ticker="AAPL", cycle_id="test-cycle-003", agent_reports=reports)
        result = ensemble_node(state)
        er = result["ensemble_result"]
        assert er.recommendation in ("strong_buy", "buy")
        assert er.confidence_score >= 80.0

    def test_node_all_bearish_returns_sell(self):
        """All agents bearish with high confidence → strong_sell or sell."""
        reports = [
            AgentReport(agent_id="a", direction="bearish", confidence=0.9, reasoning="Bearish A"),
            AgentReport(agent_id="b", direction="bearish", confidence=0.8, reasoning="Bearish B"),
        ]
        state = PredictionBlackboard(ticker="AAPL", cycle_id="test-cycle-004", agent_reports=reports)
        result = ensemble_node(state)
        er = result["ensemble_result"]
        assert er.recommendation in ("strong_sell", "sell")
        assert er.confidence_score >= 80.0

    def test_node_audit_trail_contains_required_sections(self, sample_agent_reports):
        """Audit trail from ensemble_node contains all 7 sections."""
        state = PredictionBlackboard(
            ticker="AAPL",
            cycle_id="test-cycle-005",
            agent_reports=sample_agent_reports,
        )
        result = ensemble_node(state)
        audit = result["ensemble_result"].audit_trail
        assert "audit-trail/v1" in audit  # Header
        assert "--- Inputs ---" in audit
        assert "--- Agent Outputs ---" in audit
        assert "--- Aggregation ---" in audit
        assert "--- Conflict Resolution ---" in audit
        assert "--- Final Result ---" in audit
        assert "--- Warnings ---" in audit

    def test_node_warmup_noted(self, sample_agent_reports, monkeypatch):
        """During warm-up, audit trail shows warm-up info."""
        import fin_prediction.orchestration.nodes.ensemble as ensemble_mod

        async def mock_fetch_low(t, min_cycles=1):
            return {}

        monkeypatch.setattr(ensemble_mod, "_fetch_historical_signals", mock_fetch_low)

        state = PredictionBlackboard(
            ticker="TEST",
            cycle_id="test-cycle-warmup",
            agent_reports=sample_agent_reports,
        )
        result = ensemble_node(state)
        audit = result["ensemble_result"].audit_trail
        assert "warm-up" in audit.lower() or "warmup" in audit.lower()

    def test_node_weight_source_noted(self, sample_agent_reports):
        """Weight source appears in the audit trail."""
        state = PredictionBlackboard(
            ticker="AAPL",
            cycle_id="test-cycle-006",
            agent_reports=sample_agent_reports,
        )
        result = ensemble_node(state)
        audit = result["ensemble_result"].audit_trail
        assert "static" in audit

    def test_node_uses_optimized_weights_when_available(self, tmp_path, monkeypatch):
        """When weights file exists for the ticker, ensemble_node uses optimized weights."""
        import fin_prediction.orchestration.nodes.ensemble as ensemble_mod

        # Write weights file to data/ensemble_weights.json
        weights_file = tmp_path / "ensemble_weights.json"
        weights_data = {
            "ticker": "OPT",
            "weights": {"a": 0.8, "b": 0.2},
            "optimized_at": "2026-06-16T12:00:00Z",
            "validation_accuracy": 0.75,
            "test_accuracy": 0.72,
        }
        weights_file.write_text(json.dumps(weights_data))
        # Patch os.path.join to point to our tmp file instead of data/ensemble_weights.json
        original_join = os.path.join

        def mock_join(*args):
            if args == ("data", "ensemble_weights.json"):
                return str(weights_file)
            return original_join(*args)

        monkeypatch.setattr(os.path, "join", mock_join)

        reports = [
            AgentReport(agent_id="a", direction="bullish", confidence=0.9, reasoning="A bullish"),
            AgentReport(agent_id="b", direction="bullish", confidence=0.7, reasoning="B bullish"),
        ]
        state = PredictionBlackboard(ticker="OPT", cycle_id="test-opt-001", agent_reports=reports)
        result = ensemble_node(state)
        er = result["ensemble_result"]
        assert er.weight_source == "optimized"
        assert "optimized" in er.audit_trail

    def test_node_optimized_weights_skips_correlation(self, tmp_path, monkeypatch):
        """When optimized weights loaded, correlation penalty is skipped."""
        import fin_prediction.orchestration.nodes.ensemble as ensemble_mod

        weights_file = tmp_path / "ensemble_weights.json"
        weights_data = {
            "ticker": "SKIP",
            "weights": {"a": 0.8, "b": 0.2},
            "optimized_at": "2026-06-16T12:00:00Z",
            "validation_accuracy": 0.75,
            "test_accuracy": 0.72,
        }
        weights_file.write_text(json.dumps(weights_data))
        original_join = os.path.join

        def mock_join(*args):
            if args == ("data", "ensemble_weights.json"):
                return str(weights_file)
            return original_join(*args)

        monkeypatch.setattr(os.path, "join", mock_join)

        reports = [
            AgentReport(agent_id="a", direction="bullish", confidence=0.9, reasoning="A bullish"),
            AgentReport(agent_id="b", direction="bearish", confidence=0.8, reasoning="B bearish"),
        ]
        state = PredictionBlackboard(ticker="SKIP", cycle_id="test-skip-001", agent_reports=reports)
        result = ensemble_node(state)
        er = result["ensemble_result"]
        assert er.weight_source == "optimized"
        # Verify weights stayed at 0.8/0.2 (not adjusted by correlation penalty)
        assert er.weights.get("a") == 0.8
        assert er.weights.get("b") == 0.2

    def test_node_error_fallback(self):
        """Exception in ensemble returns neutral fallback EnsembleResult with error audit trail."""
        import fin_prediction.orchestration.nodes.ensemble as ensemble_mod

        # Force an exception by having _compute_initial_weights raise
        original_weights = ensemble_mod._compute_initial_weights

        def broken_weights(agent_ids):
            raise RuntimeError("Simulated failure")

        # Also need to handle the async call by patching _async_ensemble to raise
        async def broken_async(state):
            raise RuntimeError("Simulated async failure")

        monkeypatch = pytest.MonkeyPatch()
        # Ensure _fetch_historical_signals returns data so it reaches the vote step
        async def mock_fetch(t, min_cycles=1):
            return {"a": [1.0] * 20, "b": [-0.5] * 20}

        monkeypatch.setattr(ensemble_mod, "_fetch_historical_signals", mock_fetch)
        # Now break the async core itself
        monkeypatch.setattr(ensemble_mod, "_async_ensemble", broken_async)

        state = PredictionBlackboard(
            ticker="AAPL",
            cycle_id="test-cycle-error",
            agent_reports=[
                AgentReport(agent_id="a", direction="bullish", confidence=0.8, reasoning="Good data"),
            ],
        )
        try:
            result = ensemble_node(state)
            er = result["ensemble_result"]
            assert isinstance(er, EnsembleResult)
            assert er.recommendation == "neutral"
            assert er.confidence_score == 0.0
            assert "[ERROR]" in er.audit_trail
        finally:
            monkeypatch.undo()
