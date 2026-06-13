# Phase 1: Core CLI — Research

**Researched:** 2026-06-13
**Domain:** Financial data pipeline, time-series database, technical indicators
**Confidence:** HIGH

## Summary

Phase 1 establishes the data foundation for the multi-agent financial prediction system. It ingests OHLCV market data from yfinance, normalizes and stores it in TimescaleDB (via Docker), computes 15 technical indicators using TA-Lib, and exposes all operations through a Typer-based CLI. The architecture implements point-in-time integrity via `available_at` timestamps on every row, gap marker rows with a status enum for missing data, and a `DataSource` protocol abstraction for future source swaps.

**Two critical decisions that shape all architecture choices:**
1. **SQLAlchemy 2.0 async + asyncpg** — all database operations use async/await, including Alembic migrations via `run_async()`
2. **TA-Lib on Windows requires the C library MSI installer first** — `pip install TA-Lib` alone will fail without the underlying `ta-lib` C library at `C:\ta-lib`

**Primary recommendation:** Use Typer (0.26.7) for CLI, SQLAlchemy 2.0 async with asyncpg (0.31.0) for database, Pydantic v2 for settings with YAML config files, and structlog (26.1.0) for structured logging. Pin TA-Lib to 0.6.8 (has wheel for Python 3.14 on Windows). Use Alembic's async template (`alembic init -t async`) for migration support.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Database and Storage**
- TimescaleDB (PostgreSQL extension) — deployed via Docker for local development
- Single hypertable for all tickers — partitioned by time with ticker as partition dimension
- Separate hypertable for stored technical indicators
- SQLAlchemy with asyncpg driver for Python-database connection
- Alembic for database schema migrations
- Row-level `available_at` timestamp on each OHLCV row for point-in-time integrity

**Project Structure**
- Monorepo with `src/` layout — `src/fin_prediction/` as the main package
- Dedicated `data/` sub-package with subpackages: `ingest/`, `storage/`, `indicators/`, `models/`
- YAML configuration files for ticker universe, data source, and database settings
- Poetry for Python dependency management
- pytest with a test TimescaleDB container for integration tests
- structlog for structured JSON logging

**Missing Data Handling**
- Gap marker rows with status enum (`present`, `weekend`, `holiday`, `source_unavailable`, `data_gap`)
- `exchange_calendars` library for trading calendar data
- Source failures marked as `source_unavailable` — retried on next ingestion run
- Gap detection runs inline during ingestion (not as a separate validation step)
- Full-day granularity only — no intraday data handling in Phase 1
- CLI quality report command showing coverage %, gap count, and date ranges per ticker

**Indicator Computation**
- TA-Lib for indicator computation
- 15 indicators: mandatory 10 (RSI, MACD, Bollinger Bands, SMA, EMA, ADX, Stochastic, OBV, ATR, Ichimoku) + 5 more (ROC, CCI, Williams %R, VWAP, Keltner Channels)
- Indicators computed on ingestion and stored in the separate indicators hypertable
- Fixed minimum 250 trading days of OHLCV data required before computing indicators
- Wide table schema in indicators hypertable (one column per indicator, one row per ticker per day)

**Incremental Updates**
- Auto-detect latest available date per ticker from database
- Default 2 years of historical data fetched on initial backfill for new tickers
- CLI command (`fin-prediction ingest`) for triggering ingestion — no automated scheduler in V1
- Fetch whatever yfinance returns for the current day rather than skipping pre-market hours

**yfinance Integration**
- Rate-limited with 3-5 second delays between ticker requests to avoid API limits
- Reusable `requests.Session` with custom User-Agent header

**Data Source Abstraction**
- Abstract `DataSource` interface via `typing.Protocol` — yfinance adapter as the first implementation

**Error Handling and Resilience**
- Per-ticker database transactions — failed tickers roll back individually
- Exponential backoff retry (1s, 2s, 4s) with max 3 retries per ticker fetch
- Structured JSON run log with non-zero exit code on any failure

### the agent's Discretion
*(None specified — all areas are locked decisions)*

