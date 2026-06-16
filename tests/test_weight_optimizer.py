"""Tests for weight optimizer utility (ENSM-05)."""

import pytest


class TestWeightOptimizer:
    """ENSM-05: Triple hold-out weight optimization."""

    def test_grid_search_increments(self):
        """Grid search uses 0.1 weight steps."""
        pytest.skip("Implement in Plan 04")

    def test_triple_holdout_separation(self):
        """Optimization time period separate from agent parameter tuning."""
        pytest.skip("Implement in Plan 04")

    def test_weights_differ_from_equal(self):
        """Optimized weights differ from 1/N default."""
        pytest.skip("Implement in Plan 04")

    def test_cli_invocation(self):
        """CLI entry point produces expected output format."""
        pytest.skip("Implement in Plan 04")
