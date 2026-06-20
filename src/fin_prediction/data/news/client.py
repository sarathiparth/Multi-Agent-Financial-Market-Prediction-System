"""Async Finnhub client for financial news articles.

Fetches relevant news for a ticker from Finnhub's /v1/company-news endpoint,
validates each article into the Article model, and surfaces a domain
exception on failures. Never logs the API key.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx
import structlog

from fin_prediction.data.news.models import Article

logger = structlog.get_logger("fin_prediction")


class FinnhubError(Exception):
    """Raised when Finnhub returns a non-2xx response."""


class FinnhubClient:
    """Async client for Finnhub's /v1/company-news endpoint.

    Attributes:
        api_key: Finnhub API key (read from caller, never logged).
        base_url: Finnhub base URL.
        page_size: Maximum articles per request.
        timeout: Request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://finnhub.io/api/v1",
        page_size: int = 10,
        timeout: float = 30.0,
    ) -> None:
        """Initialize the client with an API key and optional overrides.

        Args:
            api_key: Finnhub API key.
            base_url: Finnhub base URL. Defaults to https://finnhub.io/api/v1.
            page_size: Number of articles to fetch per call. Defaults to 10.
            timeout: HTTP request timeout in seconds. Defaults to 30.0.
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.page_size = page_size
        self.timeout = timeout
        self._client = httpx.AsyncClient(timeout=timeout)

    def _date_window(self, as_of_date: date | datetime | str | None = None) -> tuple[str, str]:
        """Return UTC from and to dates for the last 7 days (YYYY-MM-DD)."""
        if as_of_date is not None:
            if isinstance(as_of_date, str):
                try:
                    to_time = datetime.strptime(as_of_date, "%Y-%m-%d")
                    to_time = to_time.replace(tzinfo=timezone.utc)
                except ValueError:
                    to_time = datetime.fromisoformat(as_of_date)
            elif isinstance(as_of_date, datetime):
                to_time = as_of_date
            else:
                # it's a date object
                to_time = datetime.combine(as_of_date, datetime.min.time(), tzinfo=timezone.utc)
        else:
            to_time = datetime.now(timezone.utc)
        from_time = to_time - timedelta(days=7)
        return (
            from_time.strftime("%Y-%m-%d"),
            to_time.strftime("%Y-%m-%d"),
        )

    def _build_params(self, ticker: str, as_of_date: date | datetime | str | None = None) -> dict[str, Any]:
        """Build query parameters for /v1/company-news."""
        from_date, to_date = self._date_window(as_of_date)
        return {
            "symbol": ticker,
            "from": from_date,
            "to": to_date,
            "token": self.api_key,
        }

    async def fetch_articles(self, ticker: str, as_of_date: date | datetime | str | None = None) -> list[Article]:
        """Fetch up to `page_size` relevant articles for the ticker.

        Args:
            ticker: Ticker symbol to search for.
            as_of_date: Optional reference date to query news up to.

        Returns:
            List of validated Article instances.

        Raises:
            FinnhubError: On HTTP error or non-array response.
        """
        params = self._build_params(ticker)
        url = f"{self.base_url}/company-news"

        log = logger.bind(ticker=ticker, endpoint="/company-news")
        log.info("finnhub_request_start")

        try:
            response = await self._client.get(url, params=params)
        except httpx.HTTPError as exc:
            log.error("finnhub_http_error", error=str(exc))
            raise FinnhubError(f"Finnhub request failed: {exc}") from exc

        if response.status_code >= 400:
            log.error(
                "finnhub_http_error",
                status_code=response.status_code,
                body=response.text,
            )
            raise FinnhubError(
                f"Finnhub returned HTTP {response.status_code}: {response.text}"
            )

        data = response.json()
        if not isinstance(data, list):
            log.error("finnhub_unexpected_response", type=type(data).__name__)
            raise FinnhubError(f"Finnhub unexpected response: expected array, got {type(data).__name__}")

        articles: list[Article] = []
        for raw in data[: self.page_size]:
            try:
                ts = raw.get("datetime")
                published_at = (
                    datetime.fromtimestamp(ts, tz=timezone.utc)
                    if ts
                    else datetime.now(timezone.utc)
                )
                articles.append(
                    Article(
                        title=raw.get("headline") or "",
                        description=raw.get("summary"),
                        url=raw.get("url", ""),
                        published_at=published_at,
                        source=raw.get("source") or "unknown",
                    )
                )
            except Exception as exc:
                log.warning("finnhub_article_validation_failed", error=str(exc))
                continue

        log.info("finnhub_request_complete", article_count=len(articles))
        return articles

    async def close(self) -> None:
        """Close the underlying httpx client."""
        await self._client.aclose()
        logger.debug("finnhub_client_closed")
