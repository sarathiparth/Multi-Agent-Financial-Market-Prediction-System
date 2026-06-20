"""Async SQLAlchemy session factory — per-scope engine lifecycle.

Each call to get_session() creates its own engine bound to the current
event loop. This avoids the multi-event-loop problem: graph nodes that
call asyncio.run() create a new event loop each time; get_session()
creates a fresh engine in that loop and disposes it on exit.

init_engine / close_engine are no-ops retained for backward compat
with code that explicitly initializes the engine at startup.

Usage:
    async with get_session() as session:
        result = await session.execute(...)

    with get_sync_session(settings) as session:
        result = session.execute(...)
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from fin_prediction.config.settings import Settings


async def init_engine(settings: Settings) -> None:
    """No-op retained for backward compatibility.

    get_session() now creates its own engine per scope.
    """


async def close_engine() -> None:
    """No-op retained for backward compatibility.

    get_session() now disposes its engine on scope exit.
    """


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Get a new async session with a per-scope engine.

    Creates an engine and session factory, yields a session, then
    disposes the engine on exit. Each asyncio.run() scope gets its
    own engine bound to that scope's event loop.
    """
    settings = Settings.load()
    engine = create_async_engine(
        settings.database.url,
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            yield session
    finally:
        await engine.dispose()


def get_sync_session(settings: Settings) -> Session:
    """Get a new sync session bound to a fresh sync engine.

    Used by the backtest runner (fully synchronous). Creates a fresh
    session; caller should close it when done.
    """
    sync_url = settings.database.url.replace("+asyncpg", "")
    engine = create_engine(
        sync_url,
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,
    )
    return Session(engine, expire_on_commit=False)
