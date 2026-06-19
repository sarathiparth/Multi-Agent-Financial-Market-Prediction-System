# Codebase Structure

**Analysis Date:** 2026-06-19

## Directory Layout

```
fin_prediction/                    # package root (importable as fin_prediction.*)
├── __main__.py                    # python -m fin_prediction entry → cli.app
├── __init__.py
├── exceptions.py                  # domain exception hierarchy
├── config/                        # YAML + Pydantic settings
│   ├── default.yaml               # DB, ingestion, features, models, validation, portfolio
│   ├── tickers.yaml               # ticker universe
│   └── settings.py                # Settings/DatabaseSettings/... Pydantic loaders
├── cli/                           # Typer CLI surface
│   ├── app.py                     # Typer app + _add_commands()
│   ├── ingest_cmd.py
│   ├── predict_cmd.py
│   ├── backtest_cmd.py
│   ├── research_cmd.py            # train, research, portfolio, importance, compare
│   └── quality_cmd.py
├── orchestration/                 # LangGraph state machine + supporting
│   ├── graph.py                   # build_prediction_graph(), run_prediction_cycle()
│   ├── blackboard.py              # PredictionBlackboard, AgentReport, EnsembleResult
│   ├── registry.py                # agent plugin registry
│   ├── router.py                  # ModelRouter (LLM provider routing)
│   ├── weight_optimizer.py        # triple hold-out weight learning
│   ├── persistence.py             # PredictionCycleRow (JSONB audit)
│   └── nodes/                     # graph node functions
│       ├── ingest.py
│       ├── analysis.py            # route_to_agents, run_agent, aggregate
│       ├── ensemble.py
│       ├── risk_check.py
│       └── output.py
├── agents/                        # analyst agents (self-register on import)
│   ├── technical_analyst.py       # 25-indicator rule-based vote
│   └── sentiment_analyst.py       # NewsAPI + FinBERT
├── data/                          # data acquisition & persistence
│   ├── ingest/                    # yahoo_source.py, ingestion.py, gap_detector.py, datasource.py
│   ├── indicators/                # calculator.py (ta-lib)
│   ├── models/                    # ORM: ohlcv.py, indicators.py, base.py
│   ├── news/                      # client.py (NewsAPI), models.py (Article)
│   └── storage/                   # engine.py (async sessions), repository.py
├── features/                      # feature engineering (technical, market, macro, company, cross_asset)
├── labels/                        # generator.py (forward-return labels)
├── models/                        # ML model wrappers: logistic, random_forest, xgboost_model, lightgbm_model, base.py (BaseModel, ModelRegistry)
├── validation/                    # leakage.py, purged_kfold.py, embargo.py, rolling.py, walk_forward.py
├── backtest/                      # CPCV walk-forward: runner.py, cpcv.py, metrics.py, persistence.py, risk.py, calibration.py, config.py, datasource.py, db_models.py, models.py
├── evaluation/                    # bootstrap.py, calibration.py, statistics.py
├── importance/                    # shap_analyzer.py, permutation.py
├── portfolio/                     # constructor.py, mvo.py, risk_parity.py, transaction_costs.py
├── llm/                           # earnings.py, sec_filings.py (LangChain summarizers)
├── research/                      # experiment.py, tracker.py, ARCHITECTURE/FEATURES/PITFALLS/STACK/SUMMARY.md, artifacts/, experiments/
├── log_config/                    # config.py (structlog setup)
└── tests/                         # pytest suite (see TESTING.md)
```

## Directory Purposes

**`orchestration/`:**
- Purpose: the prediction-cycle brain — state machine, shared state, node wiring
- Contains: graph builder, node functions, blackboard schema, registries
- Key files: `graph.py`, `blackboard.py`, `nodes/ensemble.py`, `registry.py`

**`agents/`:**
- Purpose: one module per analyst agent; each ends with `register_agent()` call
- Contains: async analysis cores + sync entry points (bridge to async)
- Key files: `technical_analyst.py`, `sentiment_analyst.py`

**`data/`:**
- Purpose: all I/O — fetch from external sources, persist to DB, serve to agents
- Contains: source adapters (yahoo, news), ORM models, session engine, repository
- Key files: `ingest/yahoo_source.py`, `news/client.py`, `storage/engine.py`, `storage/repository.py`

**`cli/`:**
- Purpose: thin command wrappers around orchestration/data/research layers
- Contains: Typer app + per-command modules
- Key files: `app.py`

**`features/` / `labels/` / `models/` / `validation/` / `backtest/` / `evaluation/` / `importance/` / `portfolio/`:**
- Purpose: the quantitative research pipeline (feature→label→train→validate→backtest→evaluate)
- Contains: pure-Python modules using numpy/pandas/sklearn/xgboost/lightgbm
- Key files: `backtest/runner.py`, `validation/walk_forward.py`, `models/base.py`

**`research/`:**
- Purpose: experiment tracking + domain research notes
- Contains: `experiment.py`, `tracker.py`, markdown research docs, `artifacts/`, `experiments/`
- Key files: `research/ARCHITECTURE.md`, `research/FEATURES.md`, `research/PITFALLS.md`

## Key File Locations

