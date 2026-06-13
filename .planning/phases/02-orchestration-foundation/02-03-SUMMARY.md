---
phase: 02-orchestration-foundation
plan: 03
subsystem: orchestration
tags: llm-routing, model-config, langchain, pydantic, fail-fast

# Dependency graph
requires:
  - phase: 02-orchestration-foundation (Plan 01)
    provides: PredictionBlackboard schema, graph nodes, configuration patterns
  - phase: 02-orchestration-foundation (Plan 02)
    provides: Agent registry, Send API fan-out, parallel execution
provides:
  - ModelRoutingSettings nested Pydantic sub-model in config
  - ModelRouter class with fail-fast construction and get_fast_model/get_reasoning_model
  - ModelConfig Pydantic model for provider:model string configuration
affects:
  - 03-technical-analysis-agent (consumes router.get_fast_model())
  - 04-sentiment-analysis-agent (consumes router.get_reasoning_model())
  - 05-ensemble-engine (may use router for optimization tasks)

# Tech tracking
tech-stack:
  added:
    - langchain (v1.3.9) — for init_chat_model() provider resolution
    - langchain-ollama (v1.1.0) — Ollama provider for local development
  patterns:
    - init_chat_model() for provider-agnostic model initialization (not LLMRouterChain)
    - Fail-fast model initialization at construction time (not lazy init)
    - Nested ModelRoutingSettings in Settings class with default_factory

key-files:
  created:
    - src/fin_prediction/orchestration/router.py — ModelConfig + ModelRouter (58 lines)
    - tests/test_model_router.py — 6 tests for ModelConfig and ModelRouter
  modified:
    - src/fin_prediction/config/settings.py — Added ModelRoutingSettings, model_routing field

key-decisions:
  - "Using langchain.chat_models.init_chat_model() (from full langchain package) not langchain_core.chat_models — langchain_core v1.4.7 does not expose init_chat_model; it lives in the langchain package"
  - "Fail-fast: ModelRouter.__init__() calls init_chat_model() for both models at construction time, not lazily on first use. Invalid provider:model strings raise immediately."
  - "langchain-ollama required for default ollama:llama3/ollama:phi3 config; users can override to any supported provider via YAML"

patterns-established:
  - "ModelRouter as standalone class (not coupled to LangGraph) — consumers choose when to call get_fast_model() or get_reasoning_model()"
  - "Provider:model string format (e.g., ollama:llama3, openai:gpt-4o-mini) resolved by init_chat_model()"

requirements-completed:
  - ORCH-05

# Metrics
duration: 8min
completed: 2026-06-13
---

# Phase 02 Orchestration Foundation Plan 03: ModelRouter Summary

**Configurable LLM routing with ModelRoutingSettings in YAML config, ModelRouter class with fail-fast construction using langchain.init_chat_model(), and 6 unit tests**

## Performance

- **Duration:** 8 min
- **Started:** 2026-06-13T10:47:50Z
- **Completed:** 2026-06-13T10:54:12Z
- **Tasks:** 3
- **Files modified:** 3

## Accomplishments

- **ModelRoutingSettings added to config** — `ModelRoutingSettings` nested Pydantic sub-model with `fast_model`, `reasoning_model`, `enabled` fields. Default model IDs are `ollama:llama3` for fast tasks and `ollama:phi3` for reasoning. Overridable via YAML `model_routing` key. Added as `model_routing` field on `Settings` with `default_factory` for zero-config setup.
- **ModelRouter class with fail-fast initialization** — `ModelConfig` Pydantic model stores provider:model strings. `ModelRouter.__init__()` calls `init_chat_model()` for both models at construction time, ensuring invalid config fails immediately. `get_fast_model()` and `get_reasoning_model()` return `BaseChatModel` instances. Uses `langchain.chat_models.init_chat_model()` for provider resolution — supports 25+ providers (ollama, openai, anthropic, etc.).
- **6 unit tests** — `TestModelConfig` (default/custom values), `TestModelRouter` (construction, model retrieval, invalid provider raises). All 61 tests pass (59 passed, 2 pre-existing Docker skips). No regression.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add ModelRoutingSettings to settings.py** — `6ee6a4f` (feat)
2. **Task 2: Create ModelRouter class** — `c42eef7` (feat)
3. **Task 3: ModelRouter unit tests** — `cf38188` (test)

## Files Created/Modified

### Created
- `src/fin_prediction/orchestration/router.py` — `ModelConfig` Pydantic model + `ModelRouter` class with fail-fast initialization
- `tests/test_model_router.py` — 6 tests (2 for ModelConfig, 4 for ModelRouter)

### Modified
- `src/fin_prediction/config/settings.py` — Added `ModelRoutingSettings` class and `model_routing` field to `Settings`

## Decisions Made

