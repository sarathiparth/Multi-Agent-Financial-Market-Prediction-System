# Coding Conventions

**Analysis Date:** 2026-06-19

## Naming Patterns

**Files:**
- Modules: `snake_case.py` — `technical_analyst.py`, `yahoo_source.py`
- CLI commands: `<verb>_cmd.py` — `ingest_cmd.py`, `predict_cmd.py`, `research_cmd.py`
- ORM rows: lowercase noun — `ohlcv.py`, `indicators.py`
- Test files: `test_<area>.py` — `test_models.py`, `test_features.py`, `test_backtest_e2e.py`

**Functions:**
- `snake_case`; private/internal prefixed with `_`
- Public entry points (no prefix): `run_prediction_cycle`, `build_prediction_graph`, `technical_analyst`, `register_agent`, `get_session`
- Private helpers: `_evaluate`, `_vote_momentum`, `_safe_report`, `_compute_initial_weights`, `_load_yaml`, `_persist_cycle`, `_do_persist`
- Async core convention: `_analyze(...)` is async, sync wrapper has the public name (see `agents/technical_analyst.py:490` vs `:552`)

**Variables:**
- `snake_case`; trailing `_` avoided; type hints on most public signatures
- Loggers bound with context: `log = logger.bind(agent_id=..., ticker=...)` (`agents/technical_analyst.py:492`)

**Types/Classes:**
- PascalCase: `AgentReport`, `PredictionBlackboard`, `EnsembleResult`, `YahooFinanceSource`, `NewsApiClient`
- ORM models suffixed `Row`: `OhlcvRow`, `IndicatorRow`, `PredictionCycleRow`
- Settings nested classes suffixed `Settings`: `DatabaseSettings`, `IngestionSettings`, `ModelRoutingSettings`, `LoggingSettings`, `FeatureSettings`, `ModelSettings`
- Pydantic models use `Literal` for enum-like fields: `Literal["bullish", "bearish", "neutral"]`, `Literal["strong_sell", "sell", "neutral", "buy", "strong_buy"]` (`orchestration/blackboard.py:26,38`)

**Constants:**
- `UPPER_SNAKE_CASE` at module top, grouped with comment banners (`# ---`): `RSI_OVERBOUGHT`, `MACD_BULLISH`, `SUPPORTED_PROVIDERS`, `MAX_AUDIT_LENGTH`, `AUDIT_TRAIL_SCHEMA`, `DEFAULT_FINANCIAL_SOURCES`

## Code Style

**Formatting:**
- Tool: ruff (`[tool.ruff]` in `pyproject.toml`)
- `target-version = "py311"`, `line-length = 120`
- Uses PEP 604 unions (`str | None`, not `Optional[str]`) and PEP 585 generics (`list[str]`, `dict[str, float]`)

**Linting:**
- Tool: ruff with rule selection `["E", "F", "I", "N", "W", "UP"]` (`pyproject.toml`)
  - `E`/`W` pycodestyle, `F` pyflakes, `I` isort, `N` pep8-naming, `UP` pyupgrade
- Type checking: mypy `strict = false`, `ignore_missing_imports = true` (`[tool.mypy]`)

## Import Organization

**Order:**
1. Standard library (`asyncio`, `time`, `os`, `datetime`, `collections`, `typing`, `pathlib`)
2. Third-party (`structlog`, `sqlalchemy`, `pandas`, `numpy`, `langgraph`, `pydantic`, `httpx`, `transformers`)
3. Local application (`fin_prediction.config.settings`, `fin_prediction.orchestration.blackboard`, etc.)

(ruff `I` enforces this ordering; examples in `orchestration/graph.py:15-32`, `agents/technical_analyst.py:11-25`)

**Path Aliases:**
- None — all imports use absolute `fin_prediction.*` paths (e.g. `from fin_prediction.config.settings import Settings`)
- No `src/` layout; package root is the repo dir itself

## Error Handling

