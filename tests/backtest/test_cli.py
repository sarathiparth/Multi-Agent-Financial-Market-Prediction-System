import asyncio
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from typer.testing import CliRunner

from fin_prediction.cli.app import app
from fin_prediction.backtest.models import BacktestResult, FoldResult, CycleResult

runner = CliRunner()


class TestBacktestCli:
    def test_help_displays_all_flags(self):
        result = runner.invoke(app, ["backtest", "--help"])
        assert result.exit_code == 0
        assert "--quick" in result.stdout
        assert "--folds" in result.stdout
        assert "--purge" in result.stdout
        assert "--embargo" in result.stdout
        assert "--save" in result.stdout
        assert "--start" in result.stdout
        assert "--end" in result.stdout

    def test_requires_ticker(self):
        result = runner.invoke(app, ["backtest"])
        assert result.exit_code != 0

    def test_backtest_subcommand_registered(self):
        result = runner.invoke(app, ["backtest", "--help"])
        assert result.exit_code == 0
        assert "TICKER" in result.stdout

    @patch("fin_prediction.cli.backtest_cmd.asyncio.run")
    def test_quick_flag(self, mock_run):
        mock_run.return_value = BacktestResult(
            ticker="AAPL",
            start_date=date(2020, 1, 1),
            end_date=date(2020, 6, 1),
            config={"quick": True},
            calibration={"ece": 0.0, "per_bin": [], "total_predictions": 0},
            summary={"sharpe_ratio": 1.0, "max_drawdown": -0.1, "calmar_ratio": 0.5, "win_rate": 0.6, "profit_factor": 1.5},
            fold_results=[],
            total_cycles=0,
        )
        result = runner.invoke(app, [
            "backtest", "AAPL",
            "--start", "2020-01-01",
            "--end", "2020-06-01",
            "--quick",
        ])
        assert result.exit_code == 0

    def test_date_parsing_error(self):
        result = runner.invoke(app, [
            "backtest", "AAPL",
            "--start", "not-a-date",
            "--end", "2020-06-01",
        ])
        assert result.exit_code != 0


class TestDisplayFunctions:
    def test_display_summary(self):
        from fin_prediction.cli.backtest_cmd import _display_summary
        result = BacktestResult(
            ticker="AAPL",
            start_date=date(2020, 1, 1),
            end_date=date(2020, 6, 1),
            config={"quick": True},
            calibration={"ece": 0.0, "per_bin": []},
            summary={"sharpe_ratio": 1.0, "max_drawdown": -0.1, "calmar_ratio": 0.5, "win_rate": 0.6, "profit_factor": 1.5},
            fold_results=[],
        )
        _display_summary(result)

    def test_display_calibration(self):
        from fin_prediction.cli.backtest_cmd import _display_calibration
        calibration = {
            "ece": 0.05,
            "total_predictions": 10,
            "per_bin": [
                {"bin": "0-10", "count": 5, "confidence": 0.05, "accuracy": 0.0, "error": 0.05},
                {"bin": "90-100", "count": 5, "confidence": 0.95, "accuracy": 0.90, "error": 0.05},
            ],
        }
        _display_calibration(calibration)

    def test_display_per_window(self):
        from fin_prediction.cli.backtest_cmd import _display_per_window
        result = BacktestResult(
            ticker="AAPL",
            start_date=date(2020, 1, 1),
            end_date=date(2020, 6, 1),
            config={"quick": True},
            calibration={"ece": 0.0, "per_bin": []},
            summary={},
            fold_results=[
                FoldResult(
                    fold_index=0,
                    metrics={"sharpe_ratio": 1.5, "max_drawdown": -0.1, "calmar_ratio": 0.8, "win_rate": 0.7, "profit_factor": 2.0},
                    cycle_results=[],
                    test_start=date(2020, 3, 1),
                    test_end=date(2020, 4, 1),
                ),
            ],
        )
        _display_per_window(result)


class TestPersistFlag:
    @patch("fin_prediction.cli.backtest_cmd._persist_backtest")
    @patch("fin_prediction.cli.backtest_cmd.asyncio.run")
    def test_save_triggers_persistence(self, mock_run, mock_persist):
        mock_run.side_effect = [
            BacktestResult(
                ticker="AAPL",
                start_date=date(2020, 1, 1),
                end_date=date(2020, 6, 1),
                config={"quick": True},
                calibration={"ece": 0.0, "per_bin": []},
                summary={},
                fold_results=[],
            ),
            None,
        ]
        result = runner.invoke(app, [
            "backtest", "AAPL",
            "--start", "2020-01-01",
            "--end", "2020-06-01",
            "--quick",
            "--save",
        ])
        assert result.exit_code == 0
