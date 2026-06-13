---
phase: 01-core-cli
plan: 03
subsystem: ingestion
tags: [yfinance, datasource-protocol, typer-cli, rate-limiting, exponential-backoff, asyncpg, repository-pattern]

requires:
  - phase: 01-02
    provides: SQLAlchemy models (OhlcvRow, GapStatus), async engine, Alembic migrations, settings

provides:
  - DataSource Protocol for pluggable market data adapters
  - YahooFinance adapter with rate limiting and exponential backoff retry
  - Repository layer for OhlcvRow CRUD with idempotent upsert
  - Ingestion pipeline with per-ticker transactions and auto-detect incremental fetch
  - Typer CLI with `ingest` subcommand
  - Wired stubs for gap detection (Plan 04) and indicator computation (Plan 05)

affects: [04-gap-detection, 05-indicator-computation, 02-orchestration]

tech-stack:
  added: [typer, rich, yfinance]
  patterns:
    - "Protocol-based DataSource interface for source abstraction"
    - "Per-ticker transaction isolation with commit/rollback"
    - "Sequential ingestion with rate limiting between tickers"
    - "Auto-detect latest date for incremental updates"
    - "Typer CLI with subcommand modules separated from app definition"

key-files:
  created:
    - src/fin_prediction/data/ingest/datasource.py
    - src/fin_prediction/data/ingest/yahoo_source.py
    - src/fin_prediction/data/ingest/ingestion.py
    - src/fin_prediction/data/ingest/gap_detector.py
    - src/fin_prediction/data/indicators/calculator.py
    - src/fin_prediction/data/storage/repository.py
    - src/fin_prediction/cli/app.py
    - src/fin_prediction/cli/ingest_cmd.py
    - tests/test_ingestion.py
  modified:
    - src/fin_prediction/__main__.py

key-decisions:
  - "normalize_ohlcv lives in datasource.py alongside the Protocol for colocation with the column contract"
  - "Ingestion uses sequential loop (not asyncio.gather) to respect rate limits"
  - "store_ohlcv_rows calls commit internally for clean per-ticker transaction semantics"
  - "Typer app uses @app.callback() to force proper subcommand group structure"
  - "Gap detector and indicator calculator imported and wired as no-op stubs ready for replacement"

patterns-established:
  - "DataSource Protocol: async def fetch_history(ticker, start, end) -> pd.DataFrame"
  - "Repository pattern: first arg is always AsyncSession for transaction injection"
  - "Ingestion pipeline: auto-detect → fetch → normalize → store → gap-detect → indicators"
  - "CLI subcommand module: standalone function registered via app.command() in app.py"

requirements-completed: [DATA-01, DATA-02, DATA-03]

duration: 25min
completed: 2026-06-13
---

# Phase 1 Plan 3: Walking Skeleton Ingestion Pipeline Summary

**yfinance-to-TimescaleDB ingestion pipeline with DataSource Protocol, YahooFinance adapter (rate-limited + exponential backoff), repository CRUD layer, and `fin-prediction ingest` Typer CLI subcommand**

## Performance

- **Duration:** 25 min
- **Started:** 2026-06-13T08:05:00Z
- **Completed:** 2026-06-13T08:30:00Z
- **Tasks:** 3
- **Files modified:** 10

## Accomplishments

- DataSource typing.Protocol with `fetch_history()` signature — enables adding alternative data sources (Polygon, Alpha Vantage) without refactoring ingestion
- YahooFinanceSource with reusable requests.Session (D-29), configurable rate limiting (D-28), and exponential backoff retry (1s, 2s, 4s) with max_retries cap (D-32)
- `normalize_ohlcv()` converts yfinance DataFrame -> sorted list of lowercase dicts, drops Dividends/Stock Splits, skips NaN rows with structlog warning
- Repository layer: `store_ohlcv_rows` (idempotent via `ON CONFLICT DO NOTHING`), `get_latest_date`, `get_ticker_coverage`, `count_gaps`, `store_gap_markers`
- Ingestion pipeline: `run_ingestion()` orchestrates per-ticker processing with auto-detect latest date (D-24), 2-year backfill for new tickers (D-25), current day fetch (D-27), per-ticker transactions (D-31)
- Gap detection stub (returns `[]`) and indicator computation stub (returns `0`) wired inline — ready for Plans 04 and 05
- Typer CLI app with `@app.callback()` forcing proper subcommand group; `ingest` subcommand loads Settings, parses `--tickers`, `--backfill`, `--config` options, displays Rich results table, exits code 1 on failures (D-33)
- `__main__.py` calls `configure_logging()` before `app()`
- 6 test stubs passing (1 integration test skipped — requires TimescaleDB container)

## Task Commits

Each task was committed atomically:

