# Phase 04: Sentiment Analysis Agent - Pattern Map

**Mapped:** 2026-06-14
**Files analyzed:** 8
**Analogs found:** 7 / 8

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `src/fin_prediction/agents/sentiment_analyst.py` | service | request-response | `src/fin_prediction/agents/technical_analyst.py` | exact |
| `src/fin_prediction/data/news/client.py` | service | request-response | `src/fin_prediction/data/ingest/yahoo_source.py` | role-match |
| `src/fin_prediction/data/news/models.py` | model | transform | `src/fin_prediction/orchestration/blackboard.py` | role-match |
| `src/fin_prediction/data/news/__init__.py` | config | — | `src/fin_prediction/agents/__init__.py` | role-match |
| `src/fin_prediction/agents/__init__.py` | config | — | `src/fin_prediction/agents/__init__.py` | exact (modify in place) |
| `pyproject.toml` | config | — | `pyproject.toml` | exact (modify in place) |
| `tests/test_sentiment_analyst.py` | test | — | `tests/test_technical_analyst.py` | exact |
| `tests/conftest.py` | test | — | `tests/conftest.py` | exact (modify in place) |

## Pattern Assignments

### `src/fin_prediction/agents/sentiment_analyst.py` (service, request-response)

**Analog:** `src/fin_prediction/agents/technical_analyst.py`

**Imports pattern** (lines 11-25 of `technical_analyst.py`):
```python
import asyncio
from collections import Counter
from typing import Literal

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fin_prediction.data.models.indicators import IndicatorRow
from fin_prediction.data.models.ohlcv import GapStatus, OhlcvRow
from fin_prediction.data.storage.engine import get_session
from fin_prediction.data.storage.repository import get_latest_indicators
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import register_agent
```

**Agent entry point + registration pattern** (lines 550-562 of `technical_analyst.py`):
```python
def technical_analyst(ticker: str) -> AgentReport:
    """Synchronous entry point used by the orchestration graph.

    Bridges the sync LangGraph node execution to the async analysis core.
    """
    return asyncio.run(_analyze(ticker))


# ---------------------------------------------------------------------------
# Auto-register at import time
# ---------------------------------------------------------------------------

register_agent("technical_analyst", technical_analyst)
```

**Async core + safe-report pattern** (lines 480-532 of `technical_analyst.py`):
```python
def _safe_report(ticker: str, reason: str) -> AgentReport:
    """Return a safe neutral report with the given reasoning text."""
    return AgentReport(
        agent_id="technical_analyst",
        direction="neutral",
        confidence=0.0,
        reasoning=reason,
    )


async def _analyze(ticker: str) -> AgentReport:
    """Async core: fetch latest indicators + price, evaluate, return report."""
    log = logger.bind(agent_id="technical_analyst", ticker=ticker)
    log.info("technical_analysis_start")

    try:
        # ... analysis logic ...
        report = AgentReport(
            agent_id="technical_analyst",
            direction=direction,  # type: ignore[arg-type]
            confidence=confidence,
            reasoning=reasoning,
        )
        log.info("technical_analysis_complete", direction=direction, confidence=confidence)
        return report

    except Exception:
        log.error("technical_analysis_failed")
        return _safe_report(ticker, f"Technical analysis failed for {ticker}; returning neutral.")
```

**Reasoning length constraint** (line 422 of `technical_analyst.py`):
```python
return reasoning[:10000]
```

**Application to sentiment analyst:**
- Import `AgentReport` from `fin_prediction.orchestration.blackboard` and `register_agent` from `fin_prediction.orchestration.registry`.
- Use `structlog.get_logger("fin_prediction")` and bind `agent_id="sentiment_analyst"` plus `ticker`.
- Define `sentiment_analyst(ticker: str) -> AgentReport` as the sync wrapper returning `asyncio.run(_analyze(ticker))`.
- Define `async def _analyze(ticker: str) -> AgentReport` as the async core.
- Return `_safe_report()` on any exception so the agent never aborts the prediction cycle.
- Call `register_agent("sentiment_analyst", sentiment_analyst)` at module bottom.
- Truncate `reasoning` to 10,000 characters to satisfy `AgentReport.max_length`.

---

### `src/fin_prediction/data/news/client.py` (service, request-response)

**Analog:** `src/fin_prediction/data/ingest/yahoo_source.py`

