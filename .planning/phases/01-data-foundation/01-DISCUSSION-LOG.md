# Phase 1: Data Foundation — Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-13
**Phase:** 1-Data Foundation
**Areas discussed:** Database and Storage, Project Structure, Missing Data Handling, Indicator Computation, Incremental Updates, yfinance Integration Details, Data Source Abstraction, Error Handling and Resilience

---

## Database and Storage

| Option | Description | Selected |
|--------|-------------|----------|
| TimescaleDB | PostgreSQL extension — relational integrity, full SQL, hybrid row/columnar | ✓ |
| DuckDB | Embedded OLAP, zero-infra, excellent for analytical queries | |
| SQLite | Simplest, embedded, no server | |
| InfluxDB | Purpose-built TSDB, great for write throughput | |

**User's choice:** TimescaleDB
**Notes:** Docker for local deployment

| Option | Description | Selected |
|--------|-------------|----------|
| Single hypertable for all tickers | One table with ticker column + time column | ✓ |
| One hypertable per ticker | Separate table per ticker | |

**User's choice:** Single hypertable for all tickers

| Option | Description | Selected |
|--------|-------------|----------|
| Separate hypertable for indicators | Dedicated indicators table linked to OHLCV rows | ✓ |
| Same hypertable with indicator columns | Add columns for each indicator on OHLCV table | |
| Materialized views (continuous aggregates) | TimescaleDB continuous aggregates | |

**User's choice:** Separate hypertable for indicators

| Option | Description | Selected |
|--------|-------------|----------|
| Local install via Docker | PostgreSQL + TimescaleDB in Docker container | ✓ |
| Managed cloud | Timescale Cloud / Aiven | |
| Local PostgreSQL install | Native install + TimescaleDB extension | |

**User's choice:** Local install via Docker

| Option | Description | Selected |
|--------|-------------|----------|
| SQLAlchemy + asyncpg | Full ORM with async support | ✓ |
| psycopg2 direct | Direct PostgreSQL connection | |
| asyncpg directly | Async-only, fastest PostgreSQL driver | |

**User's choice:** SQLAlchemy + asyncpg

| Option | Description | Selected |
|--------|-------------|----------|
| Alembic | Standard for SQLAlchemy | ✓ |
| Plain SQL migration files | Hand-written SQL files | |

**User's choice:** Alembic

| Option | Description | Selected |
|--------|-------------|----------|
| Row-level availability timestamp | Each OHLCV row has available_at | ✓ |
| Separate availability audit table | Separate tracking table | |
| Temporal tables (bitemporal) | Both valid_time and transaction_time | |

**User's choice:** Row-level availability timestamp

---

## Project Structure

| Option | Description | Selected |
|--------|-------------|----------|
| Monorepo with src/ layout | Single repo with src/fin_prediction/ main package | ✓ |
| Monorepo with flat package | fin_prediction/ at root level | |

**User's choice:** Monorepo with src/ layout

| Option | Description | Selected |
|--------|-------------|----------|
| Dedicated data/ package | src/fin_prediction/data/ with subpackages | ✓ |
| Flat fin_prediction/ with modules | data_ingest.py, storage.py at top level | |

**User's choice:** Dedicated data/ package

| Option | Description | Selected |
|--------|-------------|----------|
| YAML config files | config.yaml with ticker list, DB URL, source settings | ✓ |
| Environment variables + .env | All config via env vars | |
| Python config.py | Plain Python config classes | |

**User's choice:** YAML config files

| Option | Description | Selected |
|--------|-------------|----------|
| Poetry | Modern Python packaging + dependency resolver | ✓ |
| pip + requirements.txt | Simple and universal | |
| uv | Fast Rust-based package manager | |

**User's choice:** Poetry

| Option | Description | Selected |
|--------|-------------|----------|
| pytest with test database | Spin up TimescaleDB container for integration tests | ✓ |
| pytest with mock DB | Mock database calls for unit tests | |
| Hybrid | Unit tests + containerized integration tests | |

**User's choice:** pytest with test database

| Option | Description | Selected |
|--------|-------------|----------|
| structlog | Structured JSON logging | ✓ |
| Standard logging module | Python's built-in logging | |

**User's choice:** structlog

---

## Missing Data Handling

| Option | Description | Selected |
|--------|-------------|----------|
| Gap marker rows | Placeholder rows with NULL values + status column | ✓ |
| Separate gaps/availability table | ticker_availability table tracking date ranges | |
| Calendar-based expected dates | Trading calendar compared against actual data | |

**User's choice:** Gap marker rows

| Option | Description | Selected |
|--------|-------------|----------|
| Status enum column | 'present', 'weekend', 'holiday', 'source_unavailable', 'data_gap' | ✓ |
| Boolean flags | Multiple boolean columns per gap type | |

**User's choice:** Status enum column

| Option | Description | Selected |
|--------|-------------|----------|
| exchange_calendars library | Python library with built-in exchange calendars | ✓ |
| Custom calendar config | Manually define holidays in YAML | |
| Infer from data patterns | Detect gaps algorithmically | |

**User's choice:** exchange_calendars library

| Option | Description | Selected |
|--------|-------------|----------|
| Mark source_unavailable, retry next run | Insert marker rows, retry on next cycle | ✓ |
| Queue and retry within session | Retry with exponential backoff same session | |
| Skip silently | Move on (violates DATA-04) | |

**User's choice:** Mark source_unavailable, retry on next run

