"""Output node — marks prediction cycle completion and triggers persistence.

The CLI predict command handles JSON serialization (D-12). This node
logs completion and relays the error state. Actual persistence to
TimescaleDB is added in ORCH-07 (Plan 04).
"""

import structlog

from fin_prediction.orchestration.blackboard import PredictionBlackboard

logger = structlog.get_logger("fin_prediction")


def output_node(state: PredictionBlackboard) -> dict:
    """Final node: log completion and relay error state.

    Args:
        state: Current PredictionBlackboard state.

    Returns:
        Dict with error field relayed for downstream inspection.
    """
    logger.info("output_node", ticker=state.ticker)
    return {"error": state.error}
