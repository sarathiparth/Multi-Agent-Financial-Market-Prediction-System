"""Model routing for prediction cycles (ORCH-05).

ModelRouter initializes and serves LLM instances based on YAML
configuration. Downstream agents call get_fast_model() for
deterministic tasks and get_reasoning_model() for complex analysis.

Uses langchain.chat_models.init_chat_model() -- NOT the
deprecated LLMRouterChain.
"""

import structlog
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel

logger = structlog.get_logger("fin_prediction")


class ModelConfig(BaseModel):
    """Configuration for model routing."""

    fast_model: str = "ollama:llama3"
    reasoning_model: str = "ollama:phi3"


class ModelRouter:
    """Routes tasks to configured LLM models based on complexity.

    Initializes models lazily on first access so that a misconfigured
    or unavailable reasoning model does not prevent fast-model-only
    callers (such as the sentiment agent) from working. Models are
    cached for the lifetime of the router once initialized.

    Usage:
        config = ModelConfig(fast_model="ollama:llama3", reasoning_model="ollama:phi3")
        router = ModelRouter(config)
        fast_llm = router.get_fast_model()
        result = fast_llm.invoke("Summarize this data")
    """

    def __init__(self, config: ModelConfig) -> None:
        self._config = config
        self._fast_model: BaseChatModel | None = None
        self._reasoning_model: BaseChatModel | None = None
        log = logger.bind(
            fast_model=config.fast_model,
            reasoning_model=config.reasoning_model,
        )
        log.info("model_router_initialized")

    def get_fast_model(self) -> BaseChatModel:
        """Return model for fast/deterministic tasks."""
        if self._fast_model is None:
            self._fast_model = init_chat_model(self._config.fast_model)
        return self._fast_model

    def get_reasoning_model(self) -> BaseChatModel:
        """Return model for deep reasoning tasks."""
        if self._reasoning_model is None:
            self._reasoning_model = init_chat_model(self._config.reasoning_model)
        return self._reasoning_model