1. **Task 1: DataSource Protocol, YahooFinance adapter, repository layer** - `6f5bc25` (feat)
2. **Task 2: Ingestion pipeline with per-ticker transactions and stub modules** - `c1a4ce6` (feat)
3. **Task 3: Typer CLI app, ingest subcommand, __main__ entry point, test stubs** - `88fbc3a` (feat)

## Files Created/Modified

### Created
- `src/fin_prediction/data/ingest/datasource.py` - DataSource Protocol (typing.Protocol) and normalize_ohlcv() helper
- `src/fin_prediction/data/ingest/yahoo_source.py` - YahooFinanceSource with rate limiting, exponential backoff, reusable requests.Session
- `src/fin_prediction/data/ingest/ingestion.py` - IngestResult dataclass, run_ingestion() orchestrator, _ingest_single_ticker() per-ticker tx handler
- `src/fin_prediction/data/ingest/gap_detector.py` - No-op stub returning empty list (real impl Plan 04)
- `src/fin_prediction/data/indicators/calculator.py` - No-op stub returning 0 (real impl Plan 05)
- `src/fin_prediction/data/storage/repository.py` - CRUD: store_ohlcv_rows, get_latest_date, get_ticker_coverage, count_gaps, store_gap_markers
- `src/fin_prediction/cli/app.py` - Typer app with callback and subcommand registration
- `src/fin_prediction/cli/ingest_cmd.py` - `fin-prediction ingest` CLI command with Rich table output
- `tests/test_ingestion.py` - 7 test stubs (6 pass, 1 skipped for integration)

### Modified
- `src/fin_prediction/__main__.py` - Replaced placeholder with configure_logging() + app() call

## Decisions Made

- **normalize_ohlcv in datasource.py** — Colocated with the DataSource Protocol since the function's contract mirrors the Protocol's column expectations. Reduces cognitive load: one file to understand the data contract.
- **Sequential ingestion loop** — Uses simple `for ticker in tickers` with `asyncio.sleep(delay)` between iterations instead of `asyncio.gather()`. Respects rate limits deterministically; gather with separate sessions would risk batch-rate-limiting.
- **store_ohlcv_rows calls commit** — The plan says `session.commit()` after insert, so the repository function commits. This gives clean per-ticker commit semantics and makes the function standalone usable.
- **Typer @app.callback()** — Required to prevent Typer's single-command optimization from flattening `ingest` into the app's own command. Without it, `python -m fin_prediction ingest --tickers AAPL` fails with "unexpected extra argument".
- **Gap detector and calculator wired at module level** — Imported directly in `ingestion.py` rather than injected via DI. Phase 1 simplicity; can be refactored to DI when Plans 04-05 replace the stubs.

## Deviations from Plan

None — plan executed exactly as written.

### Known Stubs

The following are intentional stubs per the plan, to be replaced in subsequent phases:

| Stub | File | Reason |
|------|------|--------|
| `detect_and_mark_gaps()` returns `[]` | `gap_detector.py` | Real implementation in Plan 04 using exchange_calendars |
| `compute_and_store_indicators()` returns `0` | `indicators/calculator.py` | Real implementation in Plan 05 using TA-Lib |

## Issues Encountered

- **Typer single-command optimization** — When a Typer app has only one registered command and no callback, Typer flattens the command structure and treats the single command as the app's main command. Adding `@app.callback()` forces proper subcommand group behavior, making `fin-prediction ingest` work as expected.
- **pytest-timeout not installed** — `pyproject.toml` lists `pytest-timeout` in dev dependencies but it's not installed. pytest emits a warning about unknown config option `timeout`. Not blocking — the config option is ignored gracefully.

## Threat Surface

No new security-relevant surface introduced beyond what the plan's threat model covers:
- T-03-01 (Tampering): `normalize_ohlcv` validates and skips NaN rows with structlog warning
- T-03-02 (Injection): All DB queries use SQLAlchemy ORM parameterized queries (`where(OhlcvRow.ticker == ticker)`)
- T-03-03 (Info Disclosure): structlog redaction already configured in Phase 1-01 logging module
- T-03-04 (Tampering): Max retries capped at 3 with structured error logging

## Self-Check: PASSED

- [x] All 10 files created/modified verified on disk
- [x] All 3 task commits verified in git log
- [x] CLI help displays `ingest` subcommand
- [x] CLI `ingest --help` shows tickers, backfill, config options
- [x] `__main__.py` calls `configure_logging()` before `app()`
- [x] 6/7 test stubs passing (1 integration skipped)

## Next Phase Readiness

- Walking skeleton ingestion pipeline complete — user can run `fin-prediction ingest --tickers AAPL`
- Gap detection and indicator computation wired as importable stubs — Plans 04 and 05 can replace implementations
- Repository layer provides complete CRUD interface for subsequent phases
- CLI structure ready for additional subcommands (quality-report in future phases)

---

*Phase: 01-core-cli*
*Plan: 03*
*Completed: 2026-06-13*
