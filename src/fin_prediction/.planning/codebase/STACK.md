# Technology Stack

**Analysis Date:** 2026-06-19

## Languages

**Primary:**
- Python (>=3.11) — entire codebase; `target-version = "py311"` enforced via ruff in `pyproject.toml`. Modern syntax throughout (PEP 604 unions `X | None`, PEP 585 generics `list[...]`, `Self` from `typing`).

**Secondary:**
- SQL — schema declared via SQLAlchemy ORM models (`data/models/`, `backtest/db_models.py`), PostgreSQL `JSONB` for audit snapshots (`orchestration/persistence.py`). No handwritten SQL migrations; tables created at runtime via `Base.metadata.create_all` (see STACK.md → Configuration).
- YAML — configuration (`config/default.yaml`, `config/tickers.yaml`).
- Markdown — project docs (`PROJECT.md`, `REQUIREMENTS.md`, `ROADMAP.md`, `STATE.md`, `research/*.md`).

## Runtime

**Environment:**
- Python >=3.11 (required, see `pyproject.toml` `requires-python`)
- Windows-native development: `tests/conftest.py:11` reconfigures stdout to `errors="replace"` to avoid cp1252 crashes
- Local LLM runtime expected: Ollama with `llama3` + `phi3` models pulled (`config/default.yaml:64-66`)
- PostgreSQL / TimescaleDB on `localhost:5432` (see INTEGRATIONS.md)

**Package Manager:**
- pip / hatchling build backend (`[build-system] requires = ["hatchling"]`)
- Installable entry point: `fin-prediction` console script → `fin_prediction.cli.app:app` (`pyproject.toml:47-48`)
- **No lockfile** (no `requirements.txt`, `uv.lock`, or `poetry.lock`) — dependencies are version ranges in `pyproject.toml`; `dev` extras via `[project.optional-dependencies]`

## Frameworks

**Core:**
- LangGraph (>=0.0.40) — prediction-cycle state machine; `SqliteSaver` for cycle checkpoints (`orchestration/graph.py`), `MemorySaver` for in-memory backtests (`backtest/runner.py:13`)
- LangChain (>=0.1) + langchain-core (>=0.1) — LLM abstraction; `init_chat_model()` factory used in `orchestration/router.py`, `llm/earnings.py`, `llm/sec_filings.py`
- SQLAlchemy (>=2.0, async) + asyncpg (>=0.29) — async ORM against PostgreSQL/TimescaleDB (`data/storage/engine.py`); sync variant for backtests via `get_sync_session()`
- Pydantic (>=2.5) + pydantic-settings (>=2.1) — typed models & nested `Settings` (`orchestration/blackboard.py`, `config/settings.py`)
- Typer (>=0.9) + Rich (>=13.6) — CLI (`cli/app.py`)
- structlog (>=23.2) — structured JSON logging (every module: `structlog.get_logger("fin_prediction")`)
- Transformers (>=4.35) — HuggingFace inference for `ProsusAI/finbert` sentiment (`agents/sentiment_analyst.py:75-81`)
- python-dotenv (>=1.0) — `.env` loading at startup (`__main__.py:7,19`)

**ML / Quant stack:**
- numpy (>=1.24, <2.0) — **pinned below 2.0**
- pandas (>=2.0), scipy (>=1.11), scikit-learn (>=1.3)
- xgboost (>=2.0), lightgbm (>=4.0) — gradient-boosted models (`models/`)
- shap (>=0.43) — feature importance (`importance/shap_analyzer.py`)
- ta-lib (>=0.4.28) — technical indicator computation (`data/indicators/calculator.py`); **native C dependency**
- yfinance (>=0.2.30) — OHLCV ingestion (`data/ingest/yahoo_source.py`)
- exchange-calendars (>=4.5) — trading calendar handling

