"""`fin-prediction run-all` — convenience command that runs the full pipeline.

Orchestrates the complete workflow for one or more tickers:
  1. ingest   — fetch / update OHLCV data from Yahoo Finance
  2. train    — walk-forward validation and model training (optional)
  3. backtest — CPCV walk-forward backtest
  4. predict  — live prediction cycle

Use this command to bootstrap a new ticker or refresh an existing one in a
single invocation.  Each step is run sequentially; a failure in an earlier
step prints a warning but does not abort subsequent ones (unless --strict is
passed).
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import structlog
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

logger = structlog.get_logger("fin_prediction")
console = Console()

# ---------------------------------------------------------------------------
# Step runner
# ---------------------------------------------------------------------------

_STEP_WIDTH = 50


def _run_step(
    step_name: str,
    args: list[str],
    strict: bool,
) -> tuple[bool, float]:
    """Run a single CLI sub-command and return (success, elapsed_seconds)."""
    console.print(f"\n[bold cyan]▶ {step_name}[/bold cyan]")
    t0 = time.perf_counter()
    try:
        result = subprocess.run(
            [sys.executable, "-m", "fin_prediction"] + args,
            capture_output=False,
            check=False,
        )
        elapsed = time.perf_counter() - t0
        if result.returncode == 0:
            console.print(f"[green]  ✓ {step_name} completed in {elapsed:.1f}s[/green]")
            return True, elapsed
        else:
            msg = f"  ✗ {step_name} exited with code {result.returncode}"
            console.print(f"[red]{msg}[/red]")
            if strict:
                raise typer.Exit(code=result.returncode)
            return False, elapsed
    except KeyboardInterrupt:
        raise
    except typer.Exit:
        raise
    except Exception as exc:  # noqa: BLE001
        elapsed = time.perf_counter() - t0
        console.print(f"[red]  ✗ {step_name} raised: {exc}[/red]")
        if strict:
            raise typer.Exit(code=1) from exc
        return False, elapsed


# ---------------------------------------------------------------------------
# Command
# ---------------------------------------------------------------------------


def run_all_cmd(
    tickers: str = typer.Option(
        None,
        "--tickers",
        "-t",
        help="Comma-separated ticker symbols (default: from config)",
    ),
    start: Optional[str] = typer.Option(
        None,
        "--start",
        help="Backtest start date YYYY-MM-DD (default: 2 years ago)",
    ),
    end: Optional[str] = typer.Option(
        None,
        "--end",
        help="Backtest end date YYYY-MM-DD (default: today)",
    ),
    skip_train: bool = typer.Option(
        False,
        "--skip-train",
        help="Skip the ML training step (faster, uses existing models)",
    ),
    skip_backtest: bool = typer.Option(
        False,
        "--skip-backtest",
        help="Skip the backtest step",
    ),
    skip_predict: bool = typer.Option(
        False,
        "--skip-predict",
        help="Skip the live predict step",
    ),
    backfill: bool = typer.Option(
        False,
        "--backfill",
        help="Force full historical backfill during ingestion",
    ),
    strict: bool = typer.Option(
        False,
        "--strict",
        help="Abort the pipeline on the first step failure (default: warn and continue)",
    ),
    config: Optional[str] = typer.Option(
        None,
        "--config",
        "-c",
        help="Path to configuration directory",
    ),
) -> None:
    """Run the full pipeline: ingest → train → backtest → predict.

    Executes each stage sequentially for every requested ticker and
    summarises the results in a Rich table.  By default, a step failure
    prints a warning and continues to the next ticker/step; pass --strict
    to abort on first error.

    Examples
    --------
    # Full pipeline for AAPL with default date range
    fin-prediction run-all --tickers AAPL

    # Multiple tickers, skip training, strict mode
    fin-prediction run-all --tickers AAPL,MSFT,NVDA --skip-train --strict

    # Force backfill + specify backtest window
    fin-prediction run-all --tickers AAPL --backfill --start 2020-01-01 --end 2024-12-31
    """
    from fin_prediction.config.settings import Settings

    # Resolve ticker list
    if tickers:
        ticker_list = [t.strip().upper() for t in tickers.split(",") if t.strip()]
    else:
        settings = Settings.load(config_dir=config)
        ticker_list = settings.tickers

    console.print(
        Panel(
            f"[bold]Full Pipeline Run[/bold]\n"
            f"Tickers : {', '.join(ticker_list)}\n"
            f"Train   : {'skip' if skip_train else 'enabled'}\n"
            f"Backtest: {'skip' if skip_backtest else 'enabled'}\n"
            f"Predict : {'skip' if skip_predict else 'enabled'}\n"
            f"Strict  : {strict}",
            title="fin-prediction run-all",
            style="bold blue",
        )
    )

    # Summary accumulator: ticker → {step: (ok, elapsed)}
    summary: dict[str, dict[str, tuple[bool, float]]] = {}
    pipeline_start = time.perf_counter()

    for ticker in ticker_list:
        console.rule(f"[bold yellow]{ticker}[/bold yellow]")
        summary[ticker] = {}

        # ── 1. Ingest ──────────────────────────────────────────────────────
        ingest_args = ["ingest", "--tickers", ticker]
        if backfill:
            ingest_args.append("--backfill")
        if config:
            ingest_args += ["--config", config]
        ok, elapsed = _run_step(f"Ingest {ticker}", ingest_args, strict)
        summary[ticker]["ingest"] = (ok, elapsed)

        # ── 2. Train ───────────────────────────────────────────────────────
        if not skip_train:
            train_args = ["train", ticker, "--save"]
            ok, elapsed = _run_step(f"Train {ticker}", train_args, strict)
            summary[ticker]["train"] = (ok, elapsed)

        # ── 3. Backtest ────────────────────────────────────────────────────
        if not skip_backtest:
            backtest_args = ["backtest", ticker]
            if start:
                backtest_args += ["--start", start]
            if end:
                backtest_args += ["--end", end]
            ok, elapsed = _run_step(f"Backtest {ticker}", backtest_args, strict)
            summary[ticker]["backtest"] = (ok, elapsed)

        # ── 4. Predict ─────────────────────────────────────────────────────
        if not skip_predict:
            predict_args = ["predict", ticker]
            ok, elapsed = _run_step(f"Predict {ticker}", predict_args, strict)
            summary[ticker]["predict"] = (ok, elapsed)

    # ── Final summary table ────────────────────────────────────────────────
    total_elapsed = time.perf_counter() - pipeline_start
    console.rule("[bold]Pipeline Complete[/bold]")

    steps = ["ingest"]
    if not skip_train:
        steps.append("train")
    if not skip_backtest:
        steps.append("backtest")
    if not skip_predict:
        steps.append("predict")

    table = Table(title="Run-All Summary", show_lines=True)
    table.add_column("Ticker", style="cyan", no_wrap=True)
    for step in steps:
        table.add_column(step.capitalize(), justify="center")
    table.add_column("Total (s)", justify="right")

    for ticker, step_results in summary.items():
        row_cells: list[str] = [ticker]
        ticker_total = 0.0
        for step in steps:
            if step in step_results:
                ok, elapsed = step_results[step]
                ticker_total += elapsed
                row_cells.append(
                    f"[green]✓ {elapsed:.1f}s[/green]"
                    if ok
                    else f"[red]✗ {elapsed:.1f}s[/red]"
                )
            else:
                row_cells.append("[dim]skip[/dim]")
        row_cells.append(f"{ticker_total:.1f}")
        table.add_row(*row_cells)

    console.print(table)
    console.print(
        f"\n[bold]Total wall-clock time:[/bold] {total_elapsed:.1f}s "
        f"across {len(ticker_list)} ticker(s)."
    )

    # Exit non-zero if any step failed
    any_failed = any(
        not ok
        for step_results in summary.values()
        for ok, _ in step_results.values()
    )
    if any_failed and not strict:
        # Already warned per step; emit summary warning
        console.print("[yellow]⚠ Some steps failed — see above for details.[/yellow]")
        raise typer.Exit(code=1)
