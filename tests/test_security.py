"""Security tests for orchestration layer (T-02-01, T-02-02, T-02-03).

Hardening tests for ticker validation, schema field constraints, and
error response formatting. Added in Plan 05.
"""

import pytest

from fin_prediction.orchestration.blackboard import (
    AgentReport,
    EnsembleResult,
    PredictionBlackboard,
    RiskAssessment,
)
from fin_prediction.orchestration.nodes.ingest import _validate_ticker


class TestTickerValidation:
    """T-02-01 mitigation: ticker validation against configured universe."""

    def test_valid_ticker_in_universe(self):
        """Known ticker from universe passes validation."""
        # AAPL is in the default tickers list
        _validate_ticker("AAPL")  # Should not raise

    def test_valid_ticker_case_insensitive(self):
        _validate_ticker("aapl")  # Should not raise (case-insensitive)

    def test_unknown_ticker_raises(self):
        """Unknown ticker raises ValueError."""
        with pytest.raises(ValueError, match="Unknown ticker"):
            _validate_ticker("INVALID123", valid_tickers=["AAPL", "MSFT"])

    def test_empty_ticker_raises(self):
        with pytest.raises(ValueError, match="non-empty"):
            _validate_ticker("", valid_tickers=["AAPL"])

    def test_whitespace_ticker_raises(self):
        with pytest.raises(ValueError, match="non-empty"):
            _validate_ticker("   ", valid_tickers=["AAPL"])

    def test_invalid_format_raises(self):
        """Ticker with special characters raises."""
        with pytest.raises(ValueError, match="Invalid ticker format"):
            _validate_ticker("AAPL<script>", valid_tickers=["AAPL"])

    def test_oversized_ticker_raises(self):
        """Ticker longer than 10 chars raises."""
        with pytest.raises(ValueError, match="Invalid ticker format"):
            _validate_ticker("A" * 20, valid_tickers=[])

    def test_lowercase_ticker_in_universe(self):
        """Case-insensitive match against universe."""
        _validate_ticker("aapl", valid_tickers=["AAPL", "MSFT"])


class TestSchemaHardening:
    """V5 Input Validation: Pydantic field constraints."""

    def test_agent_id_max_length(self):
        with pytest.raises(ValueError):
            AgentReport(agent_id="x" * 65, direction="bullish", confidence=0.5, reasoning="test")

    def test_agent_id_valid_length(self):
        report = AgentReport(agent_id="x" * 64, direction="bullish", confidence=0.5, reasoning="test")
        assert len(report.agent_id) == 64

    def test_reasoning_max_length(self):
        with pytest.raises(ValueError):
            AgentReport(agent_id="test", direction="bullish", confidence=0.5, reasoning="x" * 10001)

    def test_ticker_max_length(self):
        with pytest.raises(ValueError):
            PredictionBlackboard(ticker="A" * 11)

    def test_ticker_min_length(self):
        with pytest.raises(ValueError):
            PredictionBlackboard(ticker="")
