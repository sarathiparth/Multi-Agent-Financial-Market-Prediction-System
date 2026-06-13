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

    Initializes both models at construction time so that failures
    are detected early (fail fast). Models are cached for the
    lifetime of the router.

    Usage:
        config = ModelConfig(fast_model="ollama:llama3", reasoning_model="ollama:phi3")
        router = ModelRouter(config)
        fast_llm = router.get_fast_model()
        result = fast_llm.invoke("Summarize this data")
    """

    def __init__(self, config: ModelConfig) -> None:
        self._config = config
        log = logger.bind(
            fast_model=config.fast_model,
            reasoning_model=config.reasoning_model,
        )

        log.info("model_router_initializing")
        self._fast_model = init_chat_model(config.fast_model)
        self._reasoning_model = init_chat_model(config.reasoning_model)
        log.info("model_router_initialized")

    def get_fast_model(self) -> BaseChatModel:
        """Return model for fast/deterministic tasks."""
        return self._fast_model

    def get_reasoning_model(self) -> BaseChatModel:
        """Return model for deep reasoning tasks."""
        return self._reasoning_model