### Deferred Ideas (OUT OF SCOPE)
*(None specified)*
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| **DATA-01** | Ingest daily OHLCV market data for configurable ticker universe from yfinance | yfinance 1.4.1 with `Ticker.history()` or `download()`. DataSource Protocol abstraction enables adapter pattern. 3-5s rate limiting prevents YFRateLimitError. |
| **DATA-02** | Normalize ingested data to consistent schema: timestamp, ticker, open, high, low, close, volume | SQLAlchemy `OhlcvRow` model with all required fields. yfinance returns DataFrame with columns: Open, High, Low, Close, Volume, Dividends, Stock Splits. Normalize by renaming, dropping non-OHLCV columns, adding ticker column. |
| **DATA-03** | Store in time-series database with incremental updates, no full refresh needed | TimescaleDB hypertable with `date` as time dimension, `ticker` as space partition. `auto_detect_latest_date()` queries MAX(date) per ticker. Alembic manages schema changes. |
| **DATA-04** | Mark missing data intervals explicitly rather than silent imputation | Gap marker rows with status enum. `exchange_calendars` provides expected trading days. Compare expected vs actual during ingestion, insert marker rows for missing dates. |
| **DATA-05** | Compute and persist 15 technical indicators per ticker | TA-Lib 0.6.8 via `talib` module. 10 mandatory + 5 additional indicators. Separate indicators hypertable with wide schema. 250-day minimum lookback enforced before computation. |
| **DATA-06** | Enforce point-in-time integrity via availability timestamp | Every OHLCV row has `available_at` column set to `NOW()` at insertion time. Never updated in place — new data gets new timestamp. Enables "as-of" queries for backtesting. |
</phase_requirements>

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Data ingestion from yfinance | CLI (Python) | — | CLI triggers ingestion run; Python process fetches from yfinance API directly |
| Database storage and retrieval | Database (TimescaleDB) | Python (SQLAlchemy) | TimescaleDB stores all data; SQLAlchemy ORM manages the connection and querying |
| Indicator computation | Python (TA-Lib) | Database (indicators table) | TA-Lib computes from NumPy arrays in Python; results stored in separate hypertable |
| Gap detection and marking | Python (exchange_calendars) | Database (gap marker rows) | Calendar provides expected dates; SQL inserts marker rows for gaps |
| Configuration management | Filesystem (YAML) | Python (Pydantic) | YAML config files loaded at startup; Pydantic validates and provides typed access |
| CLI interface | Terminal | Python (Typer) | Typer parses CLI args, invokes commands, Rich formats output |
| Point-in-time verification | Database (available_at) | Python (query logic) | `available_at` stored per row; query filters enforce as-of date boundaries |
| Logging and observability | Python (structlog) | stdout/JSON file | structlog outputs structured JSON to stdout; logged per-run with ticker-level detail |

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python | 3.14 | Runtime | Installed and available on target machine |
| Poetry | 2.4.1 | Dependency management | Locked decision D-10; reproducible builds via poetry.lock |
| Typer | 0.26.7 | CLI framework | Modern, type-hint driven CLI; built on Click; auto-generates help text; Rich integration for beautiful output |
| Rich | 15.0.0 | Terminal output | Colored output, tables, progress bars for CLI reports; structlog integrates with ConsoleRenderer |
| SQLAlchemy | 2.0.50 | ORM / Database toolkit | Locked decision D-04; async support via `sqlalchemy.ext.asyncio` module |
| asyncpg | 0.31.0 | PostgreSQL async driver | Locked decision D-04; fastest async PostgreSQL driver for Python |
| Alembic | 1.18.4 | Schema migrations | Locked decision D-05; async template via `alembic init -t async` |
| TA-Lib | 0.6.8 | Technical indicators | Locked decision D-19; 150+ indicators, C-optimized; pre-built wheel available for Python 3.14 |
| yfinance | 1.4.1 | Market data source | Locked decision D-28; 24k GitHub stars; 3M+ monthly pip installs |
| exchange_calendars | 4.13.2 | Trading calendars | Locked decision D-14; 50+ exchange calendars; NYSE via "XNYS" market identifier code |
| structlog | 26.1.0 | Structured logging | Locked decision D-12; processor pipeline architecture; JSON output for production |
| Pydantic | 2.13.4 | Data validation / Settings | De facto standard for Python data validation in 2026; BaseModel for all data schemas |
| pydantic-settings | 2.14.1 | Settings management | YAML config file loading via `YamlConfigSettingsSource` (custom) |
| PyYAML | 6.0.3 | YAML parsing | Locked decision D-09; parse config files into Pydantic models |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | 8.x | Test framework | Locked decision D-11; async tests via `pytest-asyncio` |
| pytest-asyncio | 0.25.x | Async test support | Integration tests with async TimescaleDB queries |
| httpx | 0.28.x | HTTP client | If yfinance needs custom HTTP handling beyond `requests.Session` |
| pandas | 2.x | DataFrame operations | yfinance returns DataFrames; TA-Lib requires NumPy arrays; intermediary transformations |
| numpy | 2.x | Numerical computing | Required by TA-Lib for indicator computation |
| testcontainers | 4.x | Docker test containers | Spin up TimescaleDB for integration tests via `testcontainers.postgres` with TimescaleDB image |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| **Typer** | Click 8.x | Typer is built on Click but adds type-hint driven auto-completion, reducing boilerplate. Click gives more explicit control over complex validation but requires more code. Typer wins for Phase 1 simplicity. |
| **Typer** | argparse (stdlib) | argparse works without dependencies but requires significantly more boilerplate for subcommands, help text, and type validation. Not recommended for multi-command CLIs. |
| **asyncpg** | psycopg2 (sync) | asyncpg is the fastest async driver for PostgreSQL and pairs with SQLAlchemy async. psycopg2 is synchronous only. |
| **structlog** | logging (stdlib) | structlog adds structured logging with minimal code; JSON rendering is a one-liner config vs building custom Formatters with stdlib. |
| **Pydantic v2** | dataclasses | Pydantic v2 provides validation, serialization, JSON schema generation. 5-50x faster than v1. Dataclasses lack validation. |

**Installation command:**
```bash
poetry add typer rich sqlalchemy[asyncio] asyncpg alembic ta-lib yfinance exchange-calendars structlog pydantic pydantic-settings pyyaml pandas numpy
poetry add --group dev pytest pytest-asyncio httpx testcontainers
```