**Async external API fetch pattern** (lines 91-158 of `yahoo_source.py`):
```python
async def _fetch_with_retry(
    self,
    ticker: str,
    start: date | None = None,
    end: date | None = None,
) -> pd.DataFrame:
    last_exception: Exception | None = None

    for attempt in range(1 + self._max_retries):
        try:
            df = await asyncio.to_thread(...)
            return df

        except Exception as e:
            last_exception = e
            if attempt < self._max_retries:
                backoff = min(
                    self._backoff_base * (2**attempt),
                    self._backoff_max,
                )
                logger.warning(
                    "fetch_retry",
                    ticker=ticker,
                    attempt=attempt + 1,
                    max_retries=self._max_retries,
                    backoff=backoff,
                    error=str(e),
                )
                await asyncio.sleep(backoff)
            else:
                logger.error(
                    "fetch_failed",
                    ticker=ticker,
                    attempts=attempt + 1,
                    error=str(e),
                )

    if last_exception is not None:
        raise last_exception

    return pd.DataFrame()
```

**Async client lifecycle pattern** (lines 43-71, 195-198 of `yahoo_source.py`):
```python
def __init__(
    self,
    rate_limit_delay: int = 4,
    user_agent: str | None = None,
    max_retries: int = 3,
    backoff_base: int = 1,
    backoff_max: int = 4,
) -> None:
    self._delay = rate_limit_delay
    self._max_retries = max_retries
    self._backoff_base = backoff_base
    self._backoff_max = backoff_max
    self._last_request_time: float = 0.0

    self._session = requests.Session()
    self._session.headers.update({
        "User-Agent": user_agent or "fin-prediction/0.1.0",
    })

async def close(self) -> None:
    """Clean up the reusable HTTP session."""
    self._session.close()
    logger.debug("yahoo_source_session_closed")
```

**Application to NewsAPI client:**
- Use `httpx.AsyncClient` (already a dev dependency) instead of `requests.Session`.
- Accept `api_key: str`, `base_url: str = "https://newsapi.org/v2"`, `page_size: int = 10`, and `timeout: float = 30.0` in `__init__`.
- Provide `async def fetch_articles(self, ticker: str) -> list[Article]`.
- Build `params` with `q`, `from`, `to`, `language="en"`, `sortBy="relevancy"`, `pageSize`, and `apiKey`.
- Call `await self._client.get("/everything", params=params)` and `response.raise_for_status()`.
- Validate response shape via the Pydantic `Article` model (see next section).
- Do not retry on 4xx errors (e.g., 401 invalid key, 429 rate limit); log and raise a domain exception or return empty list as decided by the agent.

---

### `src/fin_prediction/data/news/models.py` (model, transform)

**Analog:** `src/fin_prediction/orchestration/blackboard.py`

**Pydantic model pattern** (lines 15-27 of `blackboard.py`):
```python
class AgentReport(BaseModel):
    """Report from a single analyst agent (D-08).

    Frozen model — agent reports are immutable once created.
    String fields have max_length constraints per V5 input validation.
    """

    model_config = {"frozen": True}

    agent_id: str = Field(max_length=64, description="Unique agent identifier")
    direction: Literal["bullish", "bearish", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(max_length=10000, description="Free-text reasoning supporting the signal")
```

**Application to Article model:**
- Define `class Article(BaseModel)` with fields: `title: str`, `description: str | None`, `url: HttpUrl`, `published_at: datetime`, `source: str`.
- Use Pydantic `Field` for descriptions and constraints where helpful (e.g., `max_length` on strings).
- Do not mark frozen unless immutability is required.
- Provide a helper `@property` or method for classification text such as `classification_text` returning `title + " " + (description or "")`.

---

### `src/fin_prediction/data/news/__init__.py` (config)

**Analog:** `src/fin_prediction/agents/__init__.py`

**Package init pattern** (lines 1-3 of `agents/__init__.py`):
```python
"""Agent package — importing triggers technical analyst registration."""

from fin_prediction.agents.technical_analyst import technical_analyst
```

**Application:**
- Create the file with a short docstring describing the news subpackage.
- Optionally re-export `NewsApiClient` and `Article` so callers can `from fin_prediction.data.news import NewsApiClient, Article`.

---

### `src/fin_prediction/agents/__init__.py` (config, modify in place)

**Analog:** current `src/fin_prediction/agents/__init__.py`

**Import-to-trigger-registration pattern** (lines 1-3):
```python
"""Agent package — importing triggers technical analyst registration."""

from fin_prediction.agents.technical_analyst import technical_analyst
```

**Application:**
- Add `from fin_prediction.agents.sentiment_analyst import sentiment_analyst` so CLI/graph imports discover and register the sentiment agent.
- Keep docstring updated to mention both agents.

