# Technology Stack

**Analysis Date:** 2026-06-19

## Languages

**Primary:**
- Python (>=3.11) — entire codebase; `target-version = "py311"` enforced via ruff in `pyproject.toml`. Modern syntax used throughout (PEP 604 unions `X | None`, `list[...]`, `dict[...]`).

**Secondary:**
- SQL — schema via SQLAlchemy ORM models (`data/models/`, `backtest/db_models.py`), plus PostgreSQL `JSONB` for audit snapshots (`orchestration/persistence.py`).
- YAML — configuration (`config/default.yaml`, `config/tickers.yaml`).
- Markdown — project docs (`PROJECT.md`, `REQUIREMENTS.md`, `ROADMAP.md`, `STATE.md`, `research/*.md`).

## Runtime

**Environment:**
- Python >=3.11 (required, see `pyproject.toml` `requires-python`)
- Windows-native development (conftest has `sys.stdout.reconfigure(errors="replace")` to avoid cp1252 crashes in `tests/conftest.py:11`)
- Local LLM runtime expected: Ollama (`ollama:llama3`, `ollama:phi3` defaults in `config/default.yaml:64-66`)

**Package Manager:**
- pip / hatchling build backend (`[build-system] requires = ["hatchling"]`)
- Lockfile: **missing** (no `requirements.txt` lock or `uv.lock`); dependencies declared as version ranges in `pyproject.toml`

## Frameworks

**Core:**
- LangGraph (>=0.0.40) — prediction-cycle state machine, checkpointing via `SqliteSaver` (`orchestration/graph.py`)
- LangChain (>=0.1) + langchain-core (>=0.1) — LLM abstraction; `init_chat_model()` factory in `orchestration/router.py`, `llm/earnings.py`, `llm/sec_filings.py`
- SQLAlchemy (>=2.0, async) + asyncpg (>=0.29) — async ORM against PostgreSQL/TimescaleDB (`data/storage/engine.py`)
- Pydantic (>=2.5) + pydantic-settings (>=2.1) — typed models & config (`orchestration/blackboard.py`, `config/settings.py`)
- Typer (>=0.9) + Rich (>=13.6) — CLI (`cli/app.py`)
- structlog (>=23.2) — structured JSON logging (used in every module via `structlog.get_logger("fin_prediction")`)
- Transformers (>=4.35) — HuggingFace inference for FinBERT sentiment (`agents/sentiment_analyst.py`)

**ML / Quant stack:**
- numpy (>=1.24, <2.0) — pinned below 2.0
- pandas (>=2.0), scipy (>=1.11), scikit-learn (>=1.3)
- xgboost (>=2.0), lightgbm (>=4.0) — gradient-boosted models (`models/`)
- shap (>=0.43) — feature importance (`importance/shap_analyzer.py`)
- ta-lib (>=0.4.28) — technical indicator computation (`data/indicators/calculator.py`)
- yfinance (>=0.2.30) — OHLCV ingestion (`data/ingest/yahoo_source.py`)
- exchange-calendars (>=4.5) — trading calendar handling

**Testing:**
- pytest (>=7.4) — runner; `asyncio_mode = "auto"` + markers `integration`, `slow` in `pyproject.toml`
- pytest-asyncio (>=0.23), pytest-cov (>=4.1)

**Build/Dev:**
- hatchling — PEP 517 build backend (`[build-system]`)
- ruff (>=0.1) — linter/formatter (`[tool.ruff]`)
- mypy (>=1.7) — type checking (`strict = false`, `ignore_missing_imports = true`)
- httpx (>=0.25), requests (>=2.31) — async + sync HTTP

## Key Dependencies

**Critical:**
- `langgraph` (>=0.0.40) — drives the entire prediction cycle; `orchestration/graph.py` builds the `StateGraph`, `SqliteSaver` persists checkpoints
- `sqlalchemy[asyncio]` + `asyncpg` — all persistence (OHLCV, indicators, prediction audit)
- `pydantic` / `pydantic-settings` — typed `PredictionBlackboard` state and `Settings` config
- `yfinance` — sole source of market data; no vendor lock alternative
- `transformers` — FinBERT pipeline is the core of the sentiment agent

**Infrastructure:**
- `structlog` — every module uses `structlog.get_logger("fin_prediction")`; JSON output by default (`config/default.yaml:60-62`)
- `typer` / `rich` — CLI surface (`fin-prediction` entry point → `cli/app:app`)
- `ta-lib` — **native C dependency**; requires platform-specific install (not pure Python)

## Configuration

**Environment:**
- YAML-driven via `config/default.yaml`; loaded by `config/settings.py:_load_yaml()` into Pydantic `Settings` hierarchy (`DatabaseSettings`, `IngestionSettings`, `ModelRoutingSettings`, etc.)
- Ticker universe in `config/tickers.yaml`
- API keys via OS env vars, NOT YAML: `NEWSAPI_KEY` (read in `agents/sentiment_analyst.py:281`)
- Database credentials in YAML (`config/default.yaml:1-6`) — password `finpred_dev` default; `DatabaseSettings.url` property excludes password from serialization

**Build:**
- `pyproject.toml` — single source of truth (build, deps, ruff, mypy, pytest config)
- No `setup.cfg`, no `tox.ini`

## Platform Requirements

**Development:**
- Python 3.11+
- PostgreSQL / TimescaleDB instance on `localhost:5432` (configurable via `config/default.yaml`)
- Ollama running locally with `llama3` + `phi3` models pulled (for default model routing)
- TA-Lib C library installed (system-level, not pip-installable on Windows without prebuilt wheel)
- Windows-friendly: stdout encoding workaround in `tests/conftest.py:11`

**Production:**
- No deployment config detected (no Dockerfile, no CI workflow files, no k8s manifests) — currently a research/dev platform only

---

*Stack analysis: 2026-06-19*
