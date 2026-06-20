---
phase: 04-sentiment-analysis-agent
plan: 03
subsystem: agent
tags: [finbert, transformers, torch, sentiment, huggingface, local-inference]

# Dependency graph
requires:
  - phase: 04-02
    provides: sentiment analyst skeleton with _analyze, _aggregate, and registration

provides:
  - Lazy-loading FinBERT pipeline singleton via _get_finbert()
  - Per-article FinBERT classification mapping positive/negative/neutral to bullish/bearish/neutral
  - Aggregate confidence as simple average of per-article FinBERT scores
  - Tests that stub the pipeline to avoid model download
  - Verification that the agent module has no direct commercial LLM-provider imports

affects:
  - 04-04-PLAN.md
  - 04-05-PLAN.md

# Tech tracking
tech-stack:
  added:
    - transformers = "^5.11"
    - torch = "^2.12"
    - httpx moved to runtime dependencies
  patterns:
    - Module-level lazy singleton for heavy ML pipeline
    - Monkeypatch _get_finbert() in tests to avoid network/model download
    - Access agent module via sys.modules to avoid function-name shadowing

key-files:
  created: []
  modified:
    - pyproject.toml
    - src/fin_prediction/agents/sentiment_analyst.py
    - tests/conftest.py
    - tests/test_sentiment_analyst.py

key-decisions:
  - "Stub FinBERT pipeline fixture returns a list of dicts to match real HuggingFace pipeline output shape"
  - "Tests access the sentiment_analyst module via sys.modules because agents/__init__.py shadows the submodule name with the registered function"

patterns-established:
  - "Lazy model singleton: load on first classification, cache globally, reuse across cycles"
  - "Test isolation for local ML: stub the pipeline callable, never download weights in unit tests"

requirements-completed:
  - SENT-02

# Metrics
duration: 25min
completed: 2026-06-15
---

# Phase 04 Plan 03: FinBERT Local Classifier Summary

**Replaced the deterministic stub classifier with a lazy-loading HuggingFace `ProsusAI/finbert` pipeline, added `transformers`/`torch` runtime dependencies, and verified the agent module contains no direct commercial LLM-provider imports.**

## Performance

- **Duration:** 25 min
- **Started:** 2026-06-15T12:10:00Z
- **Completed:** 2026-06-15T12:35:00Z
- **Tasks:** 4 (04-03-01 approved, 04-03-02, 04-03-03, 04-03-04)
- **Files modified:** 4

## Accomplishments

- Pinned `transformers = "^5.11"` and `torch = "^2.12"` in `[tool.poetry.dependencies]` and moved `httpx` to runtime dependencies per D-21.
- Implemented `_get_finbert()` as a module-level lazy singleton that builds `pipeline("text-classification", model="ProsusAI/finbert", tokenizer="ProsusAI/finbert", device=-1, truncation=True)`.
- Replaced `_classify_article` with a real implementation that accepts an `Article`, runs FinBERT on `classification_text`, normalizes the label, and maps it to `bullish`/`bearish`/`neutral` with the model softmax score.
- Updated `_analyze` to pass `Article` instances to `_classify_article` so aggregation continues to use the simple average of per-article scores per D-11.
- Added `finbert_pipeline` test fixture and `TestFinBERT` covering label mapping, singleton caching, and absence of direct `openai`/`langchain`/`anthropic` imports.
- Patched `TestSentimentAnalyst` to monkeypatch `_get_finbert()` so the existing agent-level tests still pass without downloading the model.

## Task Commits

Each task was committed atomically:

1. **Task 04-03-01: Package legitimacy checkpoint** - checkpoint approved by user (no code commit)
2. **Task 04-03-02: Pin FinBERT runtime dependencies** - `4ce052c` (chore)
3. **Task 04-03-03: Implement lazy FinBERT classifier** - `e4ba07e` (feat)
4. **Task 04-03-04: Add FinBERT stub tests** - `a139eca` (test)

**Follow-up docstring cleanup:** `1a1b3c7` (refactor)

**Plan metadata:** `ce0ba34` (docs: complete plan)

## Files Created/Modified

- `pyproject.toml` — added `transformers` and `torch` to `[tool.poetry.dependencies]`; moved `httpx` from dev to runtime dependencies.
- `src/fin_prediction/agents/sentiment_analyst.py` — added `_finbert` cache, `_get_finbert()` lazy singleton, `LABEL_TO_DIRECTION`, real `_classify_article(Article)`, and updated `_analyze` invocation.
- `tests/conftest.py` — added `finbert_pipeline` fixture returning a stub pipeline callable.
- `tests/test_sentiment_analyst.py` — added `TestFinBERT` class and patched `TestSentimentAnalyst` to stub `_get_finbert()`.

## Decisions Made

- Followed the plan exactly: FinBERT is the primary classifier, labels map to bullish/bearish/neutral, aggregate confidence is the simple average.
- Chose to have the `finbert_pipeline` test fixture return a list of dicts (`[{"label": "positive", "score": 0.9}]`) so the stub matches the real HuggingFace pipeline output shape and works with `_get_finbert()(text)[0]`.
- Accessed the agent module in tests via `sys.modules` and an upfront `importlib.import_module` because `agents/__init__.py` exports `sentiment_analyst` (the function), which shadows the submodule name.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Test module access blocked by submodule name shadowing**
- **Found during:** Task 04-03-04
- **Issue:** `import fin_prediction.agents.sentiment_analyst as sa_module` resolved to the registered `sentiment_analyst` function instead of the module object, so `monkeypatch.setattr(sa_module, "_get_finbert", ...)` raised `AttributeError`.
- **Fix:** Loaded the module with `importlib.import_module("fin_prediction.agents.sentiment_analyst")` at the top of `tests/test_sentiment_analyst.py` and accessed it via `sys.modules["fin_prediction.agents.sentiment_analyst"]` in tests.
- **Files modified:** `tests/test_sentiment_analyst.py`
- **Verification:** `pytest tests/test_sentiment_analyst.py -x` passes (11/11).
- **Committed in:** `a139eca` (Task 04-03-04 commit)

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Minor test-access adjustment; no behavior or scope change.

## Issues Encountered

- `pytest-timeout` is not installed in this environment, so the planned `--timeout=120` flag is rejected. Tests were run without it and pass quickly because FinBERT is stubbed.
- The agent module's name shadowing (function `sentiment_analyst` exported by `agents/__init__.py`) required `sys.modules` access in tests; documented under Deviations.

## User Setup Required

None beyond the `NEWSAPI_KEY` setup already documented in 04-01-SUMMARY.md.

## Next Phase Readiness

- FinBERT local classifier is integrated and tested.
- Ready for **04-04: LLM Fallback for Low-Confidence Articles**, which will re-evaluate articles when FinBERT confidence is below 0.4.

## Self-Check: PASSED

- [x] `pyproject.toml` contains `transformers = "^5.11"`, `torch = "^2.12"`, and `httpx` in `[tool.poetry.dependencies]`.
- [x] `src/fin_prediction/agents/sentiment_analyst.py` contains `_get_finbert()` and `_classify_article()` using `ProsusAI/finbert`.
- [x] `pytest tests/test_sentiment_analyst.py::TestFinBERT tests/test_sentiment_analyst.py::TestSentimentAnalyst -x` passes (7/7).
- [x] `pytest tests/test_sentiment_analyst.py -x` passes (11/11).
- [x] All task commits present in git log (`4ce052c`, `e4ba07e`, `a139eca`, `1a1b3c7`).

---
*Phase: 04-sentiment-analysis-agent*
*Completed: 2026-06-15*
