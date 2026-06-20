"""Structured logging configuration using structlog.

Provides configure_logging() for application-wide setup and
get_logger() for module-level logger access.
"""

from collections.abc import Callable
from typing import Any

import sys

import structlog

__all__ = ["configure_logging", "get_logger"]

# Set of key names whose values should be redacted from log output.
_REDACTED_KEYS = frozenset({"password", "secret", "key", "token"})


def _redact_event_processor(
    _logger: structlog.typing.FilteringBoundLogger,
    _method_name: str,
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    """Redact sensitive values from log event dictionaries.

    Scans all keys in the event dict and replaces the value with
    '[REDACTED]' for any key whose lowercased name matches a
    redacted key pattern (password, secret, key, token).
    """
    for key in event_dict:
        if isinstance(key, str) and key.lower() in _REDACTED_KEYS:
            event_dict[key] = "[REDACTED]"
    return event_dict


def configure_logging(level: str = "INFO", json_output: bool = True) -> None:
    """Configure structlog for the application.

    Sets up the processor pipeline including context variable merging,
    log level injection, ISO timestamps, sensitive data redaction,
    and either JSON or console rendering.

    Args:
        level: Minimum log level (e.g., 'DEBUG', 'INFO', 'WARNING').
        json_output: If True, use JSONRenderer. If False, use
                     ConsoleRenderer for colorful terminal output.
    """
    shared_processors: list[Callable[..., Any]] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        _redact_event_processor,
    ]

    if json_output:
        renderer: Any = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    structlog.configure_once(
        processors=[
            *shared_processors,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level.upper()),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger() -> structlog.typing.FilteringBoundLogger:
    """Get the application's structured logger.

    Returns a structlog logger bound to the 'fin_prediction' namespace.
    """
    return structlog.get_logger("fin_prediction")
