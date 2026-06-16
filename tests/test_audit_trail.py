"""Tests for ensemble audit trail generation (ENSM-04)."""

import pytest
from fin_prediction.orchestration.blackboard import AgentReport

from fin_prediction.orchestration.nodes.ensemble import (
    AUDIT_TRAIL_SCHEMA,
    MAX_AUDIT_LENGTH,
    _build_audit_trail,
)


class TestAuditTrailSections:
    """ENSM-04: Audit trail structure and content."""

    def _make_report(
        self,
        agent_id: str,
        direction: str = "bullish",
        confidence: float = 0.8,
        reasoning: str = "Test reasoning.",
    ) -> AgentReport:
        return AgentReport(
            agent_id=agent_id,
            direction=direction,
            confidence=confidence,
            reasoning=reasoning,
        )

    def test_all_seven_sections_present(self, sample_agent_reports, sample_weights):
        """Header, Inputs, Agent Outputs, Aggregation, Conflict Resolution, Final Result, Warnings."""
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=sample_agent_reports,
            weights=sample_weights,
            weight_source="static",
            winning_direction="bullish",
            confidence_score=85.0,
            recommendation="strong_buy",
            warmup_info=None,
            warnings=[],
        )

        assert "=== audit-trail/v1 ===" in trail
        assert "--- Inputs ---" in trail
        assert "--- Agent Outputs ---" in trail
        assert "--- Aggregation ---" in trail
        assert "--- Conflict Resolution ---" in trail
        assert "--- Final Result ---" in trail
        assert "--- Warnings ---" in trail

    def test_header_contains_schema_version(self):
        """Header includes 'audit-trail/v1'."""
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=[self._make_report("test_agent")],
            weights={"test_agent": 1.0},
            weight_source="static",
            winning_direction="bullish",
            confidence_score=80.0,
            recommendation="strong_buy",
            warmup_info=None,
            warnings=[],
        )
        assert AUDIT_TRAIL_SCHEMA in trail

    def test_inputs_contains_ticker(self):
        """Inputs section includes the ticker field per D-18."""
        trail = _build_audit_trail(
            ticker="MSFT",
            cycle_id="pred-MSFT-5678",
            agent_reports=[self._make_report("test_agent")],
            weights={"test_agent": 1.0},
            weight_source="static",
            winning_direction="bearish",
            confidence_score=60.0,
            recommendation="sell",
            warmup_info=None,
            warnings=[],
        )
        assert "MSFT" in trail
        # Verify ticker is in Inputs section specifically
        inputs_section = trail[trail.index("--- Inputs ---"):trail.index("--- Agent Outputs ---")]
        assert "MSFT" in inputs_section

    def test_agent_outputs_reasoning_truncated(self):
        """Agent reasoning truncated to 200 characters per D-17."""
        long_reasoning = "A" * 500
        reports = [
            self._make_report("test_agent", reasoning=long_reasoning)
        ]
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=reports,
            weights={"test_agent": 1.0},
            weight_source="static",
            winning_direction="bullish",
            confidence_score=80.0,
            recommendation="strong_buy",
            warmup_info=None,
            warnings=[],
        )
        # The reasoning in the audit trail should be 200 chars + "..."
        outputs_section = trail[trail.index("--- Agent Outputs ---"):trail.index("--- Aggregation ---")]
        # Find line with "Reasoning:" and extract reasoning between "Reasoning: " and "..."
        for line in outputs_section.split("\n"):
            if "Reasoning:" in line:
                # Extract text after "Reasoning: " and before trailing "..."
                reason_part = line[line.index("Reasoning: ") + len("Reasoning: "):]
                if reason_part.endswith("..."):
                    reason_text = reason_part[:-3]
                else:
                    reason_text = reason_part
                assert len(reason_text) == 200
                break

    def test_audit_trail_max_length(self):
        """Audit trail truncated to max 50,000 characters per D-20."""
        # Generate many warnings to push past the limit
        many_warnings = [f"Warning {i}: " + "x" * 200 for i in range(500)]
        reports = [
            self._make_report("test_agent", reasoning="A" * 500)
        ]
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=reports,
            weights={"test_agent": 1.0},
            weight_source="static",
            winning_direction="bullish",
            confidence_score=80.0,
            recommendation="strong_buy",
            warmup_info=None,
            warnings=many_warnings,
        )
        assert len(trail) <= MAX_AUDIT_LENGTH

    def test_warnings_section_truncated_last(self):
        """Warnings section truncated before aggregation math per D-20."""
        # Generate output with enough warnings to trigger truncation
        many_warnings = [f"Warning {i}: " + "x" * 100 for i in range(1000)]
        reports = [
            self._make_report("test_agent", reasoning="A" * 500)
        ]
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=reports,
            weights={"test_agent": 1.0},
            weight_source="static",
            winning_direction="bullish",
            confidence_score=80.0,
            recommendation="strong_buy",
            warmup_info=None,
            warnings=many_warnings,
        )
        assert len(trail) <= MAX_AUDIT_LENGTH
        # Aggregation section header should be present
        assert "--- Aggregation ---" in trail
        # Warnings section should be either absent or truncated
        # (The test verifies the Aggregation math is preserved)

    def test_warmup_noted_in_audit(self):
        """Warm-up state noted in audit trail per D-11."""
        warmup_info = "[INFO] Correlation penalty inactive: warm-up period (5/20 cycles)"
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=[self._make_report("test_agent")],
            weights={"test_agent": 1.0},
            weight_source="static",
            winning_direction="bullish",
            confidence_score=80.0,
            recommendation="strong_buy",
            warmup_info=warmup_info,
            warnings=[],
        )
        # Warm-up info should appear in the Aggregation section
        agg_section = trail[trail.index("--- Aggregation ---"):trail.index("--- Conflict Resolution ---")]
        assert warmup_info in agg_section

    def test_weight_source_noted(self):
        """Weight source (static/optimized) noted in Aggregation section per D-05."""
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=[self._make_report("test_agent")],
            weights={"test_agent": 1.0},
            weight_source="optimized",
            winning_direction="bullish",
            confidence_score=80.0,
            recommendation="strong_buy",
            warmup_info=None,
            warnings=[],
        )
        agg_section = trail[trail.index("--- Aggregation ---"):trail.index("--- Conflict Resolution ---")]
        assert "optimized" in agg_section

    def test_agent_outputs_alphabetical(self):
        """Agent rows alphabetical by agent_id."""
        reports = [
            self._make_report("z_agent", direction="bearish", confidence=0.6),
            self._make_report("a_agent", direction="bullish", confidence=0.9),
        ]
        trail = _build_audit_trail(
            ticker="AAPL",
            cycle_id="pred-AAPL-1234",
            agent_reports=reports,
            weights={"a_agent": 0.5, "z_agent": 0.5},
            weight_source="static",
            winning_direction="bullish",
            confidence_score=90.0,
            recommendation="strong_buy",
            warmup_info=None,
            warnings=[],
        )
        # Find the agent output lines
        outputs_section = trail[trail.index("--- Agent Outputs ---"):trail.index("--- Aggregation ---")]
        a_idx = outputs_section.index("a_agent")
        z_idx = outputs_section.index("z_agent")
        assert a_idx < z_idx, "a_agent should appear before z_agent"
