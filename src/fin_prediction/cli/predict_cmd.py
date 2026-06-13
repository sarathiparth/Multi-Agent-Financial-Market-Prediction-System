"""`fin-prediction predict <ticker>` CLI command (D-11).

Invokes the LangGraph prediction cycle and outputs machine-readable
JSON to stdout (D-12). Single ticker per invocation (D-11). No
automated scheduler (D-13) — external cron or scheduler can call
this CLI.
"""

import json
import structlog
import typer

from fin_prediction.orchestration.graph import run_prediction_cycle

logger = structlog.get_logger("fin_prediction")


def predict_cmd(
    ticker: str = typer.Argument(..., help="Stock ticker symbol (e.g., AAPL)"),
    db_path: str = typer.Option("checkpoints.db", "--db-path", help="Checkpoint database path"),
) -> None:
    """Run a full prediction cycle for a ticker.

    Outputs machine-readable JSON to stdout per D-12.
    On success: full PredictionBlackboard as JSON.
    On failure: error JSON with non-zero exit code.
    """
    try:
        blackboard = run_prediction_cycle(ticker=ticker, db_path=db_path)
        # Serialize to JSON (Pydantic model_dump_json handles nested models)
        output = blackboard.model_dump_json(indent=2)
        print(output)

    except Exception as e:
        logger.error("predict_command_failed", ticker=ticker, error=str(e))
        error_output = json.dumps({
            "error": str(e),
            "ticker": ticker,
            "status": "failed",
        })
        print(error_output)
        raise typer.Exit(code=1) from e
