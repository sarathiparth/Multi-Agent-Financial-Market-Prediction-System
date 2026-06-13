"""Typer CLI app definition for fin-prediction.

Defines the main Typer application that provides the CLI interface.
Commands are defined in separate subcommand modules and attached
via the @app.command() decorator pattern.

Per D-26: CLI command (fin-prediction ingest) for triggering ingestion.
"""

import typer

# Import agents package to trigger agent registration side-effects
# (e.g. technical_analyst self-registers via register_agent()).
import fin_prediction.agents  # noqa: F401

app = typer.Typer(
    name="fin-prediction",
    help="Financial market data ingestion and analysis CLI",
    rich_markup_mode="rich",
    pretty_exceptions_show_locals=False,
)


@app.callback()
def callback() -> None:
    """Fin-prediction CLI - market data ingestion and analysis.

    Use 'ingest' to fetch and store OHLCV data.
    Additional subcommands will be added in future phases.
    """
    pass


def _add_commands() -> None:
    """Register subcommand modules with the app.

    Import and attach commands from subcommand modules. This function
    exists to break circular import chains and keep command registration
    explicit.
    """
    from fin_prediction.cli.ingest_cmd import ingest_cmd
    from fin_prediction.cli.quality_cmd import quality_report_cmd
    from fin_prediction.cli.predict_cmd import predict_cmd

    app.command(name="ingest")(ingest_cmd)
    app.command(name="quality-report")(quality_report_cmd)
    app.command(name="predict")(predict_cmd)


# Register commands at module import time
_add_commands()