---

### `pyproject.toml` (config, modify in place)

**Analog:** current `pyproject.toml`

**Dependency declaration pattern** (lines 7-26):
```toml
[tool.poetry.dependencies]
python = "^3.14"
typer = "0.26.7"
rich = "15.0.0"
sqlalchemy = {extras = ["asyncio"], version = "2.0.50"}
asyncpg = "0.31.0"
alembic = "1.18.4"
ta-lib = "0.6.8"
yfinance = "1.4.1"
exchange-calendars = "4.13.2"
structlog = "26.1.0"
pydantic = "2.13.4"
pydantic-settings = "2.14.1"
pyyaml = "6.0.3"
pandas = ">=2.0"
numpy = ">=2.0"
langgraph = "^1.2.5"
langgraph-checkpoint-sqlite = "^3.1.0"
langchain-core = "^1.4.7"
aiosqlite = "^0.20"
```

**Application:**
- Add `transformers = "^5.11"` and `torch = "^2.12"` under `[tool.poetry.dependencies]`.
- Move `httpx` from `[tool.poetry.group.dev.dependencies]` to `[tool.poetry.dependencies]` if the agent now requires it at runtime for NewsAPI calls (it is already in dev deps and installed).

---

### `tests/test_sentiment_analyst.py` (test)

**Analog:** `tests/test_technical_analyst.py`

**Test isolation pattern** (lines 24-28, 49-53):
```python
def _clear_bias_cache():
    """Clear the module-level last-known bias cache for test isolation."""
    from fin_prediction.agents.technical_analyst import _LAST_BIAS_CACHE

    _LAST_BIAS_CACHE.clear()


class TestTechnicalAnalyst:
    def setup_method(self):
        """Reset agent registry and bias cache before each test."""
        clear_agents()
        _clear_bias_cache()
```

**Agent registration structural test** (lines 66-82):
```python
def test_agent_registered(self):
    """Importing fin_prediction.agents registers the technical analyst."""
    import importlib
    import sys

    import fin_prediction.agents.technical_analyst as ta_module
    from fin_prediction.orchestration.registry import get_registered_agents

    module = sys.modules.get("fin_prediction.agents.technical_analyst", ta_module)
    importlib.reload(module)
    agents = get_registered_agents()
    assert "technical_analyst" in agents
    report = agents["technical_analyst"]("AAPL")
    assert isinstance(report, AgentReport)
    assert report.agent_id == "technical_analyst"
```

**Async core direct test** (lines 107-136):
```python
@pytest.mark.asyncio
async def test_reads_precomputed_indicators(self, patched_get_session):
    """_analyze reads the latest IndicatorRow for the ticker."""
    from fin_prediction.agents.technical_analyst import _analyze

    today = date(2026, 6, 13)
    session = patched_get_session
    # ... add rows ...
    await session.commit()

    report = await _analyze("AAPL")
    assert isinstance(report, AgentReport)
```

**Asyncio bridge test** (lines 759-766):
```python
def test_asyncio_run_bridge(self):
    """The sync wrapper runs the async core without errors."""
    from fin_prediction.agents.technical_analyst import technical_analyst

    report = technical_analyst("AAPL")
    assert isinstance(report, AgentReport)
    assert report.agent_id == "technical_analyst"
```

**Application:**
- Use `setup_method` to call `clear_agents()` from `fin_prediction.orchestration.registry`.
- Test `sentiment_analyst("AAPL")` returns an `AgentReport` with `agent_id="sentiment_analyst"` and valid direction/confidence/reasoning.
- Test `_analyze` directly with `@pytest.mark.asyncio` and mocked `httpx` responses.
- Stub `_get_finbert()` in unit tests to avoid model download.
- Verify FinBERT is primary by asserting no direct `langchain`/`openai`/`anthropic` imports in `sentiment_analyst.py` (mirror `test_no_llm_calls`).
- Verify `reasoning` contains source URLs for every headline/score.

---

### `tests/conftest.py` (test config, modify in place)

**Analog:** current `tests/conftest.py`

**Fixture pattern** (lines 90-109):
```python
@pytest_asyncio.fixture
async def db_session(
    db_engine: AsyncEngine,
) -> AsyncGenerator[AsyncSession, None]:
    """Provide an async session with tables created before yield and dropped after."""
    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSession(db_engine, expire_on_commit=False) as session:
        yield session

    async with db_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
```

**Application:**
- Add a `newsapi_client` fixture that returns a `NewsApiClient` bound to a test API key.
- Add a `mocked_articles` fixture returning a list of `Article` instances for consistent test data.
- No DB fixture changes are required because articles are in-memory only.