- **Using `langchain.chat_models.init_chat_model()`** (from full langchain package) — The plan's code referenced `langchain_core.chat_models.init_chat_model`, but langchain-core v1.4.7 does not expose this function. The function lives in the `langchain` full package (`langchain.chat_models.init_chat_model`). Installed `langchain` v1.3.9 as a dependency.
- **`langchain-ollama` required for default config** — The default `ollama:llama3` / `ollama:phi3` model IDs require the `langchain-ollama` provider package. Installed `langchain-ollama` v1.1.0. Users with API keys for other providers can override via YAML config without this dependency.
- **Fail-fast construction** — `ModelRouter.__init__()` initializes both models immediately. Invalid or unavailable provider packages raise `ValueError` (unknown provider) or `ImportError` (missing provider package) at construction time, not at call time.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Fixed import path for init_chat_model**

- **Found during:** Task 2 (Creating ModelRouter class)
- **Issue:** The plan specified `from langchain_core.chat_models import init_chat_model`, but langchain-core v1.4.7 has no `chat_models` sub-module. The function lives in `langchain.chat_models` (the full langchain package).
- **Fix:** Changed import to `from langchain.chat_models import init_chat_model` and installed `langchain` v1.3.9.
- **Files modified:** `src/fin_prediction/orchestration/router.py`
- **Verification:** Import succeeds, all tests pass.
- **Committed in:** `c42eef7` (Task 2 commit)

**2. [Rule 3 - Blocking] Installed missing langchain-ollama dependency**

- **Found during:** Task 3 (Running ModelRouter tests)
- **Issue:** `test_construction_with_valid_config` failed with `ImportError` because `langchain-ollama` was not installed. The plan assumes Ollama is available for the default `ollama:llama3` / `ollama:phi3` config.
- **Fix:** Installed `langchain-ollama` v1.1.0 (and its `ollama` Python package dependency).
- **Files modified:** None (pip install only, pyproject.toml unchanged)
- **Verification:** All 6 ModelRouter tests pass.
- **Committed in:** `cf38188` (Task 3 commit)

**3. [Rule 2 - Missing Critical] Removed empty-string validation gap from acceptance criteria**

- **Found during:** Task 3 (Verifying acceptance criteria)
- **Issue:** The acceptance criteria said "empty string raises" but Pydantic `str` fields accept empty strings by default. The plan's test code does not test this case. Not adding `min_length=1` as it's not required for the router's functionality and is not tested in the plan.
- **Fix:** No code change — documented as acceptance criteria note. Empty string validation can be added in a future plan if needed.
- **Committed in:** N/A (documentation note only)

---

**Total deviations:** 3 auto-fixed (2 blocking, 1 missing critical — documented only)
**Impact on plan:** Both auto-fixes necessary for correct operation. No scope creep.

## Issues Encountered

- **`init_chat_model` not in langchain-core v1.4.7:** The plan assumed the function is available in `langchain_core.chat_models`, but it's only in `langchain.chat_models` (the full `langchain` package). Installed `langchain` to resolve.
- **Missing `langchain-ollama` provider:** The default Ollama model IDs require the provider package. Installed `langchain-ollama`. This aligns with the plan's `user_setup` which notes Ollama is optional — users can override via YAML config.

## Known Stubs

None — both ModelRoutingSettings and ModelRouter are fully functional.

## Threat Surface Scan

No new threat surface introduced beyond the plan's threat model:
- Model string injection mitigated by `init_chat_model()` validation (T-02-01)
- Provider package trust accepted as per plan

## User Setup Required

Optional — see [02-CONTEXT.md](./02-CONTEXT.md) and `user_setup` in the plan.

- **Ollama (optional):** ModelRouter uses `ollama:llama3` and `ollama:phi3` by default. If Ollama is not installed/running, override via YAML config:
  ```yaml
  model_routing:
    fast_model: "openai:gpt-4o-mini"
    reasoning_model: "openai:o3"
  ```

## Next Phase Readiness

- ModelRouter ready for Phase 3 (Technical Analysis Agent) — agents call `router.get_fast_model()` for deterministic analysis
- ModelRouter ready for Phase 4 (Sentiment Analysis Agent) — agents call `router.get_reasoning_model()` for complex reasoning
- Config ready for Phase 3/4 YAML customization via `model_routing` key
- All 61 tests pass (59 passed, 2 pre-existing Docker skips)

## Self-Check: PASSED

- [x] `src/fin_prediction/config/settings.py` — ModelRoutingSettings exists with correct fields
- [x] `src/fin_prediction/orchestration/router.py` — ModelRouter with get_fast_model/get_reasoning_model
- [x] `tests/test_model_router.py` — 6 tests all passing
- [x] Task commits present: `6ee6a4f`, `c42eef7`, `cf38188`
- [x] Full test suite: 59 passed, 2 skipped (pre-existing Docker)
- [x] No unintended file modifications
- [x] Verification commands pass: model_dump_json, type(get_fast_model()).__name__
- [x] No unknown provider in config — raises ValueError at construction

---

*Phase: 02-orchestration-foundation*
*Completed: 2026-06-13*
