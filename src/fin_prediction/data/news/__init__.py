"""News data package — Article model and NewsAPI client."""

from fin_prediction.data.news.client import NewsApiClient, NewsApiError
from fin_prediction.data.news.models import Article

__all__ = ["Article", "NewsApiClient", "NewsApiError"]