**Entry Points:**
- `__main__.py`: `python -m fin_prediction` dispatcher
- `cli/app.py`: Typer app; `[project.scripts]` → `fin-prediction = "fin_prediction.cli.app:app"`

**Configuration:**
- `config/default.yaml`: all runtime config (DB, ingestion, models, validation, portfolio, logging, model_routing)
- `config/tickers.yaml`: ticker universe
- `config/settings.py`: Pydantic `Settings.load()` → typed config object
- `pyproject.toml`: build + deps + ruff + mypy + pytest

**Core Logic:**
- `orchestration/graph.py`: prediction cycle state machine
- `orchestration/blackboard.py`: shared state schema
- `orchestration/nodes/ensemble.py`: ensemble voting (746 lines — largest file)
- `agents/technical_analyst.py`: 25-indicator signal generation
- `agents/sentiment_analyst.py`: FinBERT news classification

**Persistence:**
- `data/storage/engine.py`: async session factory
- `data/storage/repository.py`: DB queries (latest indicators, OHLCV)
- `orchestration/persistence.py`: cycle audit trail (JSONB)

**Testing:**
- `tests/`: flat directory with `test_*.py` files
- `tests/conftest.py`: shared fixtures (settings, ticker, backtest_config, dates)

## Naming Conventions

**Files:**
- Modules: `snake_case.py` (e.g. `technical_analyst.py`, `yahoo_source.py`)
- CLI command modules: `<verb>_cmd.py` (e.g. `ingest_cmd.py`, `predict_cmd.py`)
- Test files: `test_<area>.py` (e.g. `test_models.py`, `test_features.py`)
- Config: lowercase YAML (`default.yaml`, `tickers.yaml`); UPPERCASE concept files in `research/` (`ARCHITECTURE.md`, `STACK.md`)

**Directories:**
- Lowercase, singular or plural by domain (`agent` vs `agents` — code uses plural `agents/`, `features/`; singular `config/`)
- Each package has `__init__.py`

**Classes:**
- PascalCase models: `AgentReport`, `PredictionBlackboard`, `EnsembleResult`, `Settings`
- ORM rows suffixed `Row`: `OhlcvRow`, `IndicatorRow`, `PredictionCycleRow`
- Settings suffixed `Settings`: `DatabaseSettings`, `IngestionSettings`, `ModelRoutingSettings`

**Functions:**
- `snake_case`; private/internal prefixed `_` (`_evaluate`, `_vote_momentum`, `_safe_report`, `_compute_initial_weights`)
- Public entry points have no prefix (`run_prediction_cycle`, `build_prediction_graph`, `technical_analyst`, `register_agent`)

**Constants:**
- `UPPER_SNAKE_CASE` (`RSI_OVERBOUGHT`, `MACD_BULLISH`, `SUPPORTED_PROVIDERS`, `MAX_AUDIT_LENGTH`)

## Where to Add New Code

**New analyst agent:**
- Create `agents/<name>_analyst.py`
- Define an async `_analyze(ticker, as_of_date)` core + sync `<name>_analyst()` bridge
- End the module with `register_agent("<name>_analyst", <name>_analyst)`
- The graph fans out automatically — **no graph changes needed** (plugin pattern)

**New CLI command:**
- Create `cli/<verb>_cmd.py` exporting a `<verb>_cmd` function (Typer-decorated or plain)
- Register in `cli/app.py:_add_commands()` via `app.command(name="<verb>")(cmd_fn)`

**New ORM model:**
- Add to `data/models/<name>.py`, inherit from `Base` (`data/models/base.py`)
- Add queries to `data/storage/repository.py`

**New ML model wrapper:**
- Create `models/<name>_model.py`, subclass `BaseModel` (`models/base.py`)
- Register in `ModelRegistry`; add to `available` list in `config/default.yaml:29-34`

**New graph node:**
- Add function to `orchestration/nodes/<name>.py`
- Wire into `build_prediction_graph()` in `orchestration/graph.py:37-70`

**New feature module:**
- Add `features/<category>.py` alongside existing (technical, market, macro, company, cross_asset)
- Store via `features/store.py`

**Utilities:**
- Shared helpers: place in the relevant domain package (no top-level `utils/` exists)

**Tests:**
- Co-located in `tests/test_<area>.py`; add fixtures to `tests/conftest.py`

## Special Directories

**`.planning/`:**
- Purpose: GSD spec-driven planning docs (phases, codebase map, STATE.md)
- Generated: partially (created by GSD workflow)
- Committed: Yes (`.planning/STATE.md` is tracked)

**`phases/`:**
- Purpose: per-phase planning documents (`01-core-cli` … `06-backtesting-framework`)
- Generated: Yes (by GSD planning workflow)
- Committed: Yes

**`research/artifacts/` and `research/experiments/`:**
- Purpose: experiment outputs / saved runs
- Generated: Yes (by `research/experiment.py`, `research/tracker.py`)
- Committed: check `.gitignore` (likely partially ignored)

**`codebase/` (project root):**
- Purpose: **empty directory** (legacy/placeholder, superseded by `.planning/codebase/`)
- Generated: No
- Committed: No content

---

*Structure analysis: 2026-06-19*
