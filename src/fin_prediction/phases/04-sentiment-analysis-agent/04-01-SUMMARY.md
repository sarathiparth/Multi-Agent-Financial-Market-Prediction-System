---
phase: 04-sentiment-analysis-agent
plan: 01
subsystem: data
tags: [newsapi, httpx, pydantic, async]

requires:
  - phase: 02-orchestration-foundation
    provides: AgentReport schema and agent registry pattern

provides:
  - Typed Article Pydantic model for NewsAPI responses
  - Async NewsApiClient with last-24h financial-news fetching
  - Unit tests with mocked NewsAPI responses
  - Test fixtures for downstream sentiment analyst tests

affects:
  - 04-02-PLAN.md
  - 04-03-PLAN.md
  - 04-04-PLAN.md

tech-stack:
  added: []
  patterns:
    - Pydantic v2 model validation for external API responses
    - Async httpx client with environment-provided API key
    - unittest.mock for external API mocking in tests

key-files:
  created:
    - src/fin_prediction/data/news/__init__.py
    - src/fin_prediction/data/news/models.py
    - src/fin_prediction/data/news/client.py
    - tests/test_sentiment_analyst.py
  modified:
    - tests/conftest.py

key-decisions:
  - "Article model uses HttpUrl and datetime fields for strict validation"
  - "Client accepts api_key via constructor; caller reads NEWSAPI_KEY env var"
  - "Curated financial sources list kept well under NewsAPI 20-source limit"
  - "One request per ticker per call with pageSize=10 respects free-tier budget"

patterns-established:
  - "NewsAPI errors raise a domain-specific NewsApiError exception"
  - "Mock httpx.AsyncClient.get with AsyncMock and MagicMock response objects"

requirements-completed:
  - SENT-01

duration: 47min
completed: 2026-06-14
---

# Phase 04 Plan 01: NewsAPI Client and Article Model Summary

**Typed async NewsAPI client and Pydantic Article model fetching up to 10 relevant financial news articles per ticker from the last 24 hours, fully covered by mocked unit tests.**

## Performance

- **Duration:** 47 min
- **Started:** 2026-06-14T21:33:10Z
- **Completed:** 2026-06-14T22:20:31Z
- **Tasks:** 3
- **Files modified:** 5

## Accomplishments

- Created `Article` Pydantic model with `title`, `description`, `url`, `published_at`, `source`, and `classification_text` property.
- Implemented async `NewsApiClient.fetch_articles(ticker)` targeting NewsAPI `/v2/everything` with last-24-hour UTC window, English language, relevancy sort, and `pageSize=10`.
- Enforced API-key-via-caller pattern so the key is never logged or read from config files.
- Added `newsapi_client` and `mocked_articles` test fixtures and `TestNewsClient` covering model validation, successful fetch, HTTP error, and NewsAPI status-error paths.

## Task Commits

Each task was committed atomically:

1. **Task 1: Article model and package init** - `37e259e` (feat)
2. **Task 2: Async NewsAPI client** - `5b6ebff` (feat)
3. **Task 3: NewsAPI client tests and fixtures** - `3292a5b` (test)

**Plan metadata:** `2316c59` (docs: complete plan)

## Files Created/Modified

- `src/fin_prediction/data/news/__init__.py` - Package init re-exporting `Article`, `NewsApiClient`, `NewsApiError`
- `src/fin_prediction/data/news/models.py` - `Article` Pydantic model with `classification_text` property
- `src/fin_prediction/data/news/client.py` - `NewsApiError` exception and `NewsApiClient` class
- `tests/test_sentiment_analyst.py` - `TestNewsClient` test suite
- `tests/conftest.py` - `newsapi_client` and `mocked_articles` fixtures

## Decisions Made

- Used `HttpUrl` and `datetime` fields on `Article` for strict response validation.
- Client constructor accepts `api_key: str`; the sentiment analyst (Plan 04-02) will read `NEWSAPI_KEY` from the environment and pass it in.
- Default financial source list limited to 8 known source IDs to stay safely under NewsAPI's 20-source limit and reduce free-tier `sourcesTooMany` risk.
- Errors raise `NewsApiError` so the caller can fall back to a safe neutral report.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

**External service configuration required.** See the `user_setup` block in `04-01-PLAN.md`:

- Register at https://newsapi.org/register and obtain an API key.
- Export the key as `NEWSAPI_KEY` before running live calls.

## Next Phase Readiness

- News client foundation is complete and tested.
- Ready for **04-02: Sentiment Analyst Skeleton and Registration**, which will consume `NewsApiClient` and register `sentiment_analyst` with the orchestration graph.

## Self-Check: PASSED

- [x] All created files exist on disk.
- [x] All task commits present in git log (`37e259e`, `5b6ebff`, `3292a5b`).
- [x] Final metadata commit present (`6c9a95d`).
- [x] `pytest tests/test_sentiment_analyst.py::TestNewsClient -x --timeout=120` passes (4/4).

---
*Phase: 04-sentiment-analysis-agent*
*Completed: 2026-06-14*