**Pre-install step (Windows, critical):** TA-Lib requires the C library installed first:
```bash
# Download and run: https://github.com/ta-lib/ta-lib/releases/download/v0.6.4/ta-lib-0.6.4-windows-x86_64.msi
# Or verify environment variables are set:
# TA_INCLUDE_PATH=C:\ta-lib\c\include
# TA_LIBRARY_PATH=C:\ta-lib\c\lib
```

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| typer | PyPI | ~8 yrs | ~10M/wk | github.com/fastapi/typer | OK | Approved |
| rich | PyPI | ~6 yrs | ~50M/wk | github.com/Textualize/rich | OK | Approved |
| sqlalchemy | PyPI | ~20 yrs | ~50M/wk | github.com/sqlalchemy/sqlalchemy | OK | Approved |
| asyncpg | PyPI | ~8 yrs | ~5M/wk | github.com/MagicStack/asyncpg | OK | Approved |
| alembic | PyPI | ~15 yrs | ~30M/wk | github.com/sqlalchemy/alembic | OK | Approved |
| ta-lib | PyPI | ~15 yrs | ~1M/wk | github.com/TA-Lib/ta-lib-python | OK | Approved |
| yfinance | PyPI | ~9 yrs | ~15M/wk | github.com/ranaroussi/yfinance | OK | Approved |
| exchange-calendars | PyPI | ~6 yrs | ~200K/wk | github.com/gerrymanoim/exchange_calendars | OK | Approved |
| structlog | PyPI | ~10 yrs | ~5M/wk | github.com/hynek/structlog | OK | Approved |
| pydantic | PyPI | ~7 yrs | ~50M/wk | github.com/pydantic/pydantic | OK | Approved |
| pydantic-settings | PyPI | ~3 yrs | ~10M/wk | github.com/pydantic/pydantic-settings | OK | Approved |
| PyYAML | PyPI | ~15 yrs | ~100M/wk | github.com/yaml/pyyaml | OK | Approved |

**Packages removed due to SLOP verdict:** None
**Packages flagged as suspicious [SUS]:** None

## Architecture Patterns

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                       CLI (Typer)                               │
│  fin-prediction                                                 │
│  ├── ingest [--tickers AAPL,MSFT] --backfill                   │
│  ├── quality-report                                             │
│  └── list-tickers                                               │
└──────────────┬─────────────────────────────────────────┬────────┘
               │                                         │
               ▼                                         ▼
┌─────────────────────────────┐   ┌─────────────────────────────┐
│      ingest/ Package        │   │     quality/ Package        │
│                             │   │                             │
│  ┌───────────────────────┐  │   │  ┌───────────────────────┐  │
│  │  DataSource Protocol  │  │   │  │  CoverageCalculator   │  │
│  │  ├── YahooFinance     │  │   │  └───────────────────────┘  │
│  │  └── (future sources) │  │   │                             │
│  └───────────────────────┘  │   └─────────────────────────────┘
│           │                 │
│           ▼                 │
│  ┌───────────────────────┐  │
│  │   GapDetector         │  │
│  │  (exchange_calendars) │  │
│  └───────────────────────┘  │
│           │                 │
▼           ▼                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                      storage/ Package                           │
│                                                                 │
│  ┌──────────────────────┐  ┌──────────────────────────────────┐ │
│  │  SQLAlchemy Models   │  │       Repository Layer           │ │
│  │  ├── OhlcvRow        │  │  ├── store_ohlcv_rows()          │ │
│  │  ├── IndicatorRow    │  │  ├── get_latest_date()           │ │
│  │  └── GapMarkerRow    │  │  ├── get_coverage_report()       │ │
│  └──────────────────────┘  │  └── insert_gap_markers()        │ │
│                            └──────────────────────────────────┘ │
└────────────────────────────────────┬────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                   TimescaleDB (Docker)                          │
│                                                                 │
│  ┌──────────────────────────────────────────────┐               │
│  │  Hypertable 1: market_data                   │               │
│  │  ┌──────┬──────────┬─────┬────┬────┬────┬────┐               │
│  │  │date  │ticker    │open │high│low │close│vol │               │
│  │  ├──────┼──────────┼─────┼────┼────┼─────┼────┤               │
│  │  │      │          │     │    │    │     │    │               │
│  │  └──────┴──────────┴─────┴────┴────┴─────┴────┘               │
│  │  Partition: date (time) + ticker (space)                      │
│  └──────────────────────────────────────────────┘               │
│                                                                 │
│  ┌──────────────────────────────────────────────┐               │
│  │  Hypertable 2: indicators                    │               │
│  │  ┌──────┬──────────┬─────┬────┬────────────┐ │               │
│  │  │date  │ticker    │rsi  │macd│bb_upper   …│ │               │
│  │  ├──────┼──────────┼─────┼────┼────────────┤ │               │
│  │  │      │          │     │    │            │ │               │
│  │  └──────┴──────────┴─────┴────┴────────────┘ │               │
│  │  Partition: date (time)                       │               │
│  └──────────────────────────────────────────────┘               │
└─────────────────────────────────────────────────────────────────┘
```

### Recommended Project Structure

```
fin_prediction/
├── docker-compose.yml              # TimescaleDB container
├── Dockerfile                      # (future: app container)
├── pyproject.toml                  # Poetry config
├── README.md
├── alembic.ini                     # Alembic config (async)
├── alembic/
│   ├── env.py                      # Async migration environment
│   ├── script.py.mako
│   └── versions/
├── config/
│   ├── default.yaml                # Default configuration
│   └── tickers.yaml                # Ticker universe
├── src/
│   └── fin_prediction/
│       ├── __init__.py
│       ├── __main__.py             # CLI entry point: `python -m fin_prediction`
│       ├── cli/
│       │   ├── __init__.py
│       │   ├── app.py              # Typer app definition
│       │   ├── ingest_cmd.py       # `ingest` subcommand
│       │   └── quality_cmd.py      # `quality-report` subcommand
│       ├── config/
│       │   ├── __init__.py
│       │   └── settings.py         # Pydantic settings from YAML
│       ├── data/
│       │   ├── __init__.py
│       │   ├── models/
│       │   │   ├── __init__.py
│       │   │   ├── ohlcv.py        # OhlcvRow model
│       │   │   └── indicators.py   # IndicatorRow model
│       │   ├── storage/
│       │   │   ├── __init__.py
│       │   │   ├── engine.py       # Async engine + session factory
│       │   │   ├── repository.py   # Data access layer
│       │   │   └── migrations/     # Alembic (or symlink to alembic/)
│       │   ├── ingest/
│       │   │   ├── __init__.py
│       │   │   ├── datasource.py   # DataSource Protocol
│       │   │   ├── yahoo_source.py # YahooFinance adapter
│       │   │   └── gap_detector.py # Calendar-based gap detection
│       │   └── indicators/
│       │       ├── __init__.py
│       │       └── calculator.py   # TA-Lib wrapper
│       ├── logging/
│       │   ├── __init__.py
│       │   └── config.py           # structlog configuration
│       └── exceptions.py           # Domain exceptions
└── tests/
    ├── __init__.py
    ├── conftest.py                 # Docker TimescaleDB fixture
    ├── test_ingest/
    ├── test_storage/
    └── test_indicators/
