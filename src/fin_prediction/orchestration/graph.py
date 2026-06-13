"""Build and compile the prediction cycle state graph.

Provides:
- build_prediction_graph() — constructs the flat StateGraph with all nodes
- run_prediction_cycle() — executes a prediction cycle for a given ticker

Per D-02: single flat graph with nodes in order:
  START → ingest → run_agent → aggregate → ensemble → risk_check → output → END

The parallel fan-out (D-05) is added in Plan 02. For now, run_agent is a
stub that passes through, and aggregate is a no-op placeholder.
"""

import time
import structlog
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from fin_prediction.orchestration.blackboard import PredictionBlackboard
from fin_prediction.orchestration.nodes.ingest import ingest_node
from fin_prediction.orchestration.nodes.ensemble import ensemble_node
from fin_prediction.orchestration.nodes.risk_check import risk_check_node
from fin_prediction.orchestration.nodes.output import output_node

logger = structlog.get_logger("fin_prediction")


def _stub_run_agent(state: PredictionBlackboard) -> dict:
    """Temporary stub for the parallel agent analysis node.

    Plan 02 replaces this with the Send API fan-out (D-05).
    Returns empty agent_reports list so the downstream nodes
    can operate on an empty report set.
    """
    return {"agent_reports": []}


def _stub_aggregate(state: PredictionBlackboard) -> dict:
    """Temporary stub for the agent result aggregation node.

    No-op until Plan 02 adds the fan-out pattern.
    """
    return {}


def build_prediction_graph() -> StateGraph:
    """Build the flat prediction state graph per D-02.

    All 5 phases are registered as named nodes with sequential edges.
    The graph uses PredictionBlackboard as its state schema (D-10).

    Returns:
        An uncompiled StateGraph instance. Caller must compile and
        invoke with a checkpointer for checkpointing support.
    """
    builder = StateGraph(PredictionBlackboard)

    # Register all nodes
    builder.add_node("ingest", ingest_node)
    builder.add_node("run_agent", _stub_run_agent)
    builder.add_node("aggregate", _stub_aggregate)
    builder.add_node("ensemble", ensemble_node)
    builder.add_node("risk_check", risk_check_node)
    builder.add_node("output", output_node)

    # Wire sequential edges per D-02
    builder.add_edge(START, "ingest")
    builder.add_edge("ingest", "run_agent")
    builder.add_edge("run_agent", "aggregate")
    builder.add_edge("aggregate", "ensemble")
    builder.add_edge("ensemble", "risk_check")
    builder.add_edge("risk_check", "output")
    builder.add_edge("output", END)

    return builder


def run_prediction_cycle(ticker: str, db_path: str = "checkpoints.db") -> PredictionBlackboard:
    """Execute a full prediction cycle for the given ticker.

    Builds and compiles the prediction graph with SqliteSaver
    checkpointing (D-03), invokes it, and returns the final
    PredictionBlackboard with cycle results.

    Args:
        ticker: Stock ticker symbol (e.g., "AAPL").
        db_path: Path to SQLite checkpoint database. Use ":memory:"
                 for testing (no persistent checkpoint file).

    Returns:
        PredictionBlackboard with full cycle results.

    Raises:
        Exception: If any node fails (per D-06 abort semantics).
    """
    cycle_id = f"pred-{ticker}-{int(time.time())}"

    try:
        with SqliteSaver.from_conn_string(db_path) as checkpointer:
            builder = build_prediction_graph()
            graph = builder.compile(checkpointer=checkpointer)

            result = graph.invoke(
                PredictionBlackboard(ticker=ticker),
                config={"configurable": {"thread_id": cycle_id}},
            )

        # Convert dict output back to Pydantic (Pitfall 1 fix)
        blackboard = PredictionBlackboard(**result)
        logger.info("prediction_cycle_complete", ticker=ticker, cycle_id=cycle_id)
        return blackboard

    except Exception:
        logger.error("prediction_cycle_failed", ticker=ticker, cycle_id=cycle_id)
        raise
