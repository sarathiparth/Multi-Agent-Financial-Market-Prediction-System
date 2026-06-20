---
phase: 01-core-cli
plan: 02
subsystem: database
tags: [sqlalchemy, asyncpg, alembic, timescaledb, hypertable, async]
requires:
  - phase: 01-01
    provides: Project skeleton, pyproject.toml, config/settings.py with DatabaseSettings
provides:
  - SQLAlchemy declarative Base (DeclarativeBase) for all ORM models
  - OhlcvRow model with composite PK (date, ticker) and GapStatus enum (5 values)
  - IndicatorRow wide-schema model with 25 indicator columns + computed_at
  - Async engine singleton (init_engine / close_engine / get_session) via async_sessionmaker
  - Alembic async migration environment (async_engine_from_config, NullPool)
  - Migration 0001 creating market_data and indicators TimescaleDB hypertables
  - Test fixtures (db_container, db_engine, db_session) using testcontainers
affects: [ingestion, indicators, orchestration]
tech-stack:
  added: [asyncpg, SQLAlchemy 2.0 asyncio, Alembic 1.18.4, testcontainers]
  patterns:
    - Singleton async engine + async_sessionmaker per Pattern 1 from RESEARCH.md
    - Composite PK (date, ticker) on all hypertables for TimescaleDB compliance
    - Wide schema for indicators (one column per indicator, nullable Float)
    - point-in-time integrity via server_default=func.now() on available_at
    - Testcontainer-based DB fixtures with pytest-asyncio
key-files:
  created:
    - src/fin_prediction/data/models/base.py
    - src/fin_prediction/data/models/ohlcv.py
    - src/fin_prediction/data/models/indicators.py
    - src/fin_prediction/data/storage/engine.py
    - alembic.ini
    - alembic/env.py
    - alembic/script.py.mako
    - alembic/versions/0001_create_hypertables.py
    - tests/__init__.py
    - tests/conftest.py
  modified: []
key-decisions:
  - "Async engine singleton with async_sessionmaker — no DI framework in Phase 1"
  - "expire_on_commit=False on session factory to avoid detached instance errors in async context"
  - "Migration uses sa.Enum for status column (not String) for type safety in DB"
  - "Test container uses Base.metadata.create_all/drop_all per test (not Alembic migration) for speed"
patterns-established:
  - "All DB models inherit from DeclarativeBase with no naming convention"
  - "All hypertables use composite PK (date, ticker) including partition column"
  - "engine.py singleton pattern: init_engine at startup, get_session for DI, close_engine at shutdown"
requirements-completed: [DATA-02, DATA-03, DATA-06]
duration: 18min
completed: 2026-06-13
---

# Phase 1 Plan 02: SQLAlchemy Models, Async Engine, and Alembic Hypertable Migrations

**SQLAlchemy 2.0 async ORM models (OhlcvRow, IndicatorRow, GapStatus), async engine singleton with async_sessionmaker, Alembic async migration environment creating market_data and indicators TimescaleDB hypertables with composite PKs, plus testcontainer-based test fixtures**

## Performance

- **Duration:** 18 min
- **Started:** 2026-06-13T08:07:53Z
- **Completed:** 2026-06-13T08:25:00Z
- **Tasks:** 3
- **Files created:** 11

## Accomplishments