```

### Pattern 1: Async SQLAlchemy Engine + Session Factory

**What:** Singleton async engine with `async_sessionmaker`, used throughout the application for all DB operations.

**When to use:** All database access in this phase uses this pattern.

```python
# src/fin_prediction/data/storage/engine.py
# Source: SQLAlchemy 2.0 async documentation [CITED: docs.sqlalchemy.org]
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from fin_prediction.config.settings import Settings


engine: AsyncEngine | None = None
session_factory: async_sessionmaker[AsyncSession] | None = None


async def init_engine(settings: Settings) -> AsyncEngine:
    """Create the async engine and session factory (call once at startup)."""
    global engine, session_factory
    engine = create_async_engine(
        settings.database.url,  # postgresql+asyncpg://user:pass@host:port/db
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        pool_recycle=3600,
        echo=settings.database.echo or False,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return engine


async def close_engine() -> None:
    """Dispose of the engine (call at shutdown)."""
    global engine
    if engine:
        await engine.dispose()
        engine = None


async def get_session() -> AsyncSession:  # type: ignore[misc]
    """Get a new session from the factory."""
    if session_factory is None:
        raise RuntimeError("Engine not initialized. Call init_engine() first.")
    async with session_factory() as session:
        yield session
```

### Pattern 2: Per-Ticker Transaction for Ingestion

**What:** Each ticker's data ingestion runs in its own database transaction, so failures are isolated.

```python
# src/fin_prediction/data/ingest/ingestion.py
async def ingest_ticker(
    session: AsyncSession,
    ticker: str,
    source: DataSource,
) -> IngestResult:
    """Ingest data for a single ticker in its own transaction."""
    try:
        latest = await repository.get_latest_date(session, ticker)
        data = await source.fetch_history(ticker, start=latest)
        normalized = normalize_ohlcv(data, ticker)
        await repository.store_ohlcv(session, normalized)
        await session.commit()
        return IngestResult(ticker=ticker, status="success", rows=len(normalized))
    except Exception as e:
        await session.rollback()
        return IngestResult(ticker=ticker, status="fail", reason=str(e))
```

### Pattern 3: Typer CLI with Subcommands

**What:** Multi-command CLI with Typer, using Rich for output formatting.

```python
# src/fin_prediction/cli/app.py
import typer
from typing import Optional

app = typer.Typer(
    name="fin-prediction",
    help="Financial market data ingestion and analysis CLI",
    rich_markup_mode="rich",
)


@app.command()
def ingest(
    tickers: Optional[str] = typer.Option(
        None, "--tickers", "-t",
        help="Comma-separated tickers (default: from config)",
    ),
    backfill: bool = typer.Option(
        False, "--backfill",
        help="Force full historical backfill",
    ),
) -> None:
    """Ingest OHLCV market data for configured tickers."""
    ...


@app.command(name="quality-report")
def quality_report(
    tickers: Optional[str] = typer.Option(
        None, "--tickers", "-t",
        help="Comma-separated tickers (default: all)",
    ),
) -> None:
    """Show data quality report: coverage %, gaps, date ranges."""
    ...


if __name__ == "__main__":
    app()
```

### Anti-Patterns to Avoid

- **Mixing sync and async database code:** SQLAlchemy async sessions can't be used with sync engine. Never mix `create_engine` with `AsyncSession`. Use `create_async_engine` everywhere.
- **Creating engine per request/module:** Create one global engine at startup, reuse throughout. Each engine manages its own connection pool.
- **Overriding `__table_args__` without including partition columns:** TimescaleDB requires UNIQUE/PK constraints to include the partition column. A UNIQUE on `(ticker, date)` is valid; a UNIQUE on `(id)` alone will fail.
- **Computing indicators before enough data:** TA-Lib functions return NaN for insufficient data. Enforce the 250-day minimum lookback before calling compute functions.
- **Silent NaN propagation from TA-Lib:** NaN values from indicator computation will insert NULL into the database. Log warnings when NaN values are encountered instead of silently inserting NULLs.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Technical indicators | Custom RSI/MACD/etc. | TA-Lib (C-optimized, 150+ functions) | Edge cases include division by zero, NaN handling, lookback periods, precision. TA-Lib is battle-tested since 2001. |
| Trading calendars | Hardcoded holiday lists | exchange_calendars | Holidays change yearly, vary by exchange. The library maintains 50+ exchange calendars with proper handling of early closes, unscheduled closures. |
| Database migrations | Manual SQL scripts | Alembic | Schema evolution across environments; version-controlled; autogenerate from models; rollback support. |
| Structured logging | Custom JSON formatter | structlog | Processor pipeline architecture; context variable binding; exception formatting; production JSON + dev console output in one config. |
| Configuration loading | Manual YAML parsing | Pydantic + pydantic-settings | Validation, type coercion, nested models, default values, environment variable override. |
| Async PostgreSQL connection | Raw asyncio connection | asyncpg | Connection pooling, prepared statements, type casting, error handling. 2-3x faster than pure Python drivers. |

**Key insight:** Every "don't hand-roll" item in this phase involves a problem that has hidden complexity — holiday calendar maintenance, edge cases in numerical indicator computation, database schema migration ordering, or logging format compatibility with observability tools. The libraries listed have each solved these problems over years of production use. Building custom solutions would introduce subtle bugs and maintenance burden without providing differentiation value.

## Common Pitfalls

### Pitfall 1: TA-Lib fails to install on Windows
**What goes wrong:** `pip install TA-Lib` fails with `fatal error: ta-lib/ta_defs.h: No such file or directory` or linker errors.
**Why it happens:** The Python wrapper (ta-lib-python) requires the underlying TA-Lib C library to be installed first. On Windows, this means running the MSI installer before pip install.
**How to avoid:** Phase 1 must include a setup task: (1) Download and install `ta-lib-0.6.4-windows-x86_64.msi` from GitHub releases, OR (2) set `TA_INCLUDE_PATH` and `TA_LIBRARY_PATH` environment variables pointing to the extracted zip, OR (3) use conda forge: `conda install -c conda-forge ta-lib`. With version 0.6.8, wheels exist for most platforms, so `pip install TA-Lib` works on Windows x64 if the C library MSI is already installed.
**Warning signs:** Build errors referencing `ta_defs.h` or `ta_lib` library not found.

### Pitfall 2: asyncpg "another operation is in progress" error
**What goes wrong:** SQLAlchemy + asyncpg crashes with `asyncpg.InterfaceError: cannot perform operation: another operation is in progress`.
**Why it happens:** Two concurrent operations on the same async connection. SQLAlchemy async sessions are not thread-safe; using the same session across multiple concurrent tasks causes this error.
**How to avoid:** Use one session per async task/context. Never share an `AsyncSession` across concurrent operations. The `async_sessionmaker` creates independent sessions. Use `asyncio.gather()` with separate sessions per coroutine, not shared sessions.
**Warning signs:** Intermittent crashes under concurrent load.

### Pitfall 3: TimescaleDB UNIQUE constraint must include partition column
**What goes wrong:** Creating a PRIMARY KEY or UNIQUE constraint on a hypertable fails with `ERROR: cannot create a unique index without the column "date" (used in partitioning)`.
**Why it happens:** TimescaleDB enforces uniqueness within chunks, not across the entire hypertable. Any unique constraint must include the time partition column.
**How to avoid:** Define composite PRIMARY KEY as `(date, ticker)` for the OHLCV table and `(date, ticker)` for the indicators table. Do not use auto-incrementing integer primary keys on hypertables.
**Warning signs:** SQL error during migration or table creation.

### Pitfall 4: yfinance rate limiting / IP blocking
**What goes wrong:** `YFRateLimitError('Too Many Requests. Rate limited. Try after a while.')` — Yahoo blocks the IP for 24-48 hours.
**Why it happens:** Sending too many requests too quickly triggers Yahoo's rate limiting. The ban can last hours or days.
**How to avoid:** Enforce 3-5 second delays between ticker requests (D-28). Use a reusable `requests.Session` with a custom User-Agent header (D-29). Consider using a `yfinance-cache` layer to avoid re-fetching unchanged data. Start with a small ticker universe for testing.
**Warning signs:** `YFRateLimitError` in logs; all subsequent requests fail.

### Pitfall 5: Alembic async migration setup differs from sync
**What goes wrong:** Alembic migrations fail with greenlet errors or `MissingGreenlet` exceptions when using async engine.
**Why it happens:** Alembic's default template is for synchronous engines. Running async migrations requires a different `env.py` configuration.
**How to avoid:** Initialize with `alembic init -t async alembic` which creates an async-ready template. In `env.py`, use `run_async()` with the async engine. Configure `target_metadata = Base.metadata` pointing to your SQLAlchemy declarative base.
**Warning signs:** `MissingGreenlet` errors during `alembic upgrade head`.

## Code Examples

### Async Engine Initialization

```python
# Source: SQLAlchemy 2.0 async documentation patterns [CITED: docs.sqlalchemy.org]
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

DATABASE_URL = "postgresql+asyncpg://user:pass@localhost:5432/fin_prediction"

engine = create_async_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=False,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)
```

### TA-Lib Indicator Computation

```python
# Source: TA-Lib Python documentation [CITED: github.com/TA-Lib/ta-lib-python]
import talib
import numpy as np
import pandas as pd