---

## Shared Patterns

### Agent Registration
**Source:** `src/fin_prediction/orchestration/registry.py` (lines 12-19)
**Apply to:** `src/fin_prediction/agents/sentiment_analyst.py`
```python
def register_agent(agent_id: str, node_fn: Callable) -> None:
    _AGENT_REGISTRY[agent_id] = node_fn
```
Call `register_agent("sentiment_analyst", sentiment_analyst)` at module level so the LangGraph fan-out node discovers it.

### AgentReport Contract
**Source:** `src/fin_prediction/orchestration/blackboard.py` (lines 15-27)
**Apply to:** `src/fin_prediction/agents/sentiment_analyst.py`
```python
class AgentReport(BaseModel):
    model_config = {"frozen": True}

    agent_id: str = Field(max_length=64, description="Unique agent identifier")
    direction: Literal["bullish", "bearish", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(max_length=10000, description="Free-text reasoning supporting the signal")
```
All agent reports must set `agent_id`, `direction`, `confidence`, and `reasoning`; `reasoning` must be truncated to 10,000 characters.

### Sync/Async Bridge
**Source:** `src/fin_prediction/agents/technical_analyst.py` (lines 550-555)
**Apply to:** `src/fin_prediction/agents/sentiment_analyst.py`
```python
def technical_analyst(ticker: str) -> AgentReport:
    return asyncio.run(_analyze(ticker))
```
Expose `sentiment_analyst(ticker)` as the sync entry point and `_analyze(ticker)` as the async core for direct testing.

### Safe Fallback Report
**Source:** `src/fin_prediction/agents/technical_analyst.py` (lines 480-488, 530-532)
**Apply to:** `src/fin_prediction/agents/sentiment_analyst.py`
```python
def _safe_report(ticker: str, reason: str) -> AgentReport:
    return AgentReport(
        agent_id="technical_analyst",
        direction="neutral",
        confidence=0.0,
        reasoning=reason,
    )

# inside _analyze:
except Exception:
    log.error("technical_analysis_failed")
    return _safe_report(ticker, f"Technical analysis failed for {ticker}; returning neutral.")
```
Wrap the entire async core in try/except and return a neutral report on failure so one agent cannot crash the prediction cycle.

### Structured Logging
**Source:** `src/fin_prediction/agents/technical_analyst.py` (lines 26, 492-493, 527)
**Apply to:** `src/fin_prediction/agents/sentiment_analyst.py` and `src/fin_prediction/data/news/client.py`
```python
logger = structlog.get_logger("fin_prediction")

log = logger.bind(agent_id="technical_analyst", ticker=ticker)
log.info("technical_analysis_start")
log.info("technical_analysis_complete", direction=direction, confidence=confidence)
```
Bind `agent_id` and `ticker` at the start of each analysis; log start, completion, and failure events.

### ModelRouter LLM Fallback
**Source:** `src/fin_prediction/orchestration/router.py` (lines 40-54)
**Apply to:** `src/fin_prediction/agents/sentiment_analyst.py`
```python
class ModelRouter:
    def __init__(self, config: ModelConfig) -> None:
        self._config = config
        self._fast_model = init_chat_model(config.fast_model)
        self._reasoning_model = init_chat_model(config.reasoning_model)

    def get_fast_model(self) -> BaseChatModel:
        return self._fast_model
```
Accept an optional `ModelRouter` argument in sentiment functions; only call `router.get_fast_model().invoke(...)` when `router` is not `None` and FinBERT confidence is below 0.4. Catch all LLM exceptions and keep the FinBERT result.

### Package Init Import-for-Side-Effects
**Source:** `src/fin_prediction/__main__.py` (lines 10-12)
**Apply to:** `src/fin_prediction/agents/__init__.py`
```python
# Import agents package to trigger agent registration side-effects
import fin_prediction.agents  # noqa: F401
```
The CLI already imports the agents package; adding the sentiment analyst import to `agents/__init__.py` is sufficient for auto-discovery.

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| *(none)* | — | — | All planned files have a codebase analog. |

## Metadata

**Analog search scope:**
- `src/fin_prediction/agents/`
- `src/fin_prediction/data/ingest/`
- `src/fin_prediction/data/models/`
- `src/fin_prediction/orchestration/`
- `src/fin_prediction/config/`
- `tests/`
- `pyproject.toml`

**Files scanned:** 18
**Pattern extraction date:** 2026-06-14
