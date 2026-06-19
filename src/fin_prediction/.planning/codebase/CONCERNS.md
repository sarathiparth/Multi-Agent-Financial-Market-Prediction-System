# Codebase Concerns

**Analysis Date:** 2026-06-19

## Tech Debt

**Ingestion pipeline stubs (Phase 1 leftovers):**
- Issue: Gap detection and indicator computation are marked as stubs in the ingestion pipeline
- Files: `data/ingest/ingestion.py:142-143, 218, 224, 229`
- Impact: Ingestion may not actually compute indicators / detect gaps as documented in the docstring steps; risk of silent no-ops in production
- Fix approach: Verify whether `gap_detector.py` / `data/indicators/calculator.py` are wired in; replace stub markers with real calls or remove misleading docstring steps

**RiskAssessment stub (Phase 6 placeholder):**
- Issue: `RiskAssessment` model is explicitly a stub waiting for Phase 6
- Files: `orchestration/blackboard.py:55-64`
- Impact: `risk_check_node` returns zeroed metrics (volatility, VaR, position size all default 0.0); risk gating is non-functional until Phase 6 lands
- Fix approach: Implement real risk computation in `orchestration/nodes/risk_check.py` as part of Phase 6 backtesting framework (per `PROJECT.md` active items)

**`init_engine` / `close_engine` no-ops:**
- Issue: Public lifecycle functions retained for backward compat but do nothing
- Files: `data/storage/engine.py:29-40`
- Impact: Callers that call `init_engine(settings)` believe they've initialized the engine; in reality engines are created per `get_session()` call. Misleading API surface.
- Fix approach: Either remove the no-op functions or restore real semantics; update callers (e.g. `orchestration/graph.py:147,158`)

**Version-string drift:**
- Issue: `pyproject.toml` declares `version = "2.0.0"` and `user_agent: fin-prediction/2.0.0...` (`config/default.yaml:15`), but `IngestionSettings.user_agent` default is `"fin-prediction/0.1.0 (research project)"` (`config/settings.py:56`)
- Files: `pyproject.toml`, `config/default.yaml:15`, `config/settings.py:56`
- Impact: Inconsistent identity string sent to external services depending on whether YAML is loaded
- Fix approach: Single-source the version (e.g. read from `importlib.metadata`) and use it in both defaults

## Known Bugs

**Single-row indicator limitation (technical analyst):**
- Symptoms: OBV vote is always neutral ("single-row limitation") — `agents/technical_analyst.py:248-249`
- Files: `agents/technical_analyst.py:_vote_volume`
- Trigger: Any technical analysis cycle (inherent — only the latest `IndicatorRow` is fetched)
- Workaround: Documented as neutral vote; no runtime failure

**Tie-resolution depends on persisted history:**
- Symptoms: When 25 votes tie, direction falls back to last-known bias from `prediction_cycles` table; if no prior cycle exists, defaults to neutral (`agents/technical_analyst.py:510-517`)
- Files: `agents/technical_analyst.py:_fetch_last_known_bias`, `_LAST_BIAS_CACHE`
- Trigger: First-ever cycle for a ticker, or cleared cache
- Workaround: Returns neutral with preserved confidence

## Security Considerations

**Hardcoded database password defaults:**
- Risk: `config/default.yaml:5` ships `password: finpred_dev`; `DatabaseSettings.password` defaults to the same (`config/settings.py`). If deployed with defaults, the DB is reachable with a known credential.
- Files: `config/default.yaml:1-6`, `config/settings.py` (DatabaseSettings)
- Current mitigation: `DatabaseSettings.url` uses `Field(exclude=True)` so the password isn't serialized; `settings.json` (ZCode/GSD) denies `.env` reads
- Recommendations: Remove the default password; require `FIN_PRED_DB_PASSWORD` env var; add `.env.example` documenting required vars; load via `python-dotenv` or `pydantic-settings` env prefix

