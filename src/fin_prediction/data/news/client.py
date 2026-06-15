"""Async NewsAPI client for financial news articles.

Fetches relevant news for a ticker from NewsAPI's /v2/everything endpoint,
validates each article into the Article model, and surfaces a domain
exception on failures. Never logs the API key.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import structlog

from fin_prediction.data.news.models import Article

logger = structlog.get_logger("fin_prediction")

# Curated financial news source IDs for NewsAPI's `sources` parameter.
# Kept well under the 20-source limit to avoid "sourcesTooMany" errors.
DEFAULT_FINANCIAL_SOURCES: tuple[str, ...] = (
    "bloomberg",
    "business-insider",
    "cnbc",
    "financial-times",
    "fortune",
    "marketwatch",
    "reuters",
    "the-wall-street-journal",
)

MAX_SOURCES = 20


class NewsApiError(Exception):
    """Raised when NewsAPI returns a non-2xx response or status != 'ok'."""


class NewsApiClient:
    """Async client for NewsAPI's /v2/everything endpoint.

    Attributes:
        api_key: NewsAPI API key (read from caller, never logged).
        base_url: NewsAPI base URL.
        page_size: Maximum articles per request.
        timeout: Request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://newsapi.org/v2",
        page_size: int = 10,
        timeout: float = 30.0,
        sources: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        """Initialize the client with an API key and optional overrides.

        Args:
            api_key: NewsAPI API key.
            base_url: NewsAPI base URL. Defaults to https://newsapi.org/v2.
            page_size: Number of articles to fetch per call. Defaults to 10.
            timeout: HTTP request timeout in seconds. Defaults to 30.0.
            sources: Optional source IDs to restrict results. Defaults to a
                     curated financial source list.
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.page_size = page_size
        self.timeout = timeout
        self._client = httpx.AsyncClient(timeout=timeout)

        if sources is None:
            sources = DEFAULT_FINANCIAL_SOURCES
        if len(sources) > MAX_SOURCES:
            logger.warning(
                "newsapi_sources_truncated",
                requested=len(sources),
                max=MAX_SOURCES,
            )
            sources = list(sources)[:MAX_SOURCES]
        self._sources = list(sources)

    def _iso_window(self) -> tuple[str, str]:
        """Return UTC `from` and `to` timestamps for the last 24 hours."""
        to_time = datetime.now(timezone.utc)
        from_time = to_time - timedelta(hours=24)
        return (
            from_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            to_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        )

    def _build_params(self, ticker: str) -> dict[str, Any]:
        """Build query parameters for /v2/everything."""
        from_time, to_time = self._iso_window()
        params: dict[str, Any] = {
            "q": f'"{ticker}" stock',
            "from": from_time,
            "to": to_time,
            "language": "en",
            "sortBy": "relevancy",
            "pageSize": self.page_size,
            "apiKey": self.api_key,
        }
        if self._sources:
            params["sources"] = ",".join(self._sources)
        return params

    async def fetch_articles(self, ticker: str) -> list[Article]:
        """Fetch up to `page_size` relevant articles for the ticker.

        Args:
            ticker: Ticker symbol to search for.

        Returns:
            List of validated Article instances.

        Raises:
            NewsApiError: On HTTP error or NewsAPI status != "ok".
        """
        params = self._build_params(ticker)
        url = f"{self.base_url}/everything"

        log = logger.bind(ticker=ticker, endpoint="/everything")
        log.info("newsapi_request_start")

        try:
            response = await self._client.get(url, params=params)
        except httpx.HTTPError as exc:
            log.error("newsapi_http_error", error=str(exc))
            raise NewsApiError(f"NewsAPI request failed: {exc}") from exc

        if response.status_code >= 400:
            log.error(
                "newsapi_http_error",
                status_code=response.status_code,
                body=response.text,
            )
            raise NewsApiError(
                f"NewsAPI returned HTTP {response.status_code}: {response.text}"
            )

        data = response.json()
        if data.get("status") != "ok":
            message = data.get("message", "unknown error")
            log.error("newsapi_status_error", status=data.get("status"), message=message)
            raise NewsApiError(f"NewsAPI error: {message}")

        raw_articles = data.get("articles", [])
        articles: list[Article] = []
        for raw in raw_articles:
            try:
                articles.append(
                    Article(
                        title=raw.get("title") or "",
                        description=raw.get("description"),
                        url=raw.get("url", ""),
                        published_at=raw.get("publishedAt", ""),
                        source=(raw.get("source") or {}).get("name") or "unknown",
                    )
                )
            except Exception as exc:
                log.warning("newsapi_article_validation_failed", error=str(exc))
                continue

        log.info("newsapi_request_complete", article_count=len(articles))
        return articles

    async def close(self) -> None:
        """Close the underlying httpx client."""
        await self._client.aclose()
        logger.debug("newsapi_client_closed")
