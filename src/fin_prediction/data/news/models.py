"""News article data models.

Defines the Pydantic Article model used by the Finnhub client and the
sentiment analyst agent. Keeps validation strict and serialization-safe.
"""

from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class Article(BaseModel):
    """A financial news article returned by the Finnhub client.

    Validates the response shape from Finnhub's /v1/company-news endpoint
    and provides a convenience property for the text used by FinBERT.
    """

    title: str = Field(..., description="Article headline")
    description: str | None = Field(default=None, description="Article summary or snippet")
    url: HttpUrl = Field(..., description="Canonical URL of the article")
    published_at: datetime = Field(..., description="UTC publication timestamp")
    source: str = Field(..., description="News source name (e.g. 'Bloomberg')")

    @property
    def classification_text(self) -> str:
        """Return title and description concatenated for sentiment classification."""
        return f"{self.title} {self.description or ''}".strip()
