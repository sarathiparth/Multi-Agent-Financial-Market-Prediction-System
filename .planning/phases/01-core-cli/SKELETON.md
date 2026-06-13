# Walking Skeleton — Multi-Agent Financial Market Prediction System

**Phase:** 1
**Generated:** 2026-06-13

## Capability Proven End-to-End

A user can run `poetry run fin-prediction ingest --tickers AAPL` on a configured machine, which loads YAML config, fetches daily OHLCV data from yfinance, normalizes it, and stores it in a TimescaleDB hypertable with `available_at` point-in-time timestamps. The user then runs `poetry run fin-prediction quality-report --tickers AAPL` and sees coverage percentage, date ranges, and gap marker counts for the ingested ticker.

## Architectural Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Framework | Typer CLI + Rich | Type-hint driven CLI with auto-generated help; Rich for colored tables and progress bars |
| Data layer | TimescaleDB via Docker + SQLAlchemy async + asyncpg | Hypertables for time-series OHLCV data; SQLAlchemy 2.0 async for non-blocking DB access; asyncpg for fastest async PG driver |
| Time-series storage | Two hypertables: `market_data` (OHLCV), `indicators` (wide schema) | Single OHLCV table per D-02; separate indicators table per D-03; `(date, ticker)` composite PK per TimescaleDB requirements |
| Schema migrations | Alembic async template (`alembic init -t async`) | Version-controlled schema evolution; async-compatible env.py |
| Indicator computation | TA-Lib (C-optimized, 15 indicators) | 150+ indicator library, battle-tested since 2001; 0.6.8 wheel for Python 3.14 on Windows x64 |
| Market data source | yfinance with DataSource Protocol abstraction | yfinance for initial source; Protocol class enables swapping to alternative sources later without refactoring ingestion |
| Missing data | Gap marker rows with status enum | `present`, `weekend`, `holiday`, `source_unavailable`, `data_gap` statuses; inline detection during ingestion |
| Trading calendars | exchange_calendars (XNYS) | Maintains 50+ exchange calendars with holidays, early closes. No manual holiday list maintenance |
| Configuration | YAML files + Pydantic v2 | Validated, typed config; env var override for secrets |
| Logging | structlog (structured JSON) | Processor pipeline; async-safe contextvars; production JSON + dev console output |
| Dependency management | Poetry | Locked dependencies via poetry.lock; reproducible builds |
| Package layout | `src/fin_prediction/` monorepo | Standard src-layout prevents import confusion; dedicated sub-packages per domain |
| Parallelism | Per-ticker transactions with asyncio | Isolated failures via per-ticker DB transactions; independent sessions for concurrent tickers |
| Point-in-time integrity | Row-level `available_at` timestamp | Every OHLCV row records when it was first stored; never updated in place — new data gets new timestamp |
| CLI entry point | `python -m fin_prediction` as `fin-prediction` | Poetry scripts entry; Typer multi-command app with `ingest` and `quality-report` subcommands |

## Stack Touched in Phase 1

- [x] Project scaffold (pyproject.toml, Poetry, package layout, __init__ files)
- [x] Docker Compose for TimescaleDB (docker-compose.yml)
- [x] Configuration loading (YAML → Pydantic settings)
- [x] Database — OHLCV model + migration creates hypertable (one real write)
- [x] Database — Query latest date, store rows, quality report (one real read)
- [x] Data Source — yfinance adapter fetches OHLCV (one real external API)
- [x] CLI — `ingest` command stores data end-to-end
- [x] CLI — `quality-report` command reads and displays coverage
- [x] Gap detection — exchange_calendars identifies missing trading days
- [x] Indicator computation — TA-Lib computes 15 indicators on ingestion
- [x] Point-in-time — `available_at` timestamp on every OHLCV row

## Out of Scope (Deferred to Later Slices)

- Automated scheduler / cron-based ingestion — Phase 1 CLI is manual trigger only
- Intraday data — Full-day granularity only
- Alternative data sources beyond yfinance — Protocol is ready but no 2nd adapter
- Agent orchestration — Phase 2 (LangGraph state machine, blackboard, model routing)
- Technical analysis agent reports — Phase 3 (structured signal reports from indicators)
- Sentiment analysis — Phase 4 (FinBERT, news APIs)
- Ensemble predictions — Phase 5 (weighted voting)
- Backtesting — Phase 6 (walk-forward validation, CPCV)
- REST API or web dashboard — v2 features
- Real-time trading execution — Out of scope permanently
- Brokerage API integration — Out of scope permanently

## Subsequent Slice Plan

- Phase 2: Orchestration Foundation — LangGraph state machine, blackboard, model router for multi-agent prediction cycles
- Phase 3: Technical Analysis Agent — Deterministic indicator analysis with structured signal reports
- Phase 4: Sentiment Analysis Agent — Financial news sentiment via FinBERT
- Phase 5: Ensemble Engine — Correlation-penalized weighted voting with audit trail
- Phase 6: Backtesting Framework — Walk-forward validation with CPCV and risk assessment

## Phase 1 Plan Sequence

| Plan | Wave | Objective |
|------|------|-----------|
| 01-01 | 1 | Project scaffold, Docker Compose, config loading, logging |
| 01-02 | 2 | SQLAlchemy models, async engine, Alembic migrations, test fixture |
| 01-03 | 3 | DataSource protocol, yfinance adapter, repository, CLI ingest command |
| 01-04 | 4 | Gap detection via exchange_calendars wired into ingestion |
| 01-05 | 4 | TA-Lib indicator computation (15 indicators) wired into ingestion |
| 01-06 | 5 | Quality report CLI command showing coverage and gap statistics |