**No `.env` loading mechanism:**
- Risk: Secrets must be set in the OS environment manually; `NEWSAPI_KEY` is read via bare `os.environ.get()` (`agents/sentiment_analyst.py:281`). Easy to forget in deployment; no `.env` template.
- Files: `agents/sentiment_analyst.py:281`
- Current mitigation: Missing key → agent returns disabled report (graceful)
- Recommendations: Adopt `pydantic-settings` with an env prefix + optional `.env` file; add `.env.example`

**No dependency on secrets scanning in CI:**
- Risk: Without CI (none detected) there's no automated check that secrets aren't committed
- Files: repo-wide
- Current mitigation: `.gitignore` exists (modified per git status); GSD hooks run a prompt-injection/read-injection scanner but not a commit secret scan
- Recommendations: Add a pre-commit secret scanner (e.g. `detect-secrets` or `gitleaks`) and a CI pipeline

## Performance Bottlenecks

**Per-scope SQLAlchemy engine churn:**
- Problem: Every `get_session()` call creates and disposes a fresh `create_async_engine` (`data/storage/engine.py:52-63`)
- Files: `data/storage/engine.py:43-63`
- Cause: Workaround for multiple `asyncio.run()` event loops created by sync graph nodes; SQLAlchemy engines are bound to a single event loop
- Improvement path: Migrate the graph to async node execution so a single shared engine can be reused; or pool engines per event loop with a `weakref`-keyed cache

**FinBERT model loaded lazily but not pinned:**
- Problem: First sentiment cycle downloads `ProsusAI/finbert` from HuggingFace Hub (network latency, multi-hundred-MB download)
- Files: `agents/sentiment_analyst.py:57` (`_finbert` singleton)
- Cause: Lazy `transformers.pipeline` initialization with no local model cache pre-warm
- Improvement path: Pre-download the model in setup; cache to a known dir; add a readiness check at startup

**yfinance rate-limit serializes ingestion:**
- Problem: 3–5s delay between every ticker request (`config/default.yaml:9`, `data/ingest/yahoo_source.py`)
- Files: `data/ingest/yahoo_source.py`
- Cause: Intentional rate limiting to avoid Yahoo IP bans
- Improvement path: Acceptable for batch; for larger universes consider async fan-out with a global rate limiter

## Fragile Areas

**Sync↔async thread bridge in agents:**
- Files: `agents/technical_analyst.py:552-566`
- Why fragile: The fallback `ThreadPoolExecutor(max_workers=1)` + `asyncio.run` is a workaround for "loop already running" errors; subtle deadlocks or "coroutine never awaited" warnings are possible if the pattern is copied incorrectly
- Safe modification: Preserve the try/except `RuntimeError` shape; never call `asyncio.run` inside an already-running loop
- Test coverage: Bridge path likely untested directly (no test file for `technical_analyst.py` observed)

**Ensemble node (746 lines, largest file):**
- Files: `orchestration/nodes/ensemble.py`
- Why fragile: Single file mixes voting, weight computation, correlation penalty, recommendation mapping, and audit-trail generation; high cognitive load; floating-point tie handling within `1e-9` epsilon
- Safe modification: Each pure helper (`_compute_initial_weights`, `_weighted_vote`) is independently testable — add regression tests before changing tie/epsilon logic
- Test coverage: Partial — `test_fixes.py` covers some ensemble regression cases

**Module-level mutable singletons:**
- Files: `_LAST_BIAS_CACHE` (`agents/technical_analyst.py:50`), `_finbert`/`_router` (`agents/sentiment_analyst.py:57-58`), `_AGENT_REGISTRY` (`orchestration/registry.py:9`)
- Why fragile: Shared mutable state across cycles; test isolation requires `clear_agents()` between runs (`orchestration/registry.py:27`); cache staleness can produce stale tie-breaks
- Safe modification: Always call registry/cache reset helpers in test setup
- Test coverage: `clear_agents()` exists; bias cache reset not clearly exposed