- Created SQLAlchemy declarative `Base` class and `OhlcvRow` model with composite PK `(date, ticker)` mapped to the `market_data` hypertable, `GapStatus` enum (5 values: PRESENT, WEEKEND, HOLIDAY, SOURCE_UNAVAILABLE, DATA_GAP), and `available_at` timestamp for point-in-time integrity (D-06)
- Created `IndicatorRow` wide-schema model with 25 indicator columns across all 15 required indicators, nullable Float, composite PK `(date, ticker)`, mapped to `indicators` hypertable (D-03, D-23)
- Implemented async engine singleton module (`engine.py`) with `init_engine()` (singleton, pool_size=10, max_overflow=20, pool_pre_ping=True, pool_recycle=3600), `close_engine()` (dispose), and `get_session()` (async context manager with RuntimeError guard)
- Configured Alembic async migration environment (`alembic/init` async-compatible) with `async_engine_from_config`, `NullPool`, and `run_async_migrations()`
- Created migration 0001 that creates both `market_data` and `indicators` hypertables via `op.create_table()` with composite PKs and converts them via `SELECT create_hypertable()` with 7-day chunk intervals
- Created test fixtures (`conftest.py`) with `db_container` (TimescaleDB testcontainer or Docker Compose fallback), `db_engine` (disposable async engine), and `db_session` (schema create/drop per test)

## Task Commits

Each task was committed atomically:

1. **Task 1: SQLAlchemy Base, OhlcvRow model, GapStatus enum** - `88e1cca`
2. **Task 2: Async engine, session factory, IndicatorRow model** - `8f4d93a`
3. **Task 3: Alembic async migration environment and first migration** - `a00e866`

**Plan metadata:** TBD (final docs commit)

## Files Created

- `src/fin_prediction/data/models/base.py` - SQLAlchemy DeclarativeBase
- `src/fin_prediction/data/models/ohlcv.py` - OhlcvRow model + GapStatus enum
- `src/fin_prediction/data/models/indicators.py` - IndicatorRow wide-schema model
- `src/fin_prediction/data/storage/engine.py` - async engine singleton (init_engine, close_engine, get_session)
- `alembic.ini` - Alembic async config with asyncpg URL
- `alembic/__init__.py` - Alembic package marker
- `alembic/env.py` - Async migration environment
- `alembic/script.py.mako` - Standard migration template
- `alembic/versions/0001_create_hypertables.py` - Creates market_data and indicators hypertables
- `tests/__init__.py` - Test package marker
- `tests/conftest.py` - TimescaleDB testcontainer fixtures

## Decisions Made

- **Async engine singleton pattern**: Module-level `engine` and `session_factory` variables with `init_engine()` / `close_engine()` / `get_session()` — no DI framework in Phase 1
- **expire_on_commit=False**: Prevents detached instance errors in async context
- **sa.Enum for status in migration**: The migration uses `sa.Enum('present', ..., name='gap_status')` instead of String for DB-level type safety, matching the model's Python `GapStatus` enum
- **Base.metadata.create_all in tests**: Test fixtures use `metadata.create_all`/`drop_all` per test instead of running full Alembic migrations — faster test cycles
- **Composite PK (date, ticker) on both tables**: Required by TimescaleDB — partition column must be part of any unique/PK constraint (Pitfall 3 mitigation)
- **server_default=func.now() on available_at/computed_at**: Ensures timestamps are set by the database at INSERT time, not by the application, for point-in-time integrity
- **NullPool in Alembic migrations**: Prevents connection pooling issues during migration execution (Pitfall 5 mitigation)

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

- Poetry was not in PATH — used full path `C:\Users\sarat\AppData\Roaming\Python\Python314\Scripts\poetry.exe`
- Project's `database` settings model doesn't have an `echo` field, so `getattr(settings.database, 'echo', False)` was used as a safe fallback
- Python stderr output from native commands is treated as errors by PowerShell — worked around by writing verification scripts to temp files and running them via `poetry run python <script>`
- Indicator column count in the model is 25 (not 28 as stated in the plan's note), matching the exact column list in the plan's action section — the action list is authoritative

## User Setup Required

None — no external service configuration required for this plan.

## Next Phase Readiness

- Data models are ready for ingestion layer (Plan 01-03)
- Async engine is ready for Repository pattern (Plan 01-04)
- Alembic migration environment is ready for future schema changes
- Test fixtures ready for integration tests in subsequent plans

---
*Phase: 01-core-cli*
*Completed: 2026-06-13*
## Self-Check: PASSED

All 11 created files verified present. All 3 commits verified in git log.
No missing files or commits.