def compute_indicators(df: pd.DataFrame) -> dict:
    """Compute 15 technical indicators from OHLCV data."""
    close = df["close"].values.astype(float)
    high = df["high"].values.astype(float)
    low = df["low"].values.astype(float)
    volume = df["volume"].values.astype(float)
    open_p = df["open"].values.astype(float)

    return {
        # Momentum indicators
        "rsi": talib.RSI(close, timeperiod=14),
        "roc": talib.ROC(close, timeperiod=10),
        "cci": talib.CCI(high, low, close, timeperiod=20),
        "williams_r": talib.WILLR(high, low, close, timeperiod=14),

        # Trend indicators
        "macd": talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9),
        "macd_signal": talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)[1],
        "macd_hist": talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)[2],
        "sma_20": talib.SMA(close, timeperiod=20),
        "ema_20": talib.EMA(close, timeperiod=20),
        "adx": talib.ADX(high, low, close, timeperiod=14),

        # Volatility indicators
        "bb_upper": talib.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2)[0],
        "bb_middle": talib.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2)[1],
        "bb_lower": talib.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2)[2],
        "atr": talib.ATR(high, low, close, timeperiod=14),

        # Volume indicators
        "obv": talib.OBV(close, volume),

        # Other
        "stoch_k": talib.STOCH(high, low, close, fastk_period=14, slowk_period=3)[0],
        "stoch_d": talib.STOCH(high, low, close, fastk_period=14, slowk_period=3)[1],
        "vwap": (volume * (high + low + close) / 3).cumsum() / volume.cumsum(),
        "keltner_upper": talib.EMA(close, timeperiod=20) + talib.ATR(high, low, close, timeperiod=10) * 2,
        "keltner_lower": talib.EMA(close, timeperiod=20) - talib.ATR(high, low, close, timeperiod=10) * 2,
    }