| Option | Description | Selected |
|--------|-------------|----------|
| During ingestion | Compare expected vs actual dates as data is inserted | ✓ |
| Separate validation pipeline | Ingestion inserts, validate step runs after | |

**User's choice:** During ingestion

| Option | Description | Selected |
|--------|-------------|----------|
| Full-day granularity only | Daily data — day is present or marked gap | ✓ |
| Partial-day markers in status | Support status=partial with note | |

**User's choice:** Full-day granularity only

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, CLI command or API | Report coverage %, gap count, date ranges | ✓ |
| Store stats in DB, query on demand | Coverage stats stored during ingestion | |
| Not needed currently | Minimal V1 | |

**User's choice:** Yes, CLI command or API

---

## Indicator Computation

| Option | Description | Selected |
|--------|-------------|----------|
| TA-Lib | C-optimized, industry standard | ✓ |
| pandas-ta | Pure Python, comprehensive coverage | |
| ta | Lightweight pure-Python library | |

**User's choice:** TA-Lib

| Option | Description | Selected |
|--------|-------------|----------|
| Momentum + Volume + Volatility | ROC, CCI, Williams %R, VWAP, Keltner Channels | ✓ |
| More momentum and trend | ROC, CCI, Williams %R, Trix, Parabolic SAR | |
| Volume-weighted and money flow | MFI, VWAP, Ease of Movement, Volume Price Trend, Klinger | |

**User's choice:** ROC, CCI, Williams %R, VWAP, Keltner Channels

| Option | Description | Selected |
|--------|-------------|----------|
| Compute on ingestion, store results | Indicators computed when new data arrives | ✓ |
| Compute on demand, cache results | Compute from raw OHLCV when queried | |
| Hybrid | Compute on ingestion + recompute on request | |

**User's choice:** Compute on ingestion, store results

| Option | Description | Selected |
|--------|-------------|----------|
| Fixed minimum lookback | 250 trading days before computing indicators | ✓ |
| Compute with available data | Mark early values as 'stabilizing' | |

**User's choice:** Fixed minimum lookback period (250 days)

| Option | Description | Selected |
|--------|-------------|----------|
| Wide table: one column per indicator | Columns: ticker, timestamp, rsi, macd, bb_upper, etc. | ✓ |
| Long table: indicator type as dimension | Columns: ticker, timestamp, indicator_name, value | |

**User's choice:** Wide table schema

---

## Incremental Updates

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-detect from database | Query latest date per ticker, fetch forward | ✓ |
| Configurable date range | YAML config specifies from_date/to_date | |
| Combined | Auto-detect with manual override for backfill | |

**User's choice:** Auto-detect from database

| Option | Description | Selected |
|--------|-------------|----------|
| Fetch ~2 years by default | 2 years daily OHLCV, configurable per ticker | ✓ |
| Fetch all available history | Max ~10 years for most tickers | |
| Fetch 1 year | Just enough for indicator lookback | |

**User's choice:** Fetch ~2 years by default

| Option | Description | Selected |
|--------|-------------|----------|
| CLI command | fin-prediction ingest [--tickers AAPL,MSFT] | ✓ |
| Scheduled via cron | Automated daily run | |
| Both | CLI command + optional scheduling | |

**User's choice:** CLI command

| Option | Description | Selected |
|--------|-------------|----------|
| Skip today, mark as pending | Don't fetch today until available | |
| Fetch whatever is available | Use partial current-day data if available | ✓ |

**User's choice:** Fetch whatever is available

---

## yfinance Integration Details

| Option | Description | Selected |
|--------|-------------|----------|
| Rate-limited with delays | 3-5 second delay between ticker requests | ✓ |
| Auto-retry on 429 | Fast requests, exponential backoff on 429 | |
| No throttling | Fastest but highest risk of rate limits | |

**User's choice:** Rate-limited with delays

| Option | Description | Selected |
|--------|-------------|----------|
| Reusable session with headers | requests.Session with custom User-Agent | ✓ |
| Default yfinance behavior | Let yfinance handle connections internally | |

**User's choice:** Reusable session with headers

---

## Data Source Abstraction

| Option | Description | Selected |
|--------|-------------|----------|
| Abstract now | DataSource ABC/protocol with yfinance adapter | ✓ |
| Direct yfinance for V1 | Call yfinance directly, abstract later | |

**User's choice:** Abstract now

| Option | Description | Selected |
|--------|-------------|----------|
| Protocol class (typing.Protocol) | Structural typing, no inheritance required | ✓ |
| Abstract base class (ABC) | Explicit abstract methods via abc.ABC | |

**User's choice:** Protocol class

---

## Error Handling and Resilience

| Option | Description | Selected |
|--------|-------------|----------|
| Per-ticker transactions | Each ticker in its own DB transaction | ✓ |
| All-or-nothing transaction | Single transaction for all tickers | |
| No transactions, log errors | Insert each ticker as it arrives | |

**User's choice:** Per-ticker transactions

| Option | Description | Selected |
|--------|-------------|----------|
| Exponential backoff, max 3 retries | 1s, 2s, 4s backoff | ✓ |
| Single retry then skip | One immediate retry | |
| No retry, log and skip | Log error and skip | |

**User's choice:** Exponential backoff, max 3 retries

| Option | Description | Selected |
|--------|-------------|----------|
| Structured run log + exit code | Detailed JSON log of each ticker's result | ✓ |
| Summary printed to console | Simple human-readable summary | |
| Both summary and detailed log | Print summary, write detailed log to file | |

**User's choice:** Structured run log + exit code

## Deferred Ideas

None — discussion stayed within phase scope.
