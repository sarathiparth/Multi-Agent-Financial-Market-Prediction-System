---
phase: 01-core-cli
plan: 04
subsystem: ingestion
tags: [exchange-calendars, gap-detection, data-quality, source-unavailable, weekend, holiday, data-gap]

requires:
  - phase: 01-03
    provides: Gap detection stub, ingestion pipeline with detect_and_mark_gaps wiring, repository layer with store_gap_markers

provides:
  - Real exchange_calendars-based gap detection replacing stub in Plan 03
  - Holiday detection via combined regular + ad-hoc holiday set from exchange_calendars
  - WEEKEND, HOLIDAY, DATA_GAP classification for missing trading days
  - SOURCE_UNAVAILABLE marker insertion in ingestion failure path
  - 10 gap detection unit tests covering all classifications

affects: [05-indicator-computation, 06-quality-report]

tech-stack:
  patterns:
    - "Gap detection: exchange_calendars XNYS calendar via sessions_in_range() + holiday set membership"
    - "Holiday detection: pre-built set from regular_holidays.holidays() | adhoc_holidays"
    - "Source failures: source_unavailable marker inserted in ingestion except block"

key-files:
  created:
    - tests/test_gap_detection.py
  modified:
    - src/fin_prediction/data/ingest/gap_detector.py
    - src/fin_prediction/data/ingest/ingestion.py

key-decisions:
  - "exchange_calendars API has no is_holiday() method — used regular_holidays.holidays() + adhoc_holidays set membership instead"
  - "WEEKEND check (weekday() >= 5) runs before holiday check to avoid misclassifying Saturday holidays"
  - "Source_unavailable marker uses fetch_start date when available; skips insertion if exception occurs before fetch range determination"
  - "5-day buffer before min data date catches leading gaps at range start"

patterns-established:
  - "Gap classification priority: WEEKEND (weekday check) → HOLIDAY (set membership) → DATA_GAP (fallback)"
  - "Holiday set built once per detect_and_mark_gaps call for O(1) membership checks"
  - "Source_unavailable prevents repeated retries of same missing day on subsequent runs"

requirements-completed: [DATA-04]

duration: 4min
completed: 2026-06-13
---

# Phase 1 Plan 4: Gap Detection via exchange_calendars Summary

**exchange_calendars-based gap detection with 4-class classification (WEEKEND, HOLIDAY, DATA_GAP, SOURCE_UNAVAILABLE), replacing Plan 03 stub, wired into ingestion failure path**

## Performance

- **Duration:** 4 min
- **Started:** 2026-06-13T13:52:58Z
- **Completed:** 2026-06-13T13:56:00Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- Real `detect_and_mark_gaps()` implementation using `exchange_calendars.get_calendar("XNYS")` — compares expected trading sessions against actual OHLCV dates, classifies missing dates as WEEKEND/HOLIDAY/DATA_GAP
- Holiday detection via combined set from `regular_holidays.holidays()` and `adhoc_holidays` — covers both rule-based holidays (Christmas, New Year's) and ad-hoc closures (9/11, market crashes)
- Source_unavailable marker insertion in `_ingest_single_ticker` except block — prevents repeated retries of same missing day (D-15 fulfillment)
- 10 gap detection unit tests covering all classifications, edge cases, and graceful failure modes
- 5-day buffer before min data date catches leading gaps at range start

## Task Commits

Each task was committed atomically:

1. **Task 1: Replace gap detection stub with real exchange_calendars implementation** - `a668069` (feat)
2. **Task 2: Create gap detection tests and wire source_unavailable handling in ingestion** - `2a47c7f` (feat)

## Files Created/Modified

### Modified
- `src/fin_prediction/data/ingest/gap_detector.py` — Replaced no-op stub (returning `[]`) with real exchange_calendars implementation: `detect_and_mark_gaps()` with 5-param signature including optional `start_date`/`end_date` overrides; loads XNYS calendar, computes expected vs actual dates, classifies gaps (weekday→WEEKEND, holiday set→HOLIDAY, else→DATA_GAP), logs breakdown via structlog
- `src/fin_prediction/data/ingest/ingestion.py` — Added `GapStatus` import; inserted source_unavailable marker in `_ingest_single_ticker` except block when `fetch_start` is in local scope (guards against pre-fetch exceptions)

### Created
- `tests/test_gap_detection.py` — 10 async tests: basic DATA_GAP, WEEKEND classification, HOLIDAY classification, WEEKEND-over-HOLIDAY priority, no-gap case, calendar load failure, empty rows, explicit date override, source_unavailable on failure, source_unavailable skip when fetch_start undefined

## Decisions Made

- **API adaptation for holiday detection** — The plan assumed `calendar.is_holiday(str(d))`, but exchange_calendars 4.13.2 doesn't expose an `is_holiday()` method. Adapted to build a holiday set from `regular_holidays.holidays()` and `adhoc_holidays`, providing equivalent behavior.
- **WEEKEND check priority** — Weekday check runs before holiday check. If a Saturday date is also in the holiday set (possible with observance rule data), it's classified as WEEKEND, not HOLIDAY. This matches user expectation — a date that falls on a weekend is a weekend gap, even if it's also a holiday.
- **Source_unavailable guards against pre-fetch exceptions** — Uses `"fetch_start" in locals()` guard to handle the case where the exception occurs before `fetch_start` is assigned (e.g., `get_latest_date` failure). No marker is inserted when fetch_start is undefined.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - API Adaptation] exchange_calendars has no is_holiday() method**
- **Found during:** Task 1 (Replacing gap detection stub)
- **Issue:** Plan specified `calendar.is_holiday(str(d))` but exchange_calendars 4.13.2 `XNYSExchangeCalendar` has no `is_holiday()` method
- **Fix:** Built a combined holiday set from `regular_holidays.holidays()` (rule-based, includes observance-adjusted dates) and `adhoc_holidays` (ad-hoc closures), then checked membership with `d in holiday_set`
- **Files modified:** `src/fin_prediction/data/ingest/gap_detector.py`
- **Verification:** Holiday set correctly identifies 2026-01-01 (New Year's Day), 2026-07-03 (observed July 4th), 2026-12-25 (Christmas); test `test_detect_and_mark_gaps_holiday` validates with mocked data
- **Committed in:** `a668069` (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 API adaptation)
**Impact on plan:** No scope creep. Behavior is equivalent to what the plan intended.

## Issues Encountered

- **exchange_calendars API divergence** — The `is_holiday()` method assumed by the research document doesn't exist in exchange_calendars 4.13.2. Researched the actual HolidayCalendar API (`regular_holidays.holidays()` + `adhoc_holidays`) and built a combined holiday date set. The adapted approach is more robust — it handles both regular holidays (with observance rules applied) and ad-hoc closures.

## User Setup Required

None — exchange_calendars was already added to `pyproject.toml` in Phase 1 (locked decision D-14). No external service configuration required.

## Next Phase Readiness

- Gap detection fully implemented and wired into the ingestion pipeline — ready for quality reporting (Plan 06) to consume gap marker data
- Source_unavailable markers prevent repeated retries of failed fetch dates — ready for production use
- 10 passing tests validate all gap classifications, edge cases, and graceful failure modes
- Plan 05 (indicator computation) is independent — already has its own commits in the git log
- Plan 06 (quality report) can use `count_gaps()` in the repository layer to report gap counts per ticker

---

*Phase: 01-core-cli*
*Plan: 04*
*Completed: 2026-06-13*