## Scaling Limits

**Single-process orchestration:**
- Current capacity: One prediction cycle per process invocation (LangGraph `graph.invoke` is synchronous)
- Limit: No concurrent cycle execution; cycles are serialized at the process level
- Scaling path: Move to async graph execution + a worker queue; share a pooled DB engine

**SQLite checkpoint DB:**
- Current capacity: Local file (`checkpoints.db`) per host
- Limit: Not suitable for multi-host/distributed runs; file-locking contention under concurrency
- Scaling path: Use Postgres-backed LangGraph checkpointer for multi-instance deployments

## Dependencies at Risk

**`yfinance` (sole market-data source):**
- Risk: Unofficial scraping library; Yahoo can change endpoints/ban IPs without notice; no vendor SLA
- Impact: Ingestion breaks entirely; no fallback data source
- Migration plan: Add a second source adapter (e.g. Alpha Vantage, Polygon, Tiingo) behind the `DataSource` protocol (`data/ingest/datasource.py`); the protocol abstraction already exists

**`ta-lib` (native C dependency):**
- Risk: Hard to install on Windows without a prebuilt wheel; version `>=0.4.28` required
- Impact: New contributor setup friction; CI (when added) will need a TA-Lib install step
- Migration plan: Keep `ta-lib` for performance, but document the Windows install clearly; consider `pandas-ta` as a pure-Python fallback

**`langgraph` (>=0.0.40, pre-1.0):**
- Risk: Pre-1.0 API churn; `SqliteSaver.from_conn_string` and `Send` API may change
- Impact: Upgrade could break `orchestration/graph.py`
- Migration plan: Pin a known-good version; add an integration test that runs a full cycle; track LangGraph release notes

## Missing Critical Features

**No CI/CD pipeline:**
- Problem: No `.github/workflows/`, GitLab CI, or equivalent detected
- Blocks: Automated test runs on push, lint enforcement, secret scanning, cross-platform validation

**No database migrations (Alembic):**
- Problem: No `alembic/` or migrations directory; schema implied by ORM models
- Blocks: Safe schema evolution; reproducible DB state across environments; rollback support

**No `requirements.txt` lock:**
- Problem: `pyproject.toml` declares ranges, no lockfile
- Blocks: Reproducible installs; supply-chain auditing

**Fundamental & macro agents not implemented:**
- Problem: Listed as Active (not done) in `PROJECT.md`; only technical + sentiment agents registered
- Blocks: Richer ensemble; the multi-agent design intent is partially realized

## Test Coverage Gaps

**Agent modules lack dedicated unit tests:**
- What's not tested: `agents/technical_analyst.py` (vote logic, tie resolution, last-known bias) and `agents/sentiment_analyst.py` (FinBERT path) have no `test_technical_analyst.py` / `test_sentiment_analyst.py`
- Files: `agents/*.py`
- Risk: The 25-indicator voting logic and the sync↔async bridge — the most error-prone code — could regress unnoticed (only indirectly touched via `test_fixes.py:145`)
- Priority: **High**

**Orchestration graph untested end-to-end:**
- What's not tested: `build_prediction_graph()` / `run_prediction_cycle()` flow
- Files: `orchestration/graph.py`
- Risk: Node wiring changes (edge additions/removals) could silently break the cycle
- Priority: **High**

**DB repository layer untested:**
- What's not tested: `data/storage/repository.py` queries (`get_latest_indicators`, etc.)
- Files: `data/storage/repository.py`
- Risk: Query regressions (wrong ordering, missing filters) silently produce wrong signals
- Priority: **Medium** (would need integration mark + test DB)

**No coverage gate:**
- What's not tested: Coverage isn't measured or enforced
- Files: `pyproject.toml` (no `--cov-fail-under`)
- Risk: Coverage can drop unnoticed
- Priority: **Low** (add once CI exists)

---

*Concerns audit: 2026-06-19*
