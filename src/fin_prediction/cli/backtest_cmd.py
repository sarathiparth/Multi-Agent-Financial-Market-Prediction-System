"""`fin-prediction backtest` CLI command (D-13).

Invokes the backtest runner and displays Rich table output.
Supports --quick, --folds, --purge, --embargo, --save flags.
Per D-13, displays summary table with 5 metrics, per-window
breakdown, and calibration table.
"""

import structlog
import typer
from datetime import datetime
from rich.console import Console
from rich.table import Table

from fin_prediction.backtest.config import BacktestConfig
from fin_prediction.backtest.models import BacktestResult

logger = structlog.get_logger("fin_prediction")
console = Console()


def backtest_cmd(
    ticker: str = typer.Argument(..., help="Stock ticker symbol (e.g., AAPL)"),
    start: str = typer.Option(..., "--start", help="Backtest start date (YYYY-MM-DD)"),
    end: str = typer.Option(..., "--end", help="Backtest end date (YYYY-MM-DD)"),
    quick: bool = typer.Option(False, "--quick", help="Simple walk-forward (skip CPCV permutations)"),
    folds: int = typer.Option(10, "--folds", help="Number of CPCV groups (N)"),
    purge: int = typer.Option(20, "--purge", help="Purge gap in observations"),
    embargo: int = typer.Option(20, "--embargo", help="Embargo period in observations"),
    save: bool = typer.Option(False, "--save", help="Persist results to database"),
) -> None:
    """Run a backtest with CPCV walk-forward over historical data.

    Displays summary table with Sharpe, MaxDD, Calmar, Win Rate, and Profit Factor.
    Use --quick for fast walk-forward without CPCV permutations.
    """
    try:
        start_date = datetime.strptime(start, "%Y-%m-%d").date()
        end_date = datetime.strptime(end, "%Y-%m-%d").date()

        config = BacktestConfig(
            quick=quick,
            n_groups=folds,
            purge=purge,
            embargo=embargo,
            save=save,
        )

        from fin_prediction.backtest.runner import run_backtest

        result = run_backtest(ticker, start_date, end_date, config)

        _display_summary(result)
        _display_per_window(result)
        _display_calibration(result.calibration)

        if save:
            console.print("[green]Results saved to database.[/green]")

    except Exception as e:
        logger.error("backtest_command_failed", ticker=ticker, error=str(e))
        console.print(f"[red]Backtest failed: {e}[/red]")
        raise typer.Exit(code=1) from e


def _display_summary(result: BacktestResult) -> None:
    table = Table(title=f"Backtest Results — {result.ticker} ({result.start_date} to {result.end_date})")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")

    mode = "Quick walk-forward" if result.config.get("quick") else "CPCV"
    summary = result.summary

    table.add_row("Number of Folds", str(len(result.fold_results)))
    table.add_row("Total Cycles", str(result.total_cycles))
    table.add_row("Sharpe Ratio", f"{summary.get('sharpe_ratio', 0):.3f}")
    table.add_row("Max Drawdown", f"{summary.get('max_drawdown', 0):.2%}")
    table.add_row("Calmar Ratio", f"{summary.get('calmar_ratio', 0):.3f}")
    table.add_row("Win Rate", f"{summary.get('win_rate', 0):.1%}")
    table.add_row("Profit Factor", f"{summary.get('profit_factor', 0):.3f}")
    table.add_row("Mode", mode)

    console.print()
    console.print(table)


def _display_calibration(calibration: dict) -> None:
    table = Table(title="Calibration Validation")
    table.add_column("Confidence Bin")
    table.add_column("Count", justify="right")
    table.add_column("Avg Confidence", justify="right")
    table.add_column("Accuracy", justify="right")
    table.add_column("Error", justify="right")

    for bin_entry in calibration.get("per_bin", []):
        table.add_row(
            bin_entry["bin"],
            str(bin_entry["count"]),
            f"{bin_entry.get('confidence', 0):.3f}",
            f"{bin_entry.get('accuracy', 0):.3f}",
            f"{bin_entry.get('error', 0):.3f}",
        )

    table.add_section()
    table.add_row("ECE", "", "", "", f"{calibration.get('ece', 0):.3f}")

    console.print()
    console.print(table)


def _display_per_window(result: BacktestResult) -> None:
    table = Table(title="Per-Window Breakdown")
    table.add_column("Fold")
    table.add_column("Test Range")
    table.add_column("Sharpe", justify="right")
    table.add_column("MaxDD", justify="right")
    table.add_column("Calmar", justify="right")
    table.add_column("WinRate", justify="right")
    table.add_column("Profit Factor", justify="right")

    for fold in result.fold_results:
        test_range = f"{fold.test_start} - {fold.test_end}" if fold.test_start else "N/A"
        m = fold.metrics
        table.add_row(
            str(fold.fold_index),
            test_range,
            f"{m.get('sharpe_ratio', 0):.3f}",
            f"{m.get('max_drawdown', 0):.2%}",
            f"{m.get('calmar_ratio', 0):.3f}",
            f"{m.get('win_rate', 0):.1%}",
            f"{m.get('profit_factor', 0):.3f}",
        )

    console.print()
    console.print(table)

