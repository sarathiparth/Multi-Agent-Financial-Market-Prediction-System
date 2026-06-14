"""Wave 0 tests for the sentiment analyst agent (SENT-01..SENT-04).

Covers:
- NewsAPI client and Article model (Plan 04-01)
- FinBERT classification and aggregate scoring (Plan 04-03)
- Agent registration and source attribution (Plan 04-04)
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from fin_prediction.data.news import Article, NewsApiClient, NewsApiError
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import clear_agents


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


class TestSentimentAnalyst:
    """Plan 04-02..04-04: Sentiment analyst agent."""

    def setup_method(self):
        """Reset agent registry before each test."""
        clear_agents()