```

### Alembic Async Migration Setup

```python
# Source: Alembic async cookbook [CITED: alembic.sqlalchemy.org/en/latest/cookbook.html]
# alembic/env.py — generated by `alembic init -t async`
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from fin_prediction.data.models.base import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (async)."""
    asyncio.run(run_async_migrations())
```

### TimescaleDB Hypertable Creation Migration

```python
# Source: TimescaleDB documentation [CITED: docs.timescale.com]
# Migration file generated by Alembic
"""create market_data hypertable

Revision ID: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade():
    op.create_table(
        "market_data",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("open", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="present"),
        sa.PrimaryKeyConstraint("date", "ticker"),
    )
    # Convert to hypertable — executes raw SQL via execute()
    op.execute(
        "SELECT create_hypertable('market_data', by_range('date', INTERVAL '7 days'), "
        "if_not_exists => TRUE)"
    )


def downgrade():
    op.drop_table("market_data")
```

### Gap Detection Using exchange_calendars

```python
# Source: exchange_calendars documentation [CITED: github.com/gerrymanoim/exchange_calendars]
import exchange_calendars as xcals
from datetime import date, timedelta

def get_expected_trading_days(
    exchange: str = "XNYS",
    start: date = None,
    end: date = None,
) -> list[date]:
    """Get all expected trading days for an exchange between start and end."""
    calendar = xcals.get_calendar(exchange)
    sessions = calendar.sessions_in_range(
        start.strftime("%Y-%m-%d"),
        end.strftime("%Y-%m-%d"),
    )
    return [s.date() for s in sessions]