**Patterns:**
- **Agents swallow exceptions** — always return a safe neutral `AgentReport` rather than raising out of the cycle (`agents/technical_analyst.py:531-533`, `agents/sentiment_analyst.py` `_safe_report`)
- **Disabled flag** — when an external dependency is missing (e.g. `NEWSAPI_KEY` unset), the agent returns `disabled=True` + `confidence=0.0` so the ensemble excludes it (`orchestration/nodes/ensemble.py` excludes such reports)
- **Domain exception hierarchy** — `exceptions.py`: `FinPredictionError` → `DataSourceError`, `DatabaseError`, `ConfigurationError`, `IngestionError`
- **Graph-level failures propagate** — `run_prediction_cycle` logs and re-raises (`orchestration/graph.py:116-118`)
- **Non-fatal persistence** — cycle persistence to JSONB logs a warning on failure but does NOT break the cycle (`orchestration/graph.py:134-140`)
- **Idempotent DB writes** — `pg_insert(...).on_conflict_do_nothing()` for cycle audit (`orchestration/persistence.py:58`)

## Logging

**Framework:** structlog with JSON output

**Patterns:**
- Single logger name reused everywhere: `logger = structlog.get_logger("fin_prediction")`
- Event names are `snake_case` kebab-or-underscore strings: `"technical_analysis_start"`, `"technical_analysis_complete"`, `"prediction_cycle_complete"`, `"persist_cycle_skipped"`, `"technical_analyst_vote_count_mismatch"`
- Context binding: `log = logger.bind(agent_id="technical_analyst", ticker=ticker)` before use (`agents/technical_analyst.py:492`)
- Structured key-value pairs in calls: `log.info("prediction_cycle_complete", ticker=ticker, cycle_id=cycle_id, status="completed")`
- **Never log secrets** — API keys read into locals and never passed to log calls (documented in `data/news/client.py:42`)
- Severity levels: `info` for lifecycle, `warning` for degraded/missing data, `error` for failures, plus a dedicated `WARNING` for vote-count mismatches (`agents/technical_analyst.py:343`)
- Configured once at startup: `configure_logging()` from `log_config/config.py` (`__main__.py:17`)

## Comments

**When to Comment:**
- Decision references — pervasive "D-NN" / "ORCH-NN" / "Pitfall N" / "V5" markers citing design decisions: `# Per D-02`, `# D-05`, `# ORCH-07`, `# Pitfall 1 fix`, `# Per D-28`
- Section banners using `# ---------------------------------------------------------------------------` to delimit logical groups within a module (see `agents/technical_analyst.py:31-44, 316-323`)
- "Why" explanations for non-obvious workarounds: the thread-pool fallback comment in `agents/technical_analyst.py:557-558`

**Docstrings:**
- Triple-quote Google-style on most public functions/classes: `"""Brief summary. Args: ... Returns: ... Raises: ..."""`
- Module-level docstrings explain purpose and design-decision references (e.g. `orchestration/graph.py:1-13`)
- Pydantic `Field(description=...)` for model fields (`orchestration/blackboard.py:25-32`)

## Function Design

**Size:** Largest functions ~50–80 lines (e.g. `_evaluate`, `_vote_*`); most helpers are <20 lines. The ensemble node file is large (746 lines) but composed of many small pure functions.

**Parameters:**
- Keyword-with-defaults common for config-style params (`rate_limit_delay: int = 4`)
- `as_of_date: date | None = None` pattern for point-in-time queries (`agents/technical_analyst.py:490`)
- `session: AsyncSession` passed explicitly (no hidden global session) for DB queries

**Return Values:**
- Tuples for multi-value returns: `tuple[str, str]` for votes (`agents/technical_analyst.py:57`), `tuple[str | None, float, str]` for evaluation (`:321`)
- Pydantic models for structured outputs (`AgentReport`, `EnsembleResult`)
- `None` sentinel for "not found": `_get_latest_close` returns `float | None` (`agents/technical_analyst.py:536`)

## Module Design

**Exports:**
- No `__all__` declarations observed; imports use explicit names (`from x import Y, Z`)
- Public entry points are module-level functions, not classes, for agents

**Barrel Files:**
- `__init__.py` files are mostly empty (package markers only); no re-exports
- Side-effect imports: `cli/app.py` and `__main__.py` import `fin_prediction.agents` purely to trigger `register_agent()` calls (`__main__.py:12`, marked `# noqa: F401`)

**Singletons:**
- Module-level lazy singletons for expensive resources: `_finbert`, `_router` (`agents/sentiment_analyst.py:57-58`), `_LAST_BIAS_CACHE` (`agents/technical_analyst.py:50`)

---

*Convention analysis: 2026-06-19*
