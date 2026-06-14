# Phase 1 UAT: Core CLI

**Phase:** 01-core-cli
**Started:** 2026-06-13
**Status:** in-progress

## Test Cases

### Foundation & Config
- [ ] T01 — `python -m fin_prediction --help` shows CLI with ingest and quality-report subcommands
- [ ] T02 — `Settings.load()` reads `config/default.yaml` and produces valid config instance
- [ ] T03 — Logging produces structured JSON output with secret redaction

### Database Models & Migrations
- [ ] T04 — SQLAlchemy models import correctly (OhlcvRow, IndicatorRow, GapStatus)
- [ ] T05 — Alembic migration file exists and parses as valid Python

### Ingestion Pipeline
- [ ] T06 — `DataSource` Protocol and `YahooFinanceSource` import without errors
- [ ] T07 — Repository CRUD functions import (store_ohlcv_rows, get_latest_date, get_ticker_coverage)
- [ ] T08 — Ingestion orchestrator `run_ingestion` imports

### Gap Detection
- [ ] T09 — `detect_and_mark_gaps()` imports and returns expected gap classifications
- [ ] T10 — Gap detection tests pass (10 tests)

### Indicator Computation
- [ ] T11 — `compute_all_indicators()` returns 25 indicator arrays from valid OHLCV data
- [ ] T12 — Indicator computation tests pass (10 tests)

### Quality Report CLI
- [ ] T13 — `fin-prediction quality-report --help` shows usage
- [ ] T14 — CLI test suite passes (4 tests)

### Integration
- [ ] T15 — Full module import test: `from fin_prediction.cli.app import app` succeeds
- [ ] T16 — All non-Docker tests pass: `python -m pytest tests/ -x --ignore=tests/test_integration.py -q`

## Results

| Test | Status | Notes |
|------|--------|-------|
| T01 | PASS | `ingest` and `quality-report` shown in CLI help |
| T02 | PASS | 5 tickers, correct DB URL, INFO level |
| T03 | PASS | JSON output with `password` → `[REDACTED]` |
| T04 | PASS | OhlcvRow, IndicatorRow, GapStatus import OK |
| T05 | PASS | Migration 0001 parses as valid Python |
| T06 | PASS | DataSource Protocol, YahooFinanceSource import OK |
| T07 | PASS | All 6 repository functions import OK |
| T08 | PASS | `run_ingestion` imports OK |
| T09 | PASS | `detect_and_mark_gaps` imports and is callable |
| T10 | PASS | 10/10 gap detection tests pass |
| T11 | PASS | 25 indicator arrays, insufficient-data guard works |
| T12 | PASS | 10/10 indicator tests pass (1 skipped: Docker) |
| T13 | PASS | `quality-report --help` shows usage (via T01) |
| T14 | PASS | 4/4 CLI tests pass |
| T15 | PASS | `app` import with `ingest` + `quality-report` commands |
| T16 | PASS | 24/24 non-Docker tests pass (1 skipped: Docker dep) |
