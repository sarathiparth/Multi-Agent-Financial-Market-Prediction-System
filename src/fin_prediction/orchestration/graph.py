"""Build and compile the prediction cycle state graph.

Provides:
- build_prediction_graph() — constructs the flat StateGraph with all nodes
- run_prediction_cycle() — executes a prediction cycle for a given ticker

Per D-02: single flat graph with nodes in order:
  START → ingest → [run_agent × N] → aggregate → ensemble → risk_check → output → END

The parallel fan-out (D-05) uses LangGraph's Send API. An arbitrary number
of registered agents execute concurrently within a single superstep,
each writing its AgentReport to the blackboard via operator.add reducer.
"""

import asyncio
import time
import structlog
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from fin_prediction.config.settings import Settings
from fin_prediction.data.storage.engine import close_engine, get_session, init_engine
from fin_prediction.orchestration.blackboard import PredictionBlackboard
from fin_prediction.orchestration.nodes.analysis import (
    aggregate_agent_results,
    route_to_agents,
    run_agent,
)
from fin_prediction.orchestration.nodes.ingest import ingest_node
from fin_prediction.orchestration.nodes.ensemble import ensemble_node
from fin_prediction.orchestration.nodes.risk_check import risk_check_node
from fin_prediction.orchestration.nodes.output import output_node

logger = structlog.get_logger("fin_prediction")


def build_prediction_graph() -> StateGraph:
    """Build the flat prediction state graph per D-02.

    Uses conditional_edges with route_to_agents() for the Send API
    fan-out pattern (D-05). All registered agents run in parallel,
    then aggregate_agent_results collects the reports.

    Returns:
        An uncompiled StateGraph instance. Caller must compile and
        invoke with a checkpointer for checkpointing support.
    """
    builder = StateGraph(PredictionBlackboard)

    # Register all nodes
    builder.add_node("ingest", ingest_node)
    builder.add_node("run_agent", run_agent)
    builder.add_node("aggregate", aggregate_agent_results)
    builder.add_node("ensemble", ensemble_node)
    builder.add_node("risk_check", risk_check_node)
    builder.add_node("output", output_node)

    # Wire sequential edges per D-02
    builder.add_edge(START, "ingest")

    # Replace static ingest→run_agent edge with Send API conditional edge
    builder.add_conditional_edges("ingest", route_to_agents, ["run_agent", "aggregate"])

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

    After a successful cycle, the final blackboard state is persisted
    to TimescaleDB for queryable audit trails (ORCH-07). Persistence
    failure is non-fatal — the cycle result is still returned.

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
                PredictionBlackboard(ticker=ticker, cycle_id=cycle_id),
                config={"configurable": {"thread_id": cycle_id}},
            )

        # Convert dict output back to Pydantic (Pitfall 1 fix)
        blackboard = PredictionBlackboard(**result)
        logger.info("prediction_cycle_complete", ticker=ticker, cycle_id=cycle_id, status="completed")

        # Persist to TimescaleDB for audit trail (ORCH-07)
        _persist_cycle(blackboard)

        return blackboard

    except Exception:
        logger.error("prediction_cycle_failed", ticker=ticker, cycle_id=cycle_id, status="failed")
        raise


def _persist_cycle(blackboard: PredictionBlackboard) -> None:
    """Persist a completed prediction cycle to TimescaleDB.

    Runs inside a fresh async context to bridge the gap between
    sync graph execution and async SQLAlchemy. Persistence failure
    is non-fatal — logged as a warning, cycle result is unaffected.

    Args:
        blackboard: Completed PredictionBlackboard to persist.
    """
    try:
        settings = Settings.load()
        asyncio.run(_do_persist(settings, blackboard))
    except Exception as e:
        logger.warning(
            "persist_cycle_skipped",
            ticker=blackboard.ticker,
            cycle_id=blackboard.cycle_id,
            error=str(e),
        )


async def _do_persist(settings: Settings, blackboard: PredictionBlackboard) -> None:
    """Async helper that initializes engine, stores cycle, and closes."""
    from fin_prediction.orchestration.persistence import store_prediction_cycle

    await init_engine(settings)
    try:
        async with get_session() as session:
            snapshot = blackboard.model_dump(mode="json")
            await store_prediction_cycle(
                session,
                ticker=blackboard.ticker,
                cycle_id=blackboard.cycle_id,
                blackboard_snapshot=snapshot,
            )
    finally:
        await close_engine()
