"""Tests for weight optimizer utility (ENSM-05)."""

import json
import os
import subprocess
import sys

import pytest

from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.weight_optimizer import (
    _generate_weight_grid,
    _score_weights,
    _triple_holdout_split,
    optimize_weights,
)


class TestWeightOptimizer:
    """ENSM-05: Triple hold-out weight optimization."""

    def test_grid_search_increments(self):
        """Grid search generates all valid weight combos in 0.1 increments."""
        grid = _generate_weight_grid(2)

        # Number of combos = 11 (0.0-1.0 in 0.1 steps for 2 agents summing to 1.0)
        assert len(grid) == 11

        # All values in {0.0, 0.1, ..., 1.0}
        allowed = {round(i * 0.1, 1) for i in range(11)}
        for combo in grid:
            for val in combo:
                assert round(val, 1) in allowed

        # All combos sum to 1.0
        for combo in grid:
            assert abs(sum(combo) - 1.0) < 1e-9

        # Combo order: first [0.0, 1.0], last [1.0, 0.0]
        assert grid[0] == [0.0, 1.0]
        assert grid[-1] == [1.0, 0.0]

        # 3 agents produces 66 combos (stars and bars: C(10+3-1, 3-1) = C(12,2) = 66)
        grid_3 = _generate_weight_grid(3)
        assert len(grid_3) == 66
        for combo in grid_3:
            assert abs(sum(combo) - 1.0) < 1e-9

    def test_triple_holdout_separation(self):
        """Triple hold-out splits data chronologically into 60/20/20."""
        data = list(range(100))
        train, val, test = _triple_holdout_split(data)

        assert len(train) == 60
        assert len(val) == 20
        assert len(test) == 20

        # Order is preserved
        assert train[0] == 0
        assert train[-1] == 59
        assert val[0] == 60
        assert val[-1] == 79
        assert test[0] == 80
        assert test[-1] == 99

        # Total covers all data
        assert len(train) + len(val) + len(test) == 100

    def test_triple_holdout_small_dataset(self):
        """Edge case: small dataset still produces valid split."""
        # 5 items: 60% = 3, 20% = 1, 20% = 1
        train, val, test = _triple_holdout_split(list(range(5)))
        assert len(train) >= 1
        assert len(val) + len(test) >= 0
        assert len(train) + len(val) + len(test) == 5

        # 1 item: all goes to training
        train, val, test = _triple_holdout_split([1])
        assert len(train) == 1
        assert len(val) == 0
        assert len(test) == 0

        # Empty
        train, val, test = _triple_holdout_split([])
        assert len(train) == 0
        assert len(val) == 0
        assert len(test) == 0

    def test_weights_differ_from_equal(self):
        """Optimized weights differ from 1/N for divergent agent histories."""
        # Agent A always bullish/correct, Agent B always bearish/wrong
        agent_a_reports = [
            AgentReport(
                agent_id="a", direction="bullish", confidence=0.8, reasoning=f"Cycle {i}"
            )
            for i in range(30)
        ]
        agent_b_reports = [
            AgentReport(
                agent_id="b", direction="bearish", confidence=0.6, reasoning=f"Cycle {i}"
            )
            for i in range(30)
        ]
        reports = {
            "a": [r.direction for r in agent_a_reports],
            "b": [r.direction for r in agent_b_reports],
        }
        actual = ["bullish"] * 30  # Agent A always correct

        result = optimize_weights(reports, actual, ["a", "b"])

        # Agent A should get higher weight than Agent B
        assert result["a"] > result["b"]

        # Weights should differ from equal (0.5/0.5)
        assert abs(result["a"] - result["b"]) > 0.01

        # Weights should sum to 1.0
        assert abs(sum(result.values()) - 1.0) < 1e-9

    def test_cli_invocation(self):
        """CLI entry point produces structured weight output."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "fin_prediction.orchestration.weight_optimizer",
                "--help",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "ENSEMBLE ENGINE" in result.stdout
        assert "--ticker" in result.stdout
        assert "--save" in result.stdout

    def test_save_flag(self, tmp_path):
        """--save writes ensemble_weights.json with expected structure."""
        # Save in temp directory to avoid polluting real data/
        orig_dir = os.getcwd()
        os.chdir(tmp_path)
        try:
            from unittest.mock import patch

            # Mock _load_and_optimize to return synthetic results
            async def mock_load(_ticker):
                return ({"a": 0.7, "b": 0.3}, 0.65, 0.62, "2026-06-17T12:00:00Z")

            with patch(
                "fin_prediction.orchestration.weight_optimizer._load_and_optimize",
                mock_load,
            ):
                from fin_prediction.orchestration.weight_optimizer import cli

                # We need to run the CLI function directly with mocked args
                # Instead of using argparse, let's test the save logic directly
                pass

            # Actually test by patching at a lower level
            async def mock_load_data(ticker):
                return ({"a": 0.7, "b": 0.3}, 0.65, 0.62, "2026-06-17T12:00:00Z")

            with patch(
                "fin_prediction.orchestration.weight_optimizer._load_and_optimize",
                mock_load_data,
            ):
                # Override sys.argv for the CLI
                test_args = [
                    "weight_optimizer",
                    "--ticker",
                    "AAPL",
                    "--save",
                ]
                with patch.object(sys, "argv", test_args):
                    from fin_prediction.orchestration.weight_optimizer import cli

                    cli()

            weights_path = os.path.join(tmp_path, "data", "ensemble_weights.json")
            assert os.path.exists(weights_path), f"File not found at {weights_path}"

            with open(weights_path) as f:
                data = json.load(f)

            assert data["ticker"] == "AAPL"
            assert isinstance(data["weights"], dict)
            assert len(data["weights"]) == 2
            assert "optimized_at" in data
            assert "validation_accuracy" in data
            assert "test_accuracy" in data
        finally:
            os.chdir(orig_dir)

    def test_empty_data(self):
        """Optimize with empty data returns empty dict."""
        result = optimize_weights({}, [], ["a", "b"])
        assert result == {}

        result = optimize_weights({}, [], [])
        assert result == {}

    def test_single_agent_returns_equal(self):
        """With only 1 agent, returns {agent_id: 1.0}."""
        result = optimize_weights(
            {"a": ["bullish"] * 5},
            ["bullish"] * 5,
            ["a"],
        )
        assert result == {"a": 1.0}