**Testing:**
- pytest (>=7.4) — runner; `asyncio_mode = "auto"` + markers `integration`, `slow` in `pyproject.toml`
- pytest-asyncio (>=0.23), pytest-cov (>=4.1)
- typer.testing.CliRunner — CLI invocation tests (`tests/test_fixes.py:43`, `tests/test_backtest_e2e.py:21`)

**Build/Dev:**
- hatchling — PEP 517 build backend
- ruff (>=0.1) — linter/formatter (`[tool.ruff]`)
- mypy (>=1.7) — type checking (`strict = false`, `ignore_missing_imports = true`)
- httpx (>=0.25) — async HTTP (Finnhub client `data/news/client.py:52`)
- requests (>=2.31) — sync HTTP (yfinance session `data/ingest/yahoo_source.py`)

## Key Dependencies

**Critical:**
- `langgraph` (>=0.0.40) — drives the entire prediction cycle; `orchestration/graph.py` builds the `StateGraph`, `SqliteSaver` persists checkpoints. **Pre-1.0, API churn risk.**
- `sqlalchemy[asyncio]` + `asyncpg` — all persistence (OHLCV, indicators, prediction audit, backtest results)
- `pydantic` / `pydantic-settings` — typed `PredictionBlackboard` state and `Settings` config
- `yfinance` — sole source of market data; no vendor alternative wired
- `transformers` — FinBERT pipeline is the core of the sentiment agent; `ProsusAI/finbert` downloaded lazily
- `ta-lib` — native C library, hard to install on Windows without a prebuilt wheel

**Infrastructure:**
- `structlog` — JSON logging across all modules
- `typer` / `rich` — CLI surface
- `python-dotenv` — `.env` → `os.environ` at CLI startup

## Configuration

**Environment:**
- YAML-driven via `config/default.yaml`; loaded by `config/settings.py:_load_yaml()` into a nested Pydantic `Settings` hierarchy (`DatabaseSettings`, `IngestionSettings`, `ModelRoutingSettings`, `FeatureSettings`, `ValidationSettings`, `PortfolioSettings`, `CalibrationSettings`, ...)
- `Settings.load()` (`config/settings.py:150-182`) reads `config/default.yaml` + `config/tickers.yaml`, merges, validates
- Ticker universe: `config/tickers.yaml`; default fallback `["AAPL", "MSFT", "NVDA", "META", "AMZN", "GOOG", "TSLA"]` (`config/settings.py:146`)
- **API keys via OS env vars, loaded from `.env` by python-dotenv** at startup (`__main__.py:19`):
  - `FINNHUB_API_KEY` — news/sentiment (read in `agents/sentiment_analyst.py:284`)
  - LLM provider keys — optional, only if model routing is switched off Ollama defaults
- DB credentials in YAML (`config/default.yaml:1-6`) — password `finpred_dev` default; `DatabaseSettings.url` property uses `Field(exclude=True)` so it isn't serialized

**Schema management:**
- **No Alembic** — tables are auto-created at runtime via `Base.metadata.create_all` in `backtest/runner.py:_ensure_tables()` (`backtest/runner.py:33-50`), triggered before backtest runs. The prediction path relies on tables pre-existing. This means schema is implicit and unversioned (see CONCERNS.md).

**Build:**
- `pyproject.toml` — single source of truth (build, deps, ruff, mypy, pytest config)
- No `setup.cfg`, no `tox.ini`

## Platform Requirements

**Development:**
- Python 3.11+
- PostgreSQL / TimescaleDB on `localhost:5432`
- Ollama running locally with `llama3` + `phi3` models pulled (for default model routing)
- TA-Lib C library installed (system-level; on Windows needs a prebuilt wheel)
- `.env` file with at least `FINNHUB_API_KEY` for sentiment (else agent self-disables)
- Windows-friendly: stdout encoding workaround in `tests/conftest.py:11`

**Production:**
- No deployment config detected (no Dockerfile, no CI workflow files, no k8s manifests) — currently a research/dev platform only

---

*Stack analysis: 2026-06-19*
