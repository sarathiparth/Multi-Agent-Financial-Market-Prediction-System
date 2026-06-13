---
phase: 1
slug: core-cli
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-06-13
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x |
| **Config file** | pyproject.toml (under [tool.pytest.ini_options]) |
| **Quick run command** | `poetry run pytest tests/ -x --tb=short` |
| **Full suite command** | `poetry run pytest tests/ --tb=long -v` |
| **Estimated runtime** | ~120 seconds |

---

## Sampling Rate

- **After every task commit:** Run `poetry run pytest tests/ -x --tb=short`
- **After every plan wave:** Run `poetry run pytest tests/ --tb=long -v`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 180 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 01-01-01 | 01 | 1 | DATA-01 | — | N/A | integration | `pytest tests/test_ingestion.py -x --tb=short` | ❌ W0 | ⬜ pending |
| 01-01-02 | 01 | 1 | DATA-02 | — | N/A | integration | `pytest tests/test_normalization.py -x --tb=short` | ❌ W0 | ⬜ pending |
| 01-01-03 | 01 | 1 | DATA-03 | — | N/A | integration | `pytest tests/test_storage.py -x --tb=short` | ❌ W0 | ⬜ pending |
| 01-02-01 | 02 | 1 | DATA-04 | — | N/A | integration | `pytest tests/test_missing_data.py -x --tb=short` | ❌ W0 | ⬜ pending |
| 01-03-01 | 03 | 2 | DATA-05 | — | N/A | unit | `pytest tests/test_indicators.py -x --tb=short` | ❌ W0 | ⬜ pending |
| 01-04-01 | 04 | 2 | DATA-06 | — | N/A | integration | `pytest tests/test_point_in_time.py -x --tb=short` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/conftest.py` — TimescaleDB testcontainer fixture, config fixture
- [ ] `tests/test_ingestion.py` — stubs for DATA-01
- [ ] `tests/test_normalization.py` — stubs for DATA-02
- [ ] `tests/test_storage.py` — stubs for DATA-03
- [ ] `tests/test_missing_data.py` — stubs for DATA-04
- [ ] `tests/test_indicators.py` — stubs for DATA-05
- [ ] `tests/test_point_in_time.py` — stubs for DATA-06

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| CLI command runs end-to-end | DATA-01 | Requires Docker TimescaleDB + yfinance API access | Run `poetry run fin-prediction ingest --tickers AAPL` and verify output |
| Quality report shows correct data | DATA-04 | Visual inspection of coverage table | Run `poetry run fin-prediction status` and verify gap markers appear |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 180s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
