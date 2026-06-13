"""Async SQLAlchemy engine singleton with session factory.

Provides module-level async engine and session factory initialized at
startup. All database operations throughout the application use this
module to obtain sessions.

Pattern: Singleton engine + async_sessionmaker per Pattern 1 from
Research.md. No DI framework — simple and direct for Phase 1.

Usage:
    from fin_prediction.config.settings import Settings
    from fin_prediction.data.storage.engine import init_engine, get_session

    await init_engine(Settings.load())
    async with get_session() as session:
        result = await session.execute(...)
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from fin_prediction.config.settings import Settings

# Module-level singleton state
engine: AsyncEngine | None = None
session_factory: async_sessionmaker[AsyncSession] | None = None


async def init_engine(settings: Settings) -> AsyncEngine:
    """Create the async engine and session factory.

    Call once at application startup. Creates the engine with connection
    pooling and pre-ping health checks, then creates an async session
    factory bound to it.

    Args:
        settings: Application settings containing database connection URL.

    Returns:
        The initialized AsyncEngine instance.

    Raises:
        Exception: If engine creation fails (delegates to SQLAlchemy).
    """
    global engine, session_factory

    engine = create_async_engine(
        settings.database.url,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        pool_recycle=3600,
        echo=getattr(settings.database, "echo", False),
    )

    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    return engine


async def close_engine() -> None:
    """Dispose of the engine and release all connections.

    Call once at application shutdown. Disposes of the connection pool
    and resets the module-level engine to None.
    """
    global engine, session_factory

    if engine is not None:
        await engine.dispose()
        engine = None
    session_factory = None


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Get a new session from the factory (async context manager).

    Yields a session from the factory. The session is automatically
    closed when the context manager exits.

    Yields:
        An AsyncSession instance for database operations.

    Raises:
        RuntimeError: If the engine has not been initialized via
                      init_engine() first.
    """
    if session_factory is None:
        raise RuntimeError("Engine not initialized. Call init_engine() first.")

    async with session_factory() as session:
        yield session
