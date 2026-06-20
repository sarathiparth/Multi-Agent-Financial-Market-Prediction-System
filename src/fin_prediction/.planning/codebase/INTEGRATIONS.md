# External Integrations

**Analysis Date:** 2026-06-19

## APIs & External Services

**Market Data:**
- Yahoo Finance — primary OHLCV source
  - SDK/Client: `yfinance` library wrapped by `YahooFinanceSource` (`data/ingest/yahoo_source.py:25`)
  - Auth: none (public); custom `User-Agent` header via reusable `requests.Session` (`config/default.yaml:15`)
  - Rate limiting: 3–5s delay between ticker requests, exponential backoff (1s/2s/4s, max 3 retries) — `data/ingest/yahoo_source.py:43-50`
  - Config: `ingestion.rate_limit_delay`, `max_retries`, `backoff_base`, `backoff_max` in `config/default.yaml:8-13`

**News / Sentiment:**
- Finnhub (`/v1/company-news` endpoint) — financial news for sentiment analysis
  - SDK/Client: `httpx.AsyncClient` via `FinnhubClient` (`data/news/client.py:23`)
  - Auth: `FINNHUB_API_KEY` env var (read in `agents/sentiment_analyst.py:284`; **never logged** — see `data/news/client.py:27`)
  - Endpoint: `https://finnhub.io/api/v1` default (`data/news/client.py:36`)
  - Page size: 10 articles/request, 30s timeout (`data/news/client.py:37-38`)
  - Error model: `FinnhubError` raised on non-2xx (`data/news/client.py:19`)
  - **Note:** module docstrings in `data/news/client.py` and `agents/sentiment_analyst.py` still mention "NewsAPI" — stale; the implementation is Finnhub.

**LLM Providers (model routing):**
- Ollama (default local) — `ollama:llama3` (fast), `ollama:phi3` (reasoning) per `config/default.yaml:64-66`
  - Provider string format `provider:model`, validated against a frozenset of 15 providers (`orchestration/router.py:20-36`)
  - Supported: openai, anthropic, azure_openai, google_vertexai, google_genai, mistralai, groq, cohere, fireworks, together, ai21, bedrock, huggingface, deepseek, ollama
  - Used by: model router (`orchestration/router.py`), earnings summarization (`llm/earnings.py`), SEC filings (`llm/sec_filings.py`)
  - Sentiment LLM fallback: when FinBERT confidence < 0.4 (`LLM_FALLBACK_THRESHOLD`), the fast LLM re-classifies the article (`agents/sentiment_analyst.py:145-168`)

**HuggingFace Hub (implicit):**
- `ProsusAI/finbert` model — downloaded lazily via `transformers.pipeline` singleton in `agents/sentiment_analyst.py:67-82` (CPU, `device=-1`, `truncation=True`)

## Data Storage

**Databases:**
- PostgreSQL / TimescaleDB
  - Connection: `postgresql+asyncpg://finpred:<pwd>@localhost:5432/fin_prediction` — built by `DatabaseSettings.url` (`config/settings.py:44`)
  - Client: SQLAlchemy 2.0 async (`async_sessionmaker`, `create_async_engine`) in `data/storage/engine.py`
  - Sync variant: `get_sync_session()` strips `+asyncpg` for backtest runner (`data/storage/engine.py:66`)
  - **Schema creation:** runtime via `Base.metadata.create_all` in `backtest/runner.py:_ensure_tables()` — **no Alembic migrations**

**ORM Models / Tables:**
- `OhlcvRow` — OHLCV price bars with `GapStatus` enum + `available_at` for point-in-time integrity (`data/models/ohlcv.py`)
- `IndicatorRow` — 25 pre-computed technical indicators, wide schema (`data/models/indicators.py`)
- `PredictionCycleRow` — audit trail with `JSONB` blackboard snapshot (`orchestration/persistence.py:19`)
- Backtest models in `backtest/db_models.py` (`BacktestRunRow`)

**File Storage:**
- Local filesystem only — SQLite checkpoint DB (`checkpoints.db` default, `:memory:` for tests) in `orchestration/graph.py:98`
- Research artifacts: `research/artifacts/`, `research/experiments/`

**Caching:**
- In-process only — module-level singletons (e.g. `_LAST_BIAS_CACHE` in `agents/technical_analyst.py:50`, `_finbert` in `agents/sentiment_analyst.py:57`, `_router` in `:58`)
- No Redis / external cache detected

## Authentication & Identity

**Auth Provider:**
- Not applicable — no user-facing auth; this is a research/internal platform
- Outbound API auth only: `FINNHUB_API_KEY` env var for Finnhub

## Monitoring & Observability

**Error Tracking:**
- None (no Sentry, Datadog, or equivalent detected)

**Logs:**
- structlog with JSON output (`logging.json_output: true` in `config/default.yaml:60-62`)
- Configured in `log_config/config.py`, initialized at CLI startup (`__main__.py:20` → `configure_logging()`)
- Logger convention: `structlog.get_logger("fin_prediction")` reused across all modules
- Structured event names: `finnhub_request_start`, `finnhub_http_error`, `technical_analysis_start`, `prediction_cycle_complete`, etc.
- LangGraph checkpoints → `checkpoints.db` (SQLite) for cycle replay/resume

## CI/CD & Deployment

**Hosting:**
- Local / on-prem only — no cloud deployment config detected

**CI Pipeline:**
- None — no `.github/workflows/`, `.gitlab-ci.yml`, or equivalent in the repo (verified via glob)

## Environment Configuration

**Required env vars:**
- `FINNHUB_API_KEY` — for sentiment analysis (else agent returns disabled neutral report, `agents/sentiment_analyst.py:284-290`)
- Database credentials — in `config/default.yaml` (NOT env, by default); password `finpred_dev`

**`.env` loading:**
- **Yes** — `python-dotenv` (`>=1.0`) is a dependency (`pyproject.toml:35`); `load_dotenv()` called at CLI startup in `__main__.py:19` before logging/CLI run
- `.env` reads are denied by the ZCode/GSD `settings.json` permissions (defense-in-depth)

**Optional env vars:**
- LLM provider keys (e.g. `OPENAI_API_KEY`) — only if model routing is switched off Ollama defaults in `config/default.yaml`

**Secrets location:**
- `.env` file (gitignored) loaded via python-dotenv → `os.environ`
- DB password hardcoded as default in `config/default.yaml:5` (`finpred_dev`) and `config/settings.py` — **production risk** (flagged in CONCERNS.md)
- No `.env.example` template detected (onboarding gap)

## Webhooks & Callbacks

**Incoming:**
- None

**Outgoing:**
- None (HTTP clients are pull-only: yfinance fetch, Finnhub query, LLM invoke)

---

*Integration audit: 2026-06-19*
