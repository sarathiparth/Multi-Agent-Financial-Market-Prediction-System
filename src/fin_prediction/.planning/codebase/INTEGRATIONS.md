# External Integrations

**Analysis Date:** 2026-06-19

## APIs & External Services

**Market Data:**
- Yahoo Finance — primary OHLCV source
  - SDK/Client: `yfinance` library wrapped by `YahooFinanceSource` (`data/ingest/yahoo_source.py:25`)
  - Auth: none (public); custom `User-Agent` header via reusable `requests.Session` (`config/default.yaml:15`)
  - Rate limiting: 3–5s delay between ticker requests, exponential backoff (1s/2s/4s, max 3 retries) — `data/ingest/yahoo_source.py:43-50`

**News / Sentiment:**
- NewsAPI (`/v2/everything` endpoint) — financial news articles for sentiment
  - SDK/Client: `httpx` async via `NewsApiClient` (`data/news/client.py:38`)
  - Auth: `NEWSAPI_KEY` env var (read in `agents/sentiment_analyst.py:281`; never logged — see `data/news/client.py:42`)
  - Curated financial sources: bloomberg, reuters, wsj, etc. (`data/news/client.py:20-29`)

**LLM Providers (model routing):**
- Ollama (default local) — `ollama:llama3` (fast), `ollama:phi3` (reasoning) per `config/default.yaml:64-66`
  - Supported providers (validated set): openai, anthropic, azure_openai, google_vertexai, google_genai, mistralai, groq, cohere, fireworks, together, ai21, bedrock, huggingface, deepseek, ollama — `orchestration/router.py:20-36`
  - Used by: earnings summarization (`llm/earnings.py`), SEC filings (`llm/sec_filings.py`), model router (`orchestration/router.py`)

**HuggingFace Hub (implicit):**
- `ProsusAI/finbert` model — downloaded lazily via `transformers.pipeline` singleton in `agents/sentiment_analyst.py:57`

## Data Storage

**Databases:**
- PostgreSQL / TimescaleDB
  - Connection: `postgresql+asyncpg://finpred:<pwd>@localhost:5432/fin_prediction` — built by `DatabaseSettings.url` (`config/settings.py:44`)
  - Client: SQLAlchemy 2.0 async (`async_sessionmaker`, `create_async_engine`) in `data/storage/engine.py`
  - Sync variant: `get_sync_session()` strips `+asyncpg` for backtest runner (`data/storage/engine.py:66`)
  - **Note:** no Alembic migrations detected — schema inferred from ORM models + likely auto-created

**ORM Models / Tables:**
- `OhlcvRow` — OHLCV price bars (`data/models/ohlcv.py`)
- `IndicatorRow` — 25 pre-computed technical indicators (`data/models/indicators.py`)
- `PredictionCycleRow` — audit trail with `JSONB` blackboard snapshot (`orchestration/persistence.py:19`)
- Backtest models in `backtest/db_models.py`

**File Storage:**
- Local filesystem only — SQLite checkpoint DB (`checkpoints.db` default, `:memory:` for tests) in `orchestration/graph.py:98`
- Research artifacts: `research/artifacts/`, `research/experiments/`

**Caching:**
- In-process only — module-level dicts (e.g. `_LAST_BIAS_CACHE` in `agents/technical_analyst.py:50`, `_finbert` singleton in `agents/sentiment_analyst.py:57`)
- No Redis / external cache detected

## Authentication & Identity

**Auth Provider:**
- Not applicable — no user-facing auth; this is a research/internal platform
- Outbound API auth only: `NEWSAPI_KEY` env var for NewsAPI

## Monitoring & Observability

**Error Tracking:**
- None (no Sentry, Datadog, or equivalent detected)

**Logs:**
- structlog with JSON output (`logging.json_output: true` in `config/default.yaml:60-62`)
- Configured in `log_config/config.py`, initialized at CLI startup (`__main__.py:17` → `configure_logging()`)
- Logger convention: `structlog.get_logger("fin_prediction")` reused across all modules
- LangGraph checkpoints → `checkpoints.db` (SQLite) for cycle replay/resume

## CI/CD & Deployment

**Hosting:**
- Local / on-prem only — no cloud deployment config detected

**CI Pipeline:**
- None — no `.github/workflows/`, `.gitlab-ci.yml`, or equivalent in the repo

## Environment Configuration

**Required env vars:**
- `NEWSAPI_KEY` — for sentiment analysis (else agent returns disabled neutral report, `agents/sentiment_analyst.py:281-289`)
- LLM provider keys (optional) — only if model routing is switched off Ollama defaults in `config/default.yaml`

**Optional env vars:**
- Database credentials may be overridden via `config/default.yaml` rather than env (no `pydantic-settings` env prefix detected)

**Secrets location:**
- `.env` handling: **none detected** — no `python-dotenv`, no `.env` loader; API keys read directly via `os.environ.get()`
- DB password hardcoded as default in `config/default.yaml:5` (`finpred_dev`) and `config/settings.py` — production risk
- `settings.json` permissions (ZCode/GSD) deny reads of `.env`, `.env.*`, `.secrets`

## Webhooks & Callbacks

**Incoming:**
- None

**Outgoing:**
- None (HTTP clients are pull-only: yfinance fetch, NewsAPI query, LLM invoke)

---

*Integration audit: 2026-06-19*
