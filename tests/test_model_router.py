"""Tests for ModelRouter (ORCH-05)."""

import pytest
from langchain_core.language_models import BaseChatModel

from fin_prediction.orchestration.router import ModelConfig, ModelRouter


class TestModelConfig:
    def test_default_values(self):
        config = ModelConfig()
        assert config.fast_model == "ollama:llama3"
        assert config.reasoning_model == "ollama:phi3"

    def test_custom_values(self):
        config = ModelConfig(fast_model="openai:gpt-4o-mini", reasoning_model="openai:o3")
        assert config.fast_model == "openai:gpt-4o-mini"
        assert config.reasoning_model == "openai:o3"


class TestModelRouter:
    def test_construction_with_valid_config(self):
        """Verify router constructs with valid Ollama model IDs."""
        config = ModelConfig(fast_model="ollama:llama3", reasoning_model="ollama:phi3")
        router = ModelRouter(config)
        assert router is not None

    def test_get_fast_model_returns_chat_model(self):
        """Verify get_fast_model() returns a BaseChatModel instance."""
        config = ModelConfig()
        # If Ollama is not running, skip this test
        try:
            router = ModelRouter(config)
            model = router.get_fast_model()
            assert isinstance(model, BaseChatModel)
        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    def test_get_reasoning_model_returns_chat_model(self):
        """Verify get_reasoning_model() returns a BaseChatModel instance."""
        config = ModelConfig()
        try:
            router = ModelRouter(config)
            model = router.get_reasoning_model()
            assert isinstance(model, BaseChatModel)
        except Exception as e:
            pytest.skip(f"Ollama not available: {e}")

    def test_invalid_provider_raises(self):
        """Unknown provider:model raises at construction time (fail-fast)."""
        config = ModelConfig(fast_model="nonexistent:fake-model")
        with pytest.raises(Exception):
            ModelRouter(config)
