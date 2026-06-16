"""Shared test fixtures for integration tests.

Provides:
- db_container: TimescaleDB Docker container (session-scoped)
- db_engine: async SQLAlchemy engine bound to the container
- db_session: async session with schema created and torn down per test
- newsapi_client: NewsApiClient bound to a test API key
- mocked_articles: list of Article instances for consistent test data
- finbert_pipeline: stub HuggingFace pipeline returning predictable labels/scores

Alembic migrations are NOT applied via CLI — instead, Base.metadata.create_all
is used for faster test setup. Full migration testing is done separately.
"""

import asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from fin_prediction.data.models.base import Base
from fin_prediction.data.news import Article, NewsApiClient
from fin_prediction.orchestration.blackboard import AgentReport

# ---------------------------------------------------------------------------
# Event loop
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def event_loop():
    """Create a single event loop for the entire test session.

    Required by pytest-asyncio for session-scoped async fixtures.
    """
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# TimescaleDB container
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def db_container() -> str:
    """Start a TimescaleDB container for the test session and return the URL.

    Uses testcontainers.PostgresContainer with the TimescaleDB image.
    Falls back to a default Docker Compose URL if testcontainers import fails.

    Returns:
        Connection URL string for asyncpg (postgresql+asyncpg://...).
    """
    try:
        from testcontainers.postgres import PostgresContainer

        with PostgresContainer("timescale/timescaledb:latest-pg16") as container:
            url = container.get_connection_url()
            # testcontainers returns psycopg2 driver by default; switch to asyncpg
            yield url.replace("psycopg2", "asyncpg")
    except ImportError:
        # Fallback: assume Docker Compose is running
        yield "postgresql+asyncpg://finpred:finpred_dev@localhost:5432/fin_prediction"
    except Exception:
        # Fallback: any container failure → use Docker Compose
        yield "postgresql+asyncpg://finpred:finpred_dev@localhost:5432/fin_prediction"


# ---------------------------------------------------------------------------
# SQLAlchemy engine
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def db_engine(db_container: str) -> AsyncGenerator[AsyncEngine, None]:
    """Create a disposable async engine bound to the test database."""
    engine = create_async_engine(
        db_container,
        pool_pre_ping=True,
        echo=False,
    )
    yield engine
    await engine.dispose()


# ---------------------------------------------------------------------------
# Database session with schema management
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def db_session(
    db_engine: AsyncEngine,
) -> AsyncGenerator[AsyncSession, None]:
    """Provide an async session with tables created before yield and dropped after.

    Creates all tables from Base.metadata before each test and drops them after.
    This is faster than running full Alembic migrations per test.
    """
    # Create all tables
    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Provide the session
    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        yield session

    # Drop all tables after test
    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ---------------------------------------------------------------------------
# NewsAPI fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def newsapi_client() -> NewsApiClient:
    """Return a NewsApiClient bound to a test API key with no source filter."""
    return NewsApiClient(api_key="test-key", sources=[])


@pytest.fixture
def finbert_pipeline():
    """Return a stub FinBERT pipeline callable for unit tests.

    The real HuggingFace pipeline returns a list of result dicts, so the stub
    mimics that shape while avoiding model download and inference.
    """

    def _pipeline(text: str) -> list[dict]:
        return [{"label": "positive", "score": 0.9}]

    return _pipeline


@pytest.fixture
def mixed_finbert_pipeline():
    """Return a stub FinBERT pipeline that emits mixed labels for full-cycle tests.

    Maps the mocked article texts to positive/negative/neutral labels so the
    aggregate sentiment direction is exercised with realistic variety.
    """

    def _pipeline(text: str) -> list[dict]:
        lowered = text.lower()
        if "beats" in lowered or "earnings" in lowered:
            return [{"label": "positive", "score": 0.92}]
        if "worries" in lowered or "supply chain" in lowered:
            return [{"label": "negative", "score": 0.85}]
        if "ai features" in lowered or "cautious" in lowered:
            return [{"label": "neutral", "score": 0.78}]
        return [{"label": "neutral", "score": 0.5}]

    return _pipeline


# ---------------------------------------------------------------------------
# Ensemble fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_agent_reports() -> list[AgentReport]:
    """Return a list of representative AgentReport instances for ensemble tests."""
    return [
        AgentReport(
            agent_id="technical_analyst",
            direction="bullish",
            confidence=0.85,
            reasoning="Strong RSI and MACD crossover — bullish momentum confirmed. Volume supports breakout above resistance at $195.",
        ),
        AgentReport(
            agent_id="sentiment_analyst",
            direction="bearish",
            confidence=0.62,
            reasoning="Supply chain worries weigh on sentiment. Analyst estimates cut for Q3 due to component shortages persisting longer than expected.",
        ),
    ]


@pytest.fixture
def sample_weights() -> dict[str, float]:
    """Return equal (1/N) weights matching sample_agent_reports agent_ids."""
    return {"technical_analyst": 0.5, "sentiment_analyst": 0.5}


# ---------------------------------------------------------------------------
# NewsAPI fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mocked_articles() -> list[Article]:
    """Return a list of distinct Article instances for testing."""
    return [
        Article(
            title="Apple Beats Earnings Estimates",
            description="Revenue grew 8% year over year.",
            url="https://example.com/apple-earnings",
            published_at=datetime(2026, 6, 14, 10, 0, 0, tzinfo=timezone.utc),
            source="Bloomberg",
        ),
        Article(
            title="Supply Chain Worries Weigh on Apple",
            description="Analysts cut forecasts on component shortages.",
            url="https://example.com/apple-supply-chain",
            published_at=datetime(2026, 6, 14, 12, 30, 0, tzinfo=timezone.utc),
            source="Reuters",
        ),
        Article(
            title="Apple Unveils New AI Features for Developers",
            description="The announcement was met with cautious optimism.",
            url="https://example.com/apple-ai-features",
            published_at=datetime(2026, 6, 14, 14, 0, 0, tzinfo=timezone.utc),
            source="CNBC",
        ),
    ]
