"""Parallel agent analysis node — dynamic fan-out via Send API (D-05).

route_to_agents() is a LangGraph conditional edge function that creates
one Send per registered agent. All Sends execute in a single superstep.
"""

import structlog
from langgraph.types import Send

from fin_prediction.orchestration.registry import get_registered_agents

logger = structlog.get_logger("fin_prediction")


def route_to_agents(state) -> list[Send]:
    """Conditional edge: create one Send per registered agent.

    Each Send carries only the fields the agent needs (ticker + agent_id).
    When no agents are registered, sends to aggregate with empty reports
    so the graph edge chain doesn't break.

    Args:
        state: PredictionBlackboard instance with at least ticker field.

    Returns:
        list[Send]: One Send per registered agent, or a single Send
                    to aggregate with empty reports when registry is empty.
    """
    agents = get_registered_agents()
    if not agents:
        logger.info("no_agents_registered", ticker=state.ticker)
        # Pass full state (as dict) so aggregate can reconstruct PredictionBlackboard
        return [Send("aggregate", state.model_dump() | {"agent_reports": []})]

    as_of_date = getattr(state, "as_of_date", None)
    return [
        Send("run_agent", {"ticker": state.ticker, "agent_id": agent_id, "as_of_date": as_of_date})
        for agent_id in agents
    ]


def run_agent(state: dict) -> dict:
    """Execute a single agent's analysis (invoked via Send).

    Each Send receives its own state copy with ticker and agent_id.
    The agent function is looked up from the registry and called
    with the ticker string. Its AgentReport is returned wrapped in
    a list so the operator.add reducer appends it to the blackboard.

    Args:
        state: Partial dict with ticker and agent_id (from Send payload).

    Returns:
        dict: {"agent_reports": [AgentReport]} for the add reducer.

    Raises:
        Exception: Propagates agent failures per D-06 abort semantics.
    """
    agents = get_registered_agents()
    agent_id = state["agent_id"]
    agent_fn = agents[agent_id]
    ticker = state["ticker"]
    as_of_date = state.get("as_of_date")

    log = logger.bind(agent_id=agent_id, ticker=ticker)
    log.info("agent_execution_start")

    try:
        if as_of_date is not None:
            report = agent_fn(ticker, as_of_date=as_of_date)
        else:
            report = agent_fn(ticker)
        log.info("agent_execution_complete")
        return {"agent_reports": [report]}
    except TypeError:
        log.warning("agent_does_not_accept_as_of_date", agent_id=agent_id)
        report = agent_fn(ticker)
        return {"agent_reports": [report]}
    except Exception:
        log.error("agent_execution_failed")
        raise  # D-06: abort on failure


def _get_report_count(state) -> int:
    """Safely extract agent_reports count from dict or Pydantic model."""
    if isinstance(state, dict):
        return len(state.get("agent_reports", []))
    return len(state.agent_reports)


def aggregate_agent_results(state) -> dict:
    """Fan-in: aggregate all parallel agent results.

    LangGraph waits for all Send branches to finish before
    executing the next node in the edge chain. This node simply
    logs the count of reports collected — actual aggregation
    is handled by the operator.add reducer on agent_reports.

    When receiving a dict (empty-registry Send path), reconstructs a
    PredictionBlackboard so downstream nodes get the typed model.

    Args:
        state: PredictionBlackboard or dict with agent_reports.

    Returns:
        dict with state fields for downstream compatibility.
    """
    logger.info("aggregate_agent_results", report_count=_get_report_count(state))

    if isinstance(state, dict):
        # Empty-registry path: Send delivered a dict instead of Pydantic model.
        # Reconstruct PredictionBlackboard so downstream nodes get typed state.
        from fin_prediction.orchestration.blackboard import PredictionBlackboard

        if "ticker" not in state:
            state["ticker"] = ""
        return PredictionBlackboard(**state).model_dump()

    return {}
