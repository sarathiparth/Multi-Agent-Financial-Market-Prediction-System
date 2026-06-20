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
from pydantic import BaseModel, field_validator

logger = structlog.get_logger("fin_prediction")

# Providers supported by langchain's init_chat_model.  This list is the
# gate that makes ModelConfig fail fast on a typo or unsupported provider.
SUPPORTED_PROVIDERS = frozenset({
    "ollama",
    "openai",
    "anthropic",
    "azure_openai",
    "google_vertexai",
    "google_genai",
    "mistralai",
    "groq",
    "cohere",
    "fireworks",
    "together",
    "ai21",
    "bedrock",
    "huggingface",
    "deepseek",
})


def _validate_model_spec(value: str, field_name: str) -> str:
    """Validate a ``provider:model`` string.

    Raises:
        ValueError: If the value is empty, lacks a colon, or uses an
            unsupported provider.
    """
    if not value or not isinstance(value, str):
        raise ValueError(f"{field_name} must be a non-empty string")
    if ":" not in value:
        raise ValueError(
            f"{field_name} must be in 'provider:model' format, got '{value}'"
        )
    provider, _, _ = value.partition(":")
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(
            f"{field_name} uses unsupported provider '{provider}'. "
            f"Supported providers: {', '.join(sorted(SUPPORTED_PROVIDERS))}"
        )
    return value


class ModelConfig(BaseModel):
    """Configuration for model routing."""

    fast_model: str = "ollama:llama3"
    reasoning_model: str = "ollama:phi3"

    @field_validator("fast_model", "reasoning_model")
    @classmethod
    def _check_model_spec(cls, value: str, info) -> str:
        return _validate_model_spec(value, info.field_name)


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
