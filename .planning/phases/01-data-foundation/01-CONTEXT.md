# Phase 1: Data Foundation — Context

**Gathered:** 2026-06-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Reliably ingest, normalize, store, and verify financial market data with full point-in-time integrity for a configurable ticker universe. Covers DATA-01 through DATA-06.

</domain>

<decisions>
## Implementation Decisions

### Database and Storage
- **D-01:** TimescaleDB (PostgreSQL extension) — deployed via Docker for local development
- **D-02:** Single hypertable for all tickers — partitioned by time with ticker as partition dimension
- **D-03:** Separate hypertable for stored technical indicators
- **D-04:** SQLAlchemy with asyncpg driver for Python-database connection
- **D-05:** Alembic for database schema migrations
- **D-06:** Row-level `available_at` timestamp on each OHLCV row for point-in-time integrity

### Project Structure
- **D-07:** Monorepo with `src/` layout — `src/fin_prediction/` as the main package
- **D-08:** Dedicated `data/` sub-package with subpackages: `ingest/`, `storage/`, `indicators/`, `models/`
- **D-09:** YAML configuration files for ticker universe, data source, and database settings
- **D-10:** Poetry for Python dependency management
- **D-11:** pytest with a test TimescaleDB container for integration tests
- **D-12:** structlog for structured JSON logging

### Missing Data Handling
- **D-13:** Gap marker rows with status enum (`present`, `weekend`, `holiday`, `source_unavailable`, `data_gap`) — inserted during ingestion when expected data is absent
- **D-14:** `exchange_calendars` library for trading calendar data (holidays, early closes, trading hours)
- **D-15:** Source failures marked as `source_unavailable` — retried on next ingestion run
- **D-16:** Gap detection runs inline during ingestion (not as a separate validation step)
- **D-17:** Full-day granularity only — no intraday data handling in Phase 1
- **D-18:** CLI quality report command showing coverage %, gap count, and date ranges per ticker

### Indicator Computation
- **D-19:** TA-Lib for indicator computation
- **D-20:** 15 indicators: mandatory 10 (RSI, MACD, Bollinger Bands, SMA, EMA, ADX, Stochastic, OBV, ATR, Ichimoku) + 5 more (ROC, CCI, Williams %R, VWAP, Keltner Channels)
- **D-21:** Indicators computed on ingestion and stored in the separate indicators hypertable (never recomputed on query in Phase 1)
- **D-22:** Fixed minimum 250 trading days of OHLCV data required before computing indicators
- **D-23:** Wide table schema in indicators hypertable (one column per indicator, one row per ticker per day)

### Incremental Updates
- **D-24:** Auto-detect latest available date per ticker from database — fetch from (latest + 1) to today
- **D-25:** Default 2 years of historical data fetched on initial backfill for new tickers
- **D-26:** CLI command (`fin-prediction ingest`) for triggering ingestion — no automated scheduler in V1 (can be added externally via cron)
- **D-27:** Fetch whatever yfinance returns for the current day rather than skipping pre-market hours

### yfinance Integration
- **D-28:** Rate-limited with 3-5 second delays between ticker requests to avoid API limits
- **D-29:** Reusable `requests.Session` with custom User-Agent header

### Data Source Abstraction
- **D-30:** Abstract `DataSource` interface via `typing.Protocol` — yfinance adapter as the first implementation. Enables adding alternative sources later without refactoring ingestion.

### Error Handling and Resilience
- **D-31:** Per-ticker database transactions — failed tickers roll back individually without affecting other tickers
- **D-32:** Exponential backoff retry (1s, 2s, 4s) with max 3 retries per ticker fetch
- **D-33:** Structured JSON run log with non-zero exit code on any failure — each ticker's result (success/skip/fail/reason) recorded

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project Definition
- `.planning/ROADMAP.md` — Phase 1 goal, success criteria, and phase boundaries
- `.planning/REQUIREMENTS.md` — DATA-01 through DATA-06 requirements with full detail
- `.planning/PROJECT.md` — Project constraints, context, and out-of-scope items

### Phase Context
- `.planning/phases/01-data-foundation/01-CONTEXT.md` — This file (all decisions above)

No external specs or ADRs exist yet — requirements are fully captured in the documents above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
No existing code — greenfield project. All Phase 1 code will be the first code in the repository.

### Established Patterns
No existing patterns — this phase establishes the foundational patterns (project structure, database access, configuration, logging) that all subsequent phases will follow.

### Integration Points
Phase 2 (Orchestration Foundation) will consume the data layer via the `src/fin_prediction/data/` package. Phase 3 (Technical Analysis Agent) will use the indicators data. The `DataSource` protocol and storage models define the API contract.

</code_context>

<specifics>
## Specific Ideas

No specific references or examples discussed — open to standard approaches consistent with the decisions above.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 1-Data Foundation*
*Context gathered: 2026-06-13*
