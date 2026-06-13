"""`fin-prediction quality-report` subcommand implementation.

Displays data coverage statistics per ticker: coverage %, gap count
by type, date ranges, and available_at freshness for point-in-time
integrity verification (D-06, D-18).
"""

import asyncio
from datetime import date, datetime

import structlog
import typer
from rich.console import Console
from rich.style import Style
from rich.table import Table

from fin_prediction.config.settings import Settings
from fin_prediction.data.storage.engine import close_engine, init_engine, session_factory
from fin_prediction.data.storage.repository import count_gaps, get_ticker_coverage
from fin_prediction.logging.config import configure_logging

logger = structlog.get_logger("fin_prediction")
console = Console()


async def _generate_quality_report(
    settings: Settings,
    tickers: list[str],
) -> list[dict]:
    """Query database and build report data for each ticker."""
    await init_engine(settings)
    results = []
    try:
        async with session_factory() as session:
            for ticker in tickers:
                coverage = await get_ticker_coverage(session, ticker)
                total = coverage.get("total_days", 0)
                present = coverage.get("present_days", 0)
                pct = round(present / max(total, 1) * 100, 1)
                gap_breakdown = coverage.get("gap_breakdown", {})
                first = coverage.get("first_date")
                last = coverage.get("last_date")
                avail_min = coverage.get("available_at_min")
                avail_max = coverage.get("available_at_max")
                results.append({
                    "ticker": ticker,
                    "total_days": total,
                    "present_days": present,
                    "coverage_pct": pct,
                    "gap_count": coverage.get("gap_count", 0),
                    "gap_breakdown": gap_breakdown,
                    "first_date": str(first) if first else "-",
                    "last_date": str(last) if last else "-",
                    "available_at_min": str(avail_min) if avail_min else "-",
                    "available_at_max": str(avail_max) if avail_max else "-",
                })
    finally:
        await close_engine()
    return results


def _coverage_style(pct: float) -> str:
    if pct >= 90:
        return "green"
    if pct >= 50:
        return "yellow"
    return "red"


def quality_report_cmd(
    tickers: str = typer.Option(
        None,
        "--tickers",
        "-t",
        help="Comma-separated tickers (default: all from config)",
    ),
    config_path: str = typer.Option(
        "config/default.yaml",
        "--config",
        "-c",
        help="Path to config file",
    ),
) -> None:
    """Show data quality report per ticker: coverage %, gaps, date ranges, availability."""
    configure_logging("INFO", json_output=False)
    settings = Settings.load(config_path)

    ticker_list: list[str] = (
        [t.strip() for t in tickers.split(",") if t.strip()]
        if tickers
        else settings.tickers
    )

    report_data = asyncio.run(_generate_quality_report(settings, ticker_list))

    table = Table(title="Data Quality Report", title_style="bold cyan")
    table.add_column("Ticker", style="cyan", no_wrap=True)
    table.add_column("Coverage %", justify="right")
    table.add_column("Present", justify="right")
    table.add_column("Gaps", justify="right")
    table.add_column("First Date")
    table.add_column("Last Date")
    table.add_column("Available At")

    any_zero_coverage = False
    for row in report_data:
        pct = row["coverage_pct"]
        style_name = _coverage_style(pct)
        coverage_str = f"[{style_name}]{pct}%[/]"
        avail_range = (
            f"{row['available_at_min']} .. {row['available_at_max']}"
            if row["available_at_min"] != "-"
            else "-"
        )
        table.add_row(
            row["ticker"],
            coverage_str,
            str(row["present_days"]),
            str(row["gap_count"]),
            row["first_date"],
            row["last_date"],
            avail_range,
        )
        if pct == 0:
            any_zero_coverage = True

    console.print(table)

    if any_zero_coverage:
        raise typer.Exit(code=1)