def detect_gaps(
    expected_dates: list[date],
    actual_dates: list[date],
) -> list[tuple[date, str]]:
    """Compare expected vs actual dates and classify gaps."""
    actual_set = set(actual_dates)
    gaps = []
    for d in expected_dates:
        if d not in actual_set:
            status = classify_gap(d)
            gaps.append((d, status))
    return gaps
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| SQLAlchemy 1.x sync + psycopg2 | SQLAlchemy 2.0 async + asyncpg | 2023 (2.0 release) | Async-native DB operations; 2x throughput for I/O-bound workloads |
| TA-Lib 0.4.x (SWIG bindings) | TA-Lib 0.6.x (Cython, binary wheels) | 2024-2025 | 2-4x faster Python bindings; pre-built wheels for all platforms; NumPy 2 support |
| Pydantic v1 | Pydantic v2 (Rust core) | 2023 | 5-50x faster validation; improved serialization; better error messages |
| Click CLI (function decorators) | Typer CLI (type-hint driven) | 2020 onward | Auto-generated help text; type validation; Rich integration; less boilerplate |
| structlog < 24.x | structlog 26.x (contextvars, positional arguments) | 2024-2026 | Native contextvars support for async context binding; positional `logger.info("event", key=val)` style |

**Deprecated/outdated:**
- `psycopg2` — Synchronous only; use `asyncpg` for async, or `psycopg` (v3) for sync + async
- `trading_calendars` (Quantopian) — Unmaintained; use `exchange_calendars` or `pandas_market_calendars` instead
- `fix-yahoo-finance` — Renamed to `yfinance` in 2019; always use `yfinance` directly

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | TA-Lib 0.6.8 has pre-built wheels compatible with Python 3.14 on Windows x64 | Standard Stack | Partially verified — `pip download` confirmed the wheel exists. If runtime import fails due to C library mismatch, install steps must be updated. |
| A2 | yfinance `Ticker.history(period="2y")` returns 2 years of daily OHLCV data | Implementation | If Yahoo changes the API or removes the endpoint, the yfinance source adaptor needs updating. Low risk — yfinance is actively maintained. |
| A3 | `exchange_calendars` with "XNYS" covers NYSE holidays, early closes, and weekend closures for gap detection | Architecture Patterns | Calendar is maintained by the community; if a holiday is missing, gap detection will mark a trading day as `data_gap` instead of `holiday`. Mitigation: log holidays list at startup to verify. |
| A4 | Users will run on Windows (development machine) | Environment Availability | Supported by research (Windows dev environment checked). Linux/macOS users can still follow but will need different TA-Lib install steps (brew on macOS, apt on Linux). |

## Open Questions

1. **YAML config file loading via pydantic-settings**
   - What we know: pydantic-settings supports YAML files via a custom `YamlConfigSettingsSource`. The standard approach uses `SettingsConfigDict(yaml_file="config.yaml")`.
   - What's unclear: Whether to use a single `config.yaml` or split into `config.yaml` (DB, source settings) and `tickers.yaml` (ticker universe).
   - Recommendation: Use `pydantic-settings` with `yaml_model_construct()` pattern for Phase 1. If complexity grows, split files.

2. **Test TimescaleDB container approach**
   - What we know: `testcontainers` library supports PostgreSQL with custom images. TimescaleDB images are available on Docker Hub (`timescale/timescaledb`).
   - What's unclear: `testcontainers` 4.x compatibility with TimescaleDB specifically — whether the default `PostgreSQLContainer` class can be configured with the TimescaleDB image and `POSTGRES_PASSWORD` env var.
   - Recommendation: Use `testcontainers.postgres.PostgresContainer("timescale/timescaledb:latest-pg16")`. If this doesn't work, fall back to a simple `docker run` in conftest.py fixtures.

## Validation Architecture

> `workflow.nyquist_validation` is enabled in config.json. Include this section.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio 0.25.x |
| Config file | `pyproject.toml` (tool.pytest.ini_options) |
| Quick run command | `poetry run pytest tests/ -x -q --timeout=60` |
| Full suite command | `poetry run pytest tests/ -v --timeout=120` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DATA-01 | Ingest ticker from yfinance returns normalized rows | integration | `pytest tests/test_ingest/test_yahoo_source.py::test_fetch_and_normalize -x` | ❌ Wave 0 |
| DATA-02 | Normalized schema has correct columns and types | unit | `pytest tests/test_ingest/test_normalize.py -x` | ❌ Wave 0 |
| DATA-03 | Incremental update fetches only from latest+1 | integration | `pytest tests/test_storage/test_incremental.py -x` | ❌ Wave 0 |
| DATA-04 | Gap marker rows inserted for missing trading days | integration | `pytest tests/test_ingest/test_gap_detector.py -x` | ❌ Wave 0 |
| DATA-05 | 15 indicators computed and stored correctly | integration | `pytest tests/test_indicators/test_calculator.py -x` | ❌ Wave 0 |
| DATA-06 | `available_at` timestamp set on every row | integration | `pytest tests/test_storage/test_point_in_time.py -x` | ❌ Wave 0 |
| — | CLI responds to `--help` with all subcommands | integration | `pytest tests/test_cli.py::test_help_output -x` | ❌ Wave 0 |
| — | Database connection via async engine works | integration | `pytest tests/test_storage/test_engine.py -x` | ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** `poetry run pytest tests/ -x -q --timeout=60`
- **Per wave merge:** `poetry run pytest tests/ -v --timeout=120`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps

- [ ] `tests/conftest.py` — Shared fixtures: TimescaleDB container, async engine, session factory
- [ ] `tests/test_storage/test_engine.py` — Engine initialization and teardown
- [ ] `tests/test_ingest/test_yahoo_source.py` — DataSource protocol and yfinance adapter
- [ ] `tests/test_ingest/test_normalize.py` — OHLCV normalization logic
- [ ] `tests/test_ingest/test_gap_detector.py` — Calendar-based gap detection
- [ ] `tests/test_storage/test_incremental.py` — Auto-detect latest date
- [ ] `tests/test_indicators/test_calculator.py` — TA-Lib indicator computation
- [ ] `tests/test_storage/test_point_in_time.py` — `available_at` integrity
- [ ] `tests/test_cli.py` — CLI command parsing
- [ ] Framework install: `poetry add --group dev pytest pytest-asyncio pytest-timeout testcontainers` — if none detected

## Security Domain

> `security_enforcement` is not explicitly set to false, so treat as enabled.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | No user authentication in Phase 1 |
| V3 Session Management | no | No sessions in Phase 1 |
| V4 Access Control | no | Single-user CLI tool, no multi-user access control |
| V5 Input Validation | yes | Pydantic validation of YAML config; ticker string sanitization (uppercase, strip whitespace, max 10 chars) |
| V6 Cryptography | no | No secrets stored; database credentials from YAML config file only |
| V8 Data Protection | yes | Database credentials should use environment variable override; never hardcode passwords in config files |

### Known Threat Patterns for Phase 1 Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| YAML config with hardcoded DB password | Information Disclosure | Use pydantic-settings `Field(validation_alias=...)` with env var override; add `.env` file to `.gitignore` |
| yfinance data as attack vector (unvalidated data) | Tampering | Validate OHLCV numeric ranges (positive prices, reasonable volume); reject NaN/Inf values |
| SQL injection via ticker symbol | Injection | Use SQLAlchemy ORM parameterized queries; never interpolate ticker strings into raw SQL |
| Credentials in log output | Information Disclosure | Configure structlog with an event filter that redacts sensitive keys (password, secret, key) from log output |

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | TimescaleDB container | ✓ | 29.5.2 | — |
| Docker Compose | `docker compose up` | ✓ | v5.1.4 | — |
| Python | Runtime | ✓ | 3.14.0 | — |
| Poetry | Dependency management | ✗ | — | Install via `pip install poetry` |
| pip | Package management | ✓ | 25.2 | — |

**Missing dependencies with no fallback:** None — all required tools are available or installable.

**Missing dependencies with fallback:**
- Poetry (not installed): Install via `pip install poetry==2.4.1` before running `poetry install`. Or alternatively use pip + requirements.txt as immediate fallback (though D-10 locks Poetry).

**TA-Lib C library prerequisite (CRITICAL):**
The underlying TA-Lib C library must be installed before the Python wrapper. On this Windows machine, the MSI installer at `https://github.com/ta-lib/ta-lib/releases/download/v0.6.4/ta-lib-0.6.4-windows-x86_64.msi` must be downloaded and run. This is an environmental prerequisite that blocks `pip install TA-Lib` and must be documented in the plan.

## Sources

### Primary (HIGH confidence)
- [CITED: ta-lib.org/install] — TA-Lib C library installation for Windows, macOS, Linux
- [CITED: github.com/TA-Lib/ta-lib-python] — Python wrapper installation, versions, API
- [CITED: docs.sqlalchemy.org] — SQLAlchemy 2.0 async engine, session patterns
- [CITED: alembic.sqlalchemy.org] — Alembic async migration cookbook
- [CITED: docs.timescale.com] — Hypertable creation, partitioning, chunk intervals
- [CITED: github.com/ranaroussi/yfinance] — yfinance download(), Ticker, rate limiting
- [CITED: github.com/gerrymanoim/exchange_calendars] — Exchange calendars API, XNYS calendar
- [CITED: structlog.org/en/stable] — structlog configuration, processors, JSON rendering
- [VERIFIED: npm registry] — All package versions verified via `pip index versions`

### Secondary (MEDIUM confidence)
- [CITED: github.com/cgohlke/talib-build] — TA-Lib Windows wheel builds (confirms Python 3.14 wheel availability)
- [CITED: github.com/fastapi/typer] — Typer CLI framework documentation
- [CITED: pydantic-docs.helpmanual.io] — Pydantic v2 settings with YAML

### Tertiary (LOW confidence)
- [ASSUMED] exchange_calendars XNYS calendar covers 2026 NYSE holidays correctly — assumes community-maintained data is current. Verified by checking PyPI release date (2026-03-09) which postdates 2026 holiday announcements.
- [ASSUMED] yfinance 1.4.1 works with Python 3.14 — wheel exists on PyPI; no known compatibility issues reported.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all versions verified via `pip index versions`
- Architecture: HIGH — patterns follow documented best practices from library authors
- Pitfalls: HIGH — all derived from documented known issues and verified by community reports
- Environment: HIGH — directly probed with shell commands on target machine

**Research date:** 2026-06-13
**Valid until:** 2026-07-13 (30 days — fast-moving Python ecosystem; TA-Lib and yfinance versions may shift)
