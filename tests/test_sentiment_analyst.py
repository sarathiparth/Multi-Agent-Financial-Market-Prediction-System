"""Wave 0 tests for the sentiment analyst agent (SENT-01..SENT-04).

Covers:
- NewsAPI client and Article model (Plan 04-01)
- FinBERT classification and aggregate scoring (Plan 04-03)
- Agent registration and source attribution (Plan 04-04)
"""

import importlib
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from fin_prediction.data.news import Article, NewsApiClient, NewsApiError
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import clear_agents

# Load the sentiment analyst module so tests can access it via sys.modules.
# The agents package shadows the submodule name with the registered function,
# so direct imports resolve to the callable instead of the module object.
importlib.import_module("fin_prediction.agents.sentiment_analyst")


class TestNewsClient:
    """Plan 04-01: NewsAPI client and Article model."""

    def test_article_model(self):
        """Article validates fields and exposes classification_text."""
        article = Article(
            title="Apple Reports Record Revenue",
            description="Q2 earnings beat expectations.",
            url="https://example.com/apple-revenue",
            published_at=datetime.now(timezone.utc),
            source="Bloomberg",
        )
        assert article.title == "Apple Reports Record Revenue"
        assert article.classification_text == "Apple Reports Record Revenue Q2 earnings beat expectations."
        assert "https://example.com/apple-revenue" in str(article.url)

    @pytest.mark.asyncio
    async def test_fetch_news(self, newsapi_client, mocked_articles):
        """fetch_articles returns validated Article instances from a mocked response."""
        raw_articles = [
            {
                "title": a.title,
                "description": a.description,
                "url": str(a.url),
                "publishedAt": a.published_at.isoformat(),
                "source": {"name": a.source},
            }
            for a in mocked_articles
        ]
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "status": "ok",
            "totalResults": len(raw_articles),
            "articles": raw_articles,
        }

        with patch.object(newsapi_client._client, "get", new=AsyncMock(return_value=mock_response)):
            articles = await newsapi_client.fetch_articles("AAPL")

        assert len(articles) == len(mocked_articles)
        assert all(isinstance(a, Article) for a in articles)
        assert articles[0].title == mocked_articles[0].title
        assert articles[1].source == mocked_articles[1].source

    @pytest.mark.asyncio
    async def test_api_error_handling(self, newsapi_client):
        """fetch_articles raises NewsApiError on a non-2xx response."""
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = "Unauthorized"

        with patch.object(newsapi_client._client, "get", new=AsyncMock(return_value=mock_response)):
            with pytest.raises(NewsApiError):
                await newsapi_client.fetch_articles("AAPL")

    @pytest.mark.asyncio
    async def test_status_error_handling(self, newsapi_client):
        """fetch_articles raises NewsApiError when NewsAPI returns status=error."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "status": "error",
            "code": "apiKeyInvalid",
            "message": "Invalid API key",
        }

        with patch.object(newsapi_client._client, "get", new=AsyncMock(return_value=mock_response)):
            with pytest.raises(NewsApiError):
                await newsapi_client.fetch_articles("AAPL")


class TestFinBERT:
    """Plan 04-03: FinBERT local classifier integration."""

    def test_classify_article_positive(self, finbert_pipeline, mocked_articles, monkeypatch):
        """_classify_article maps the stubbed positive label to bullish."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        monkeypatch.setattr(sa_module, "_get_finbert", lambda: finbert_pipeline)
        article = mocked_articles[0]
        direction, score = sa_module._classify_article(article)
        assert direction == "bullish"
        assert score == 0.9

    def test_classify_article_negative(self, mocked_articles, monkeypatch):
        """_classify_article maps a negative FinBERT label to bearish."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        def _negative_pipeline(text: str) -> list[dict]:
            return [{"label": "negative", "score": 0.75}]

        monkeypatch.setattr(sa_module, "_get_finbert", lambda: _negative_pipeline)
        article = mocked_articles[0]
        direction, score = sa_module._classify_article(article)
        assert direction == "bearish"
        assert score == 0.75

    def test_classify_article_neutral(self, mocked_articles, monkeypatch):
        """_classify_article maps a neutral FinBERT label to neutral."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        def _neutral_pipeline(text: str) -> list[dict]:
            return [{"label": "neutral", "score": 0.8}]

        monkeypatch.setattr(sa_module, "_get_finbert", lambda: _neutral_pipeline)
        article = mocked_articles[0]
        direction, score = sa_module._classify_article(article)
        assert direction == "neutral"
        assert score == 0.8

    def test_get_finbert_caches_pipeline(self, monkeypatch):
        """Calling _get_finbert twice returns the same pipeline object."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        monkeypatch.setattr(sa_module, "_finbert", None)
        fake_pipeline = object()
        monkeypatch.setattr(sa_module, "pipeline", lambda *args, **kwargs: fake_pipeline)

        first = sa_module._get_finbert()
        second = sa_module._get_finbert()
        assert first is second
        assert first is fake_pipeline

    def test_primary_classifier_is_finbert(self):
        """The agent module contains no direct imports of commercial LLM providers."""
        import ast
        import inspect
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        source = inspect.getsource(sa_module)
        tree = ast.parse(source)
        banned = {"openai", "langchain", "anthropic"}
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in banned:
                        found.add(root)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root = node.module.split(".")[0]
                    if root in banned:
                        found.add(root)
        assert not found, f"Banned LLM imports found: {found}"


class TestSentimentAnalyst:
    """Plan 04-02..04-04: Sentiment analyst agent."""

    def setup_method(self):
        """Reset agent registry before each test."""
        clear_agents()

    def test_agent_registered(self, finbert_pipeline, mocked_articles, monkeypatch):
        """Importing/reloading sentiment_analyst registers it and returns a valid report."""
        import importlib
        import sys

        import fin_prediction.data.news.client as client_module
        from fin_prediction.orchestration.registry import get_registered_agents

        monkeypatch.setenv("NEWSAPI_KEY", "test-key")

        async def _fake_fetch(_self, _ticker: str) -> list[Article]:
            return list(mocked_articles)

        monkeypatch.setattr(client_module.NewsApiClient, "fetch_articles", _fake_fetch)

        module = sys.modules["fin_prediction.agents.sentiment_analyst"]
        importlib.reload(module)

        # Stub FinBERT so the test runs without downloading the model.
        monkeypatch.setattr(module, "_get_finbert", lambda: finbert_pipeline)

        agents = get_registered_agents()
        assert "sentiment_analyst" in agents

        report = agents["sentiment_analyst"]("AAPL")
        assert isinstance(report, AgentReport)
        assert report.agent_id == "sentiment_analyst"
        assert report.direction == "bullish"
        assert report.confidence == 0.9
        assert f"{len(mocked_articles)} articles" in report.reasoning

    def test_asyncio_run_bridge(self, finbert_pipeline, mocked_articles, monkeypatch):
        """The sync wrapper runs the async core and returns an AgentReport."""
        import sys

        from fin_prediction.agents.sentiment_analyst import sentiment_analyst
        import fin_prediction.data.news.client as client_module

        monkeypatch.setenv("NEWSAPI_KEY", "test-key")

        async def _fake_fetch(_self, _ticker: str) -> list[Article]:
            return list(mocked_articles)

        monkeypatch.setattr(client_module.NewsApiClient, "fetch_articles", _fake_fetch)
        monkeypatch.setattr(
            sys.modules["fin_prediction.agents.sentiment_analyst"],
            "_get_finbert",
            lambda: finbert_pipeline,
        )

        report = sentiment_analyst("AAPL")
        assert isinstance(report, AgentReport)
        assert report.agent_id == "sentiment_analyst"
        assert report.direction == "bullish"
        assert report.confidence == 0.9

    def test_reasoning_includes_sources(self, finbert_pipeline, mocked_articles, monkeypatch):
        """Every headline and score in the reasoning is paired with its source URL."""
        import re
        import sys

        from fin_prediction.agents.sentiment_analyst import sentiment_analyst
        import fin_prediction.data.news.client as client_module

        monkeypatch.setenv("NEWSAPI_KEY", "test-key")

        async def _fake_fetch(_self, _ticker: str) -> list[Article]:
            return list(mocked_articles)

        monkeypatch.setattr(client_module.NewsApiClient, "fetch_articles", _fake_fetch)
        monkeypatch.setattr(
            sys.modules["fin_prediction.agents.sentiment_analyst"],
            "_get_finbert",
            lambda: finbert_pipeline,
        )

        report = sentiment_analyst("AAPL")
        assert isinstance(report, AgentReport)

        expected_urls = {str(article.url) for article in mocked_articles}
        found_urls = set(re.findall(r"\[Source: (https?://[^\]]+)\]", report.reasoning))
        assert found_urls == expected_urls

        for article in mocked_articles:
            assert article.title in report.reasoning

        assert f"{len(mocked_articles)} articles" in report.reasoning
        assert "aggregate direction" in report.reasoning
        assert "confidence" in report.reasoning

    def test_aggregate_report(self, mocked_articles):
        """_aggregate returns correct direction, average confidence, and source-attributed reasoning."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]
        ScoredArticle = sa_module.ScoredArticle

        # Two bullish + one bearish → plurality bullish
        scored = [
            ScoredArticle(mocked_articles[0], "bullish", 0.9),
            ScoredArticle(mocked_articles[1], "bearish", 0.75),
            ScoredArticle(mocked_articles[2], "bullish", 0.85),
        ]
        direction, confidence, reasoning = sa_module._aggregate("MSFT", scored)

        assert direction == "bullish"
        assert confidence == pytest.approx((0.9 + 0.75 + 0.85) / 3)

        # Reasoning format checks
        assert "MSFT" in reasoning
        assert "3 articles" in reasoning
        assert "aggregate direction bullish" in reasoning
        assert "confidence" in reasoning
        for s in scored:
            assert s.article.title in reasoning
            assert f"[Source: {s.article.url}]" in reasoning

    def test_aggregate_report_ties_resolve_neutral(self):
        """_aggregate resolves tied plurality to neutral."""
        import sys
        from datetime import datetime, timezone

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]
        ScoredArticle = sa_module.ScoredArticle

        art = lambda t: Article(
            title=t, url="https://example.com/a",
            published_at=datetime.now(timezone.utc), source="Test"
        )
        scored = [
            ScoredArticle(art("Bullish A"), "bullish", 0.6),
            ScoredArticle(art("Bearish B"), "bearish", 0.7),
        ]
        direction, confidence, reasoning = sa_module._aggregate("EQTL", scored)
        assert direction == "neutral"
        assert confidence == pytest.approx(0.65)
        assert "EQTL" in reasoning

    def test_aggregate_report_empty_articles(self):
        """_aggregate returns neutral/0.0 for empty articles list."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]
        direction, confidence, reasoning = sa_module._aggregate("EMPTY", [])
        assert direction == "neutral"
        assert confidence == 0.0
        assert "No articles available" in reasoning


class TestSentimentCycle:
    """Plan 04-06: Full-cycle integration test with all external calls mocked."""

    def setup_method(self):
        """Reset agent registry before each test."""
        clear_agents()

    def test_full_cycle(self, mixed_finbert_pipeline, mocked_articles, monkeypatch):
        """A complete sentiment_analyst call returns a source-attributed AgentReport."""
        import re
        import sys

        import fin_prediction.data.news.client as client_module

        monkeypatch.setenv("NEWSAPI_KEY", "test-key")

        async def _fake_fetch(_self, _ticker: str) -> list[Article]:
            return list(mocked_articles)

        monkeypatch.setattr(
            client_module.NewsApiClient, "fetch_articles", _fake_fetch
        )

        module = sys.modules["fin_prediction.agents.sentiment_analyst"]
        importlib.reload(module)
        monkeypatch.setattr(module, "_get_finbert", lambda: mixed_finbert_pipeline)

        from fin_prediction.agents.sentiment_analyst import sentiment_analyst

        report = sentiment_analyst("AAPL")

        assert isinstance(report, AgentReport)
        assert report.agent_id == "sentiment_analyst"
        assert report.direction in {"bullish", "bearish", "neutral"}
        assert 0.0 <= report.confidence <= 1.0
        assert f"{len(mocked_articles)} articles" in report.reasoning

        for article in mocked_articles:
            assert article.title in report.reasoning

        expected_urls = {str(article.url) for article in mocked_articles}
        found_urls = set(re.findall(r"\[Source: (https?://[^\]]+)\]", report.reasoning))
        assert found_urls == expected_urls


class FakeRouter:
    """Fake ModelRouter for unit testing the LLM fallback path."""

    def __init__(self, response: str = "positive (0.85)", raise_on_invoke: bool = False):
        self.response = response
        self.raise_on_invoke = raise_on_invoke
        self.invoked = False
        self.last_prompt: str | None = None

    def get_fast_model(self):
        model = MagicMock()

        def _invoke(prompt: str):
            self.invoked = True
            self.last_prompt = prompt
            if self.raise_on_invoke:
                raise RuntimeError("LLM failure")
            return MagicMock(content=self.response)

        model.invoke = _invoke
        return model


class TestFallback:
    """Plan 04-05: LLM fallback for low-confidence FinBERT classifications."""

    def test_llm_fallback_returns_none_for_missing_router(self):
        """_llm_fallback returns None when no router is available."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]
        assert sa_module._llm_fallback("some text", None) is None

    def test_llm_fallback_triggers_below_threshold(
        self, mocked_articles, monkeypatch
    ):
        """When FinBERT confidence is below 0.4, the LLM fallback is used."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        def _low_conf_pipeline(text: str) -> list[dict]:
            return [{"label": "neutral", "score": 0.3}]

        monkeypatch.setattr(sa_module, "_get_finbert", lambda: _low_conf_pipeline)

        fake_router = FakeRouter("positive (0.85)")
        article = mocked_articles[0]
        direction, confidence = sa_module._classify_article(article, router=fake_router)

        assert direction == "bullish"
        assert confidence == 0.85
        assert fake_router.invoked is True

    def test_llm_fallback_skips_above_threshold(self, mocked_articles, monkeypatch):
        """When FinBERT confidence is 0.4 or above, the LLM is not called."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        def _high_conf_pipeline(text: str) -> list[dict]:
            return [{"label": "neutral", "score": 0.6}]

        monkeypatch.setattr(sa_module, "_get_finbert", lambda: _high_conf_pipeline)

        fake_router = FakeRouter("positive (0.85)")
        article = mocked_articles[0]
        direction, confidence = sa_module._classify_article(article, router=fake_router)

        assert direction == "neutral"
        assert confidence == 0.6
        assert fake_router.invoked is False

    def test_llm_fallback_failure_keeps_finbert(
        self, mocked_articles, monkeypatch
    ):
        """If the LLM fallback raises, the original FinBERT result is kept."""
        import sys

        sa_module = sys.modules["fin_prediction.agents.sentiment_analyst"]

        def _low_conf_pipeline(text: str) -> list[dict]:
            return [{"label": "neutral", "score": 0.3}]

        monkeypatch.setattr(sa_module, "_get_finbert", lambda: _low_conf_pipeline)

        fake_router = FakeRouter(raise_on_invoke=True)
        article = mocked_articles[0]
        direction, confidence = sa_module._classify_article(article, router=fake_router)

        assert direction == "neutral"
        assert confidence == 0.3
