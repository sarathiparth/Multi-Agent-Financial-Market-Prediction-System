# Testing Patterns

**Analysis Date:** 2026-06-19

## Test Framework

**Runner:**
- pytest (>=7.4)
- Config: `[tool.pytest.ini_options]` in `pyproject.toml`
- `asyncio_mode = "auto"` — async tests run without explicit decorators (pytest-asyncio)
- `testpaths = ["tests"]`

**Assertion Library:**
- Plain `assert` statements (no Hamcrest/assertpy); pytest built-ins
- numpy/pandas assertions implicit (direct array equality via `assert`)

**Markers:**
- `integration` — marks slow tests that hit external services or a real DB (`pyproject.toml`)
- `slow` — marks slow tests
- Usage: `@pytest.mark.integration`, `@pytest.mark.slow` (select/skip with `-m "not integration"`)

**Run Commands:**
```bash
pytest                          # Run all tests (testpaths=tests)
pytest tests/test_models.py     # Run one file
pytest -m "not integration"     # Skip external/DB tests
pytest --cov=fin_prediction     # Coverage (pytest-cov available)
pytest -k test_logistic         # Filter by name
```

## Test File Organization

**Location:**
- Separate `tests/` directory at package root (not co-located with source)
- Flat layout — no nested per-package test dirs

**Naming:**
- `test_<area>.py` — one file per area
- Files present: `test_backtest_e2e.py`, `test_evaluation.py`, `test_features.py`, `test_fixes.py`, `test_labels.py`, `test_models.py`, `test_portfolio.py`, `test_research.py`, `test_validation.py`
- E2E test distinguished by `_e2e` suffix (`test_backtest_e2e.py`)

**Structure:**
```
tests/
├── __init__.py
├── conftest.py              # shared fixtures + Windows stdout fix
├── test_backtest_e2e.py     # end-to-end backtest
├── test_evaluation.py
├── test_features.py
├── test_fixes.py            # regression tests (largest, 357 lines)
├── test_labels.py
├── test_models.py
├── test_portfolio.py
├── test_research.py
└── test_validation.py
```

## Test Structure

**Suite Organization:**
```python
# tests/test_models.py
class TestLogisticModel:
    def test_fit_predict(self):
        X, y = _make_data()
        model = LogisticModel()
        model.fit(X, y)
        preds = model.predict(X)
        assert len(preds) == len(y)

    def test_not_fitted_raises(self):
        model = LogisticModel()
        X, _ = _make_data()
        with pytest.raises(RuntimeError):
            model.predict(X)
```

- Tests grouped into `class Test<Subject>` per unit under test
- Private module-level factories for fixtures: `_make_data(n=200, seed=42)` (`tests/test_models.py:10`)
- Deterministic randomness via `np.random.default_rng(seed)`

**Patterns:**
- Setup: session-scoped fixtures in `conftest.py` (`settings`, `ticker="AAPL"`, `backtest_config`, `start_date`, `end_date`)
- Teardown: implicit (no explicit teardown functions observed)
- Assertion: plain `assert` with meaningful expressions; `pytest.raises(...)` context for expected exceptions
- Regression tests live in `test_fixes.py` (357 lines — bugs that were fixed get a regression test)

## Mocking

**Framework:** No dedicated mock library imported in sampled tests; uses real objects with synthetic data (`_make_data` factories). `unittest.mock` available stdlib-wide if needed.

**Patterns:**
- Synthetic data generation over mocking — `_make_data()` builds numpy/pandas fixtures inline
- For the sentiment agent's missing-key path: tests assert on the disabled-report behavior (`tests/test_fixes.py:145` checks `reasoning="NEWSAPI_KEY not set"`)

**What to Mock:**
- External API calls (NewsAPI, yfinance) — though current tests appear to use fixtures/marks to skip rather than mock
- LLM calls (LangChain `init_chat_model`) — for deterministic unit tests

**What NOT to Mock:**
- ORM model construction — tests build real Pydantic/SQLAlchemy objects
- Pure functions (voting, weight computation) — exercised directly with crafted inputs

## Fixtures and Factories

**Test Data:**
```python
def _make_data(n: int = 200, seed: int = 42) -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(seed)
    X = pd.DataFrame({"f1": rng.normal(0, 1, n), ...})
    y = (X["f1"] + 0.5 * X["f2"] > 0).astype(float).values
    return X, y
```

**Location:**
- Shared fixtures: `tests/conftest.py` (session-scoped `settings`, `ticker`, `backtest_config`, `start_date`, `end_date`)
- Per-file factories: private `_make_*` functions at module top in each `test_*.py`

**conftest highlights:**
- `settings` fixture → `Settings.load()` (real config load)
- `backtest_config` → `BacktestConfig(quick=True, n_groups=2, purge=1, embargo=1, save=False)` — a fast smoke config
- Windows cp1252 stdout fix: `sys.stdout.reconfigure(errors="replace")` (`conftest.py:11`)

## Coverage

**Requirements:** None enforced in config (no `--cov-fail-under`)

**View Coverage:**
```bash
pytest --cov=fin_prediction --cov-report=html
```

## Test Types

**Unit Tests:**
- Model wrappers (`test_models.py`), features, labels, validation, evaluation, portfolio
- Scope: single module/class with synthetic data; no external calls

**Integration Tests:**
- Marked `@pytest.mark.integration` — hit real DB or external services
- `test_backtest_e2e.py` — end-to-end backtest pipeline (likely integration-marked)

**E2E Tests:**
- `test_backtest_e2e.py` — full backtest flow
- Regression suite in `test_fixes.py`

## Common Patterns

**Async Testing:**
- `asyncio_mode = "auto"` — write `async def test_...()` directly, no decorator needed (pytest-asyncio auto mode)

**Error Testing:**
```python
def test_not_fitted_raises(self):
    model = LogisticModel()
    X, _ = _make_data()
    with pytest.raises(RuntimeError):
        model.predict(X)
```

**Environment-Conditional Tests:**
- Agent tests that need `NEWSAPI_KEY` assert the disabled-report path when the var is unset (`tests/test_fixes.py:145`)

---

*Testing analysis: 2026-06-19*
