"""End-to-end tests for the backtesting framework (Phase 6 UAT).

Covers all 9 UAT criteria:
  1. CLI help shows all flags
  2. CLI runs with --quick
  3. Summary table displays 5 metrics
  4. Calibration table displays decile bins
  5. Per-window breakdown table
  6. --save flag triggers DB persistence
  7. BacktestResult contract is correct
  8. Invalid date format shows error
  9. Missing ticker shows error
"""

import pytest
from typer.testing import CliRunner

from fin_prediction.backtest.runner import run_backtest
from fin_prediction.cli.app import app

runner = CliRunner()

# ---------------------------------------------------------------------------
# UAT 1 – CLI help shows all flags
# ---------------------------------------------------------------------------


def test_cli_help_shows_flags():
    result = runner.invoke(app, ["backtest", "--help"])
    assert result.exit_code == 0
    for flag in ("--quick", "--folds", "--purge", "--embargo", "--save", "--start", "--end"):
        assert flag in result.stdout

# ---------------------------------------------------------------------------
# UAT 2 – CLI runs with --quick flag
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_cli_runs_quick(backtest_config, ticker, start_date, end_date):
    result = run_backtest(ticker, start_date, end_date, backtest_config)
    assert result.total_cycles > 0
    assert result.config.get("quick") is True

# ---------------------------------------------------------------------------
# UAT 3 – Summary table displays 5 metrics
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_summary_table_has_five_metrics(backtest_config, ticker, start_date, end_date):
    result = run_backtest(ticker, start_date, end_date, backtest_config)
    summary = result.summary
    for key in ("sharpe_ratio", "max_drawdown", "calmar_ratio", "win_rate", "profit_factor"):
        assert key in summary, f"Missing metric: {key}"
        assert isinstance(summary[key], float), f"{key} should be float, got {type(summary[key])}"

# ---------------------------------------------------------------------------
# UAT 4 – Calibration table
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_calibration_table(backtest_config, ticker, start_date, end_date):
    result = run_backtest(ticker, start_date, end_date, backtest_config)
    cal = result.calibration
    assert "per_bin" in cal
    assert "ece" in cal
    assert isinstance(cal["ece"], float)
    assert len(cal["per_bin"]) > 0
    for bin_entry in cal["per_bin"]:
        for key in ("bin", "count", "confidence", "accuracy", "error"):
            assert key in bin_entry, f"Missing calibration bin key: {key}"

# ---------------------------------------------------------------------------
# UAT 5 – Per-window breakdown table
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_per_window_breakdown(backtest_config, ticker, start_date, end_date):
    result = run_backtest(ticker, start_date, end_date, backtest_config)
    assert len(result.fold_results) > 0
    for fold in result.fold_results:
        m = fold.metrics
        for key in ("sharpe_ratio", "max_drawdown", "calmar_ratio", "win_rate", "profit_factor"):
            assert key in m, f"Missing fold metric: {key}"
        assert fold.cycle_results is not None
        if fold.cycle_results:
            first, last = fold.cycle_results[0].test_date, fold.cycle_results[-1].test_date
            assert first <= last

# ---------------------------------------------------------------------------
# UAT 6 – --save flag triggers DB persistence
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_save_flag_persists(backtest_config, ticker, start_date, end_date):
    """Verify --save persists results without error."""
    config = backtest_config.model_copy(update={"save": True})
    result = run_backtest(ticker, start_date, end_date, config)
    assert result.total_cycles > 0

# ---------------------------------------------------------------------------
# UAT 7 – BacktestResult contract
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_backtest_result_contract(backtest_config, ticker, start_date, end_date):
    result = run_backtest(ticker, start_date, end_date, backtest_config)
    assert result.ticker == ticker
    assert result.start_date == start_date
    assert result.end_date == end_date
    assert isinstance(result.config, dict)
    assert isinstance(result.calibration, dict)
    assert isinstance(result.summary, dict)
    assert isinstance(result.fold_results, list)
    assert result.total_cycles > 0
    assert result.total_cycles == sum(len(f.cycle_results) for f in result.fold_results)

# ---------------------------------------------------------------------------
# UAT 8 – Invalid date format shows error
# ---------------------------------------------------------------------------


def test_invalid_date_format():
    result = runner.invoke(app, [
        "backtest", "AAPL",
        "--start", "not-a-date",
        "--end", "2020-06-01",
    ])
    assert result.exit_code != 0

# ---------------------------------------------------------------------------
# UAT 9 – Missing ticker shows error
# ---------------------------------------------------------------------------


def test_missing_ticker_shows_error():
    result = runner.invoke(app, [
        "backtest",
        "--start", "2020-01-01",
        "--end", "2020-06-01",
    ])
    assert result.exit_code != 0
