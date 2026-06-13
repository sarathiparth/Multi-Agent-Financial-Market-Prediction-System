"""Agent registry — auto-discovered by the fan-out node (D-15).

Downstream phases (3, 4) call register_agent() to make their
agents available to prediction cycles without modifying graph code.
"""

from collections.abc import Callable

_AGENT_REGISTRY: dict[str, Callable] = {}


def register_agent(agent_id: str, node_fn: Callable) -> None:
    """Register an agent for inclusion in prediction cycles.

    Args:
        agent_id: Unique identifier (e.g., "technical_analyst").
        node_fn: Callable matching LangGraph node signature.
    """
    _AGENT_REGISTRY[agent_id] = node_fn


def get_registered_agents() -> dict[str, Callable]:
    """Return all registered agents for the fan-out node."""
    return dict(_AGENT_REGISTRY)


def clear_agents() -> None:
    """Clear all registered agents (for testing).

    Call between test runs to ensure isolation.
    """
    _AGENT_REGISTRY.clear()
