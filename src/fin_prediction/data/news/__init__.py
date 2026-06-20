"""News data package — Article model and Finnhub client."""

from fin_prediction.data.news.client import FinnhubClient, FinnhubError
from fin_prediction.data.news.models import Article

__all__ = ["Article", "FinnhubClient", "FinnhubError"]
