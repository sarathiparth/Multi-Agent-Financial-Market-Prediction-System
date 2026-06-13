# Phase 3: Technical Analysis Agent - Research

**Researched:** 2026-06-13
**Domain:** Deterministic technical indicator signal generation, async SQLAlchemy data access, agent registration
**Confidence:** HIGH

## Summary

Phase 3 adds the first concrete analyst agent to the orchestration framework. The Technical Analysis Agent is a deterministic, LLM-free function that reads the latest pre-computed indicator row from the TimescaleDB `indicators` hypertable, applies hard-coded threshold rules across all 25 indicator columns, and returns an `AgentReport` (direction, confidence, reasoning). It registers itself with the existing agent registry via `register_agent("technical_analyst", fn)` so the Phase 2 fan-out node discovers it automatically.

**Key architectural insight:** This phase produces no new external dependencies and requires no changes to the LangGraph graph. The agent is a pure function of `(ticker) -> AgentReport` that bridges sync LangGraph node execution to async SQLAlchemy DB reads using `asyncio.run()`, exactly as the ingest node already does. All signal logic is threshold-based arithmetic, satisfying TECH-03 without any LLM calls.

**Primary recommendation:** Implement the agent as `src/fin_prediction/agents/technical_analyst.py` (a new top-level `agents` package) that imports/exports a `technical_analyst(ticker: str) -> AgentReport` callable. Register the function at module import time. Use the existing `get_session()` async context manager, query `IndicatorRow` ordered by `date DESC` with `limit(1)`, apply the 25-column voting rules from CONTEXT.md D-05/D-06/D-07, handle ties with the last-known bias from `prediction_cycles`, and return a concise reasoning string under the 10,000-char limit.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| TECH-01 | Agent computes at least 15 technical indicators (already computed in Phase 1) | Agent reads pre-computed 25-column `IndicatorRow`; no recomputation. Indicator coverage verified against `data/models/indicators.py` and `data/indicators/calculator.py`. [VERIFIED: codebase] |
| TECH-02 | Agent outputs structured report with direction, confidence (0.0-1.0), and supporting indicator values | Returns `AgentReport` Pydantic model from `orchestration/blackboard.py` with `direction`, `confidence`, and `reasoning`. Supporting values summarized in reasoning text; raw values remain in DB per D-08. [VERIFIED: codebase] |
| TECH-03 | Agent operates without LLM inference — deterministic libraries only | All signal rules are hard-coded threshold comparisons and majority voting. No LLM client imported or called. [VERIFIED: codebase] |

</phase_requirements>

## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Signal Generation Logic
- **D-01:** Standard threshold rules for all indicators — defined as hard-coded constants in the agent module
- **D-02:** All 25 indicator columns vote equally. Majority decides direction. Sub-components (`macd_signal`, `bb_upper`, `ichimoku_senkou_a`, etc.) each get one vote
- **D-03:** Thresholds are hard-coded constants in the agent module (not YAML config)
- **D-04:** Agent uses latest values only (single most recent completed trading day)
- **D-05:** Momentum rules: RSI (>70 bearish, <30 bullish), MACD (>0 bullish, <0 bearish), ROC (>0 bullish, <0 bearish), CCI (>100 bearish, <-100 bullish), Williams %R (>-20 bearish, <-80 bullish)
- **D-06:** Trend/volatility rules: close>SMA/EMA=bullish (vice versa), ADX>25=trending neutral, price>BB_upper=bearish, price<BB_lower=bullish, ATR and Keltner vote neutral (volatility context only)
- **D-07:** Volume/stochastic/Ichimoku rules: OBV rising=bullish/falling=bearish, VWAP price>line=neutral-bullish, Stoch K>80=bearish/<20=bullish, price>Ichimoku cloud=bullish/below=bearish, Tenkan>Kijun=bullish

#### Confidence Scoring
- **D-08:** Tiered confidence bands: >=80% agreement = high confidence, >=60% = medium, >50% = low
- **D-09:** Winning side's vote share determines band; direction from majority vote
- **D-10:** Ties (50/50 split or no clear majority) → neutral direction with last-known bias from DB
- **D-11:** Last-known bias read from `prediction_cycles` table (previous blackboard snapshot from Phase 2 persistence)
- **D-12:** In-memory fallback if DB unavailable (resets on process restart)

#### Data Source Strategy
- **D-13:** Agent reads pre-computed indicators from the indicators hypertable via async SQLAlchemy session — does NOT recompute from raw OHLCV

#### Async/Sync Bridge
- **D-14:** `asyncio.run()` inside the agent function to bridge async DB reads (same pattern as Phase 2 ingest_node in `orchestration/nodes/ingest.py`)
- **D-15:** Use existing `get_session()` from `data/storage/engine.py` for DB access

### the agent's Discretion
- Agent module file location and internal structure (within `orchestration/` or new `agents/` package)
- DB query details (how latest indicator row is fetched — repository function or inline query)
- Exact field mapping from 25 indicator columns to AgentReport reasoning text
- Error handling for missing indicator data (no rows found for ticker)

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Signal rule evaluation | API/Backend | — | Pure Python arithmetic on indicator values inside the agent function |
| Latest indicator retrieval | Database | API/Backend | TimescaleDB stores pre-computed indicators; agent queries via SQLAlchemy |
| Last-known bias retrieval | Database | API/Backend | `prediction_cycles` audit table holds prior blackboard snapshots |
| Agent registration | Graph Engine | — | `register_agent()` populates the Phase 2 registry that LangGraph fan-out consumes |
| Sync/async DB bridge | API/Backend | — | `asyncio.run()` wraps async repository calls inside the sync LangGraph node callable |
| Report output schema | Graph Engine | — | `AgentReport` Pydantic model is the shared blackboard contract from Phase 2 |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `sqlalchemy` | 2.0.50 | Async ORM queries for latest indicators and prior prediction cycle | Already a project dependency; existing `get_session()` and repository pattern [VERIFIED: codebase] |
| `pydantic` | 2.13.4 | `AgentReport` output validation | Already used by `orchestration/blackboard.py` [VERIFIED: codebase] |
| `structlog` | 26.1.0 | Structured logging from agent execution | Existing project logging standard [VERIFIED: codebase] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `asyncio` | stdlib | Sync/async bridge via `asyncio.run()` | Required because LangGraph `run_agent` calls sync functions while DB access is async [VERIFIED: codebase] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| New `agents/` package | Agent inside `orchestration/nodes/` | Either satisfies D-15 registration. A top-level `agents/` package scales better as more analyst types are added (sentiment, fundamental, macro) and keeps graph node wiring separate from agent business logic. |
| Inline query in agent module | Add repository function in `data/storage/repository.py` | Repository function is more testable and consistent with Phase 1 patterns, but inline query is acceptable for a single simple `ORDER BY date DESC LIMIT 1` lookup. |
| Recompute indicators from OHLCV | Read pre-computed `IndicatorRow` | Recomputing would violate D-13 and TECH-03 (still deterministic, but redundant and slower). Reading pre-computed values is the locked decision. |

**Installation:**
No new packages required for this phase. All dependencies are already in `pyproject.toml`.

**Version verification:**
```bash
python -c "import sqlalchemy; print('SQLAlchemy', sqlalchemy.__version__)"
python -c "import pydantic; print('Pydantic', pydantic.__version__)"
python -c "import structlog; print('structlog', structlog.__version__)"
```

## Package Legitimacy Audit

> This phase installs **no new external packages**. It reuses project dependencies already present in `pyproject.toml`.

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| `sqlalchemy` | PyPI | mature | major | github.com/sqlalchemy/sqlalchemy | OK | Already approved |
| `pydantic` | PyPI | mature | major | github.com/pydantic/pydantic | OK | Already approved |
| `structlog` | PyPI | mature | major | github.com/hynek/structlog | OK | Already approved |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

*No new packages discovered via WebSearch or training data are required. Existing packages were verified by direct import in the target environment.*

## Architecture Patterns

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     LangGraph Parallel Agent Analysis                    │
│                         (from Phase 2, unchanged)                        │
│  ┌──────────────┐                                                        │
│  │ route_to_    │──Send("run_agent", {ticker, agent_id})────────────────┐│
│  │ agents()     │                                                       ││
│  └──────────────┘                                                       ││
│                                                                         ││
│  ┌──────────────┐     ┌─────────────────────────────────────────────┐  ││
│  │ run_agent()  │────→│  technical_analyst(ticker)                  │  ││
│  │              │     │  ┌───────────────────────────────────────┐  │  ││
│  └──────────────┘     │  │ asyncio.run(_analyze(ticker))         │  │  ││
│                       │  │                                       │  │  ││
│                       │  │  ┌─────────────┐    ┌──────────────┐  │  │  ││
│                       │  │  │ get_session │───→│ IndicatorRow │  │  │  ││
│                       │  │  │ async ctx   │    │ latest row   │  │  │  ││
│                       │  │  └─────────────┘    └──────────────┘  │  │  ││
│                       │  │         │                    │          │  │  ││
│                       │  │         ▼                    ▼          │  │  ││
│                       │  │  ┌─────────────────────────────────┐    │  │  ││
│                       │  │  │ apply_threshold_rules(indicators)│   │  │  ││
│                       │  │  │  • 25 column votes               │   │  │  ││
│                       │  │  │  • majority direction            │   │  │  ││
│                       │  │  │  • confidence band               │   │  │  ││
│                       │  │  └─────────────────────────────────┘    │  │  ││
│                       │  │         │                                 │  │  ││
│                       │  │         ▼                                 │  │  ││
│                       │  │  ┌─────────────────────────────────┐      │  │  ││
│                       │  │  │ tie? ──→ prediction_cycles.last │      │  │  ││
│                       │  │  │         known bias               │      │  │  ││
│                       │  │  └─────────────────────────────────┘      │  │  ││
│                       │  │         │                                 │  │  ││
│                       │  │         ▼                                 │  │  ││
│                       │  │  ┌─────────────────────────────────┐      │  │  ││
│                       │  │  │ AgentReport(direction, conf,    │      │  │  ││
│                       │  │  │ reasoning)                      │      │  │  ││
│                       │  │  └─────────────────────────────────┘      │  │  ││
│                       │  └───────────────────────────────────────┘  │  ││
│                       └─────────────────────────────────────────────┘  ││
│                                   │                                      ││
│                                   ▼                                      ││
│                         ┌─────────────────┐                              ││
│                         │ agent_reports[] │ (operator.add reducer)       ││
│                         │ on blackboard   │                              ││
│                         └─────────────────┘                              ││
└─────────────────────────────────────────────────────────────────────────┘
```

**Data flow:** `run_agent` receives `{ticker, agent_id}` → looks up registered `technical_analyst` → calls `technical_analyst(ticker)` → `asyncio.run(_analyze(ticker))` opens async session → fetches latest `IndicatorRow` and latest `OhlcvRow.close` → applies threshold rules to all 25 columns → if tie, fetches last-known bias from `prediction_cycles` → builds `AgentReport` → returns to `run_agent`, which appends it to `agent_reports` via the reducer.

### Recommended Project Structure
```
src/fin_prediction/
├── agents/
│   ├── __init__.py              # imports technical_analyst to trigger registration
│   └── technical_analyst.py     # threshold rules, DB query, AgentReport builder
├── orchestration/
│   ├── registry.py              # existing register_agent() — no changes
│   ├── blackboard.py            # existing AgentReport — no changes
│   └── nodes/
│       └── analysis.py          # existing run_agent() — no changes
├── data/
│   ├── models/
│   │   └── indicators.py        # existing IndicatorRow — no changes
│   └── storage/
│       ├── engine.py            # existing get_session() — no changes
│       └── repository.py        # optional: add get_latest_indicators()
└── orchestration/
    └── persistence.py           # existing PredictionCycleRow — no changes
```

### Pattern 1: Pure Function Agent with Sync/Async Bridge
**What:** The agent exposes a sync callable `technical_analyst(ticker) -> AgentReport` for LangGraph compatibility, while internally using `asyncio.run()` to execute async DB queries through the existing `get_session()` context manager.
**Source:** [CITED: docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html — Using AsyncSession] and existing `orchestration/nodes/ingest.py` [VERIFIED: codebase]
**When to use:** Always for deterministic agents in this graph that need DB access.
**Example:**
```python
# src/fin_prediction/agents/technical_analyst.py
import asyncio
from typing import Literal

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fin_prediction.data.models.indicators import IndicatorRow
from fin_prediction.data.storage.engine import get_session
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import register_agent

logger = structlog.get_logger("fin_prediction")

Signal = Literal["bullish", "bearish", "neutral"]


async def _fetch_latest_indicators(session: AsyncSession, ticker: str) -> IndicatorRow | None:
    """Fetch the most recent completed indicator row for a ticker."""
    stmt = (
        select(IndicatorRow)
        .where(IndicatorRow.ticker == ticker)
        .order_by(IndicatorRow.date.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def _fetch_latest_close(session: AsyncSession, ticker: str) -> float | None:
    """Fetch the latest closing price for trend rule comparisons."""
    from fin_prediction.data.models.ohlcv import OhlcvRow

    stmt = (
        select(OhlcvRow.close)
        .where(OhlcvRow.ticker == ticker, OhlcvRow.status == "present")
        .order_by(OhlcvRow.date.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def _analyze(ticker: str) -> AgentReport:
    """Async core: query DB, apply rules, build report."""
    async with get_session() as session:
        row = await _fetch_latest_indicators(session, ticker)
        close = await _fetch_latest_close(session, ticker)
        if row is None or close is None:
            logger.warning("technical_analysis_no_data", ticker=ticker)
            return AgentReport(
                agent_id="technical_analyst",
                direction="neutral",
                confidence=0.0,
                reasoning=f"No indicator or price data available for {ticker}.",
            )

        direction, confidence, reasoning = _evaluate(row, close, ticker)
        return AgentReport(
            agent_id="technical_analyst",
            direction=direction,
            confidence=confidence,
            reasoning=reasoning,
        )


def technical_analyst(ticker: str) -> AgentReport:
    """Sync entry point called by LangGraph run_agent."""
    logger.info("technical_analysis_start", ticker=ticker)
    report = asyncio.run(_analyze(ticker))
    logger.info("technical_analysis_complete", ticker=ticker, direction=report.direction)
    return report


register_agent("technical_analyst", technical_analyst)
```

### Pattern 2: 25-Column Majority Voting
**What:** Each of the 25 `IndicatorRow` columns contributes exactly one vote (`bullish`, `bearish`, or `neutral`). The category with the most votes determines direction; the winning vote count divided by 25 determines the confidence score and band.
**Source:** `data/models/indicators.py` column list and CONTEXT.md D-02/D-05/D-06/D-07/D-08 [VERIFIED: codebase]
**When to use:** This is the locked voting scheme for the technical analysis agent.
**Example:**
```python
from collections import Counter

from fin_prediction.data.models.indicators import IndicatorRow


def _evaluate(row: IndicatorRow, close: float, ticker: str) -> tuple[str, float, str]:
    """Apply threshold rules to all 25 indicator columns."""
    votes: list[str] = []
    bullish_reasons: list[str] = []
    bearish_reasons: list[str] = []

    # Momentum (D-05)
    if row.rsi is not None:
        if row.rsi > 70:
            votes.append("bearish"); bearish_reasons.append(f"RSI overbought ({row.rsi:.1f})")
        elif row.rsi < 30:
            votes.append("bullish"); bullish_reasons.append(f"RSI oversold ({row.rsi:.1f})")
        else:
            votes.append("neutral")

    if row.macd is not None:
        votes.append("bullish" if row.macd > 0 else "bearish")

    if row.roc is not None:
        votes.append("bullish" if row.roc > 0 else "bearish")

    if row.cci is not None:
        if row.cci > 100:
            votes.append("bearish")
        elif row.cci < -100:
            votes.append("bullish")
        else:
            votes.append("neutral")

    if row.williams_r is not None:
        if row.williams_r > -20:
            votes.append("bearish")
        elif row.williams_r < -80:
            votes.append("bullish")
        else:
            votes.append("neutral")

    # Trend / moving averages (D-06) — price vs SMA/EMA
    if row.sma_20 is not None:
        votes.append("bullish" if close > row.sma_20 else "bearish")
    if row.ema_20 is not None:
        votes.append("bullish" if close > row.ema_20 else "bearish")

    # ADX: >25 = trending, treated as neutral signal contribution
    if row.adx is not None and row.adx > 25:
        votes.append("neutral")

    # Bollinger Bands (D-06)
    if row.bb_upper is not None and close > row.bb_upper:
        votes.append("bearish")
    elif row.bb_lower is not None and close < row.bb_lower:
        votes.append("bullish")
    elif row.bb_upper is not None and row.bb_lower is not None:
        votes.append("neutral")

    # Volatility context only (D-06)
    if row.atr is not None:
        votes.append("neutral")
    if row.keltner_upper is not None and row.keltner_lower is not None:
        votes.append("neutral")

    # Volume (D-07)
    # OBV rising/falling requires prior value; with only latest row we treat as neutral
    if row.obv is not None:
        votes.append("neutral")
    if row.vwap is not None:
        # price above VWAP leans bullish, below leans bearish
        votes.append("bullish" if close > row.vwap else "bearish")

    # Stochastic (D-07)
    if row.stoch_k is not None:
        if row.stoch_k > 80:
            votes.append("bearish")
        elif row.stoch_k < 20:
            votes.append("bullish")
        else:
            votes.append("neutral")

    # Ichimoku (D-07)
    if row.ichimoku_tenkan is not None and row.ichimoku_kijun is not None:
        votes.append("bullish" if row.ichimoku_tenkan > row.ichimoku_kijun else "bearish")
    if row.ichimoku_senkou_a is not None and row.ichimoku_senkou_b is not None:
        votes.append(
            "bullish" if close > max(row.ichimoku_senkou_a, row.ichimoku_senkou_b)
            else "bearish"
        )
    # chikou and kijun alone treated as neutral context
    if row.ichimoku_chikou is not None:
        votes.append("neutral")

    # Confidence from vote share
    counts = Counter(votes)
    total = len(votes)
    winner, winner_count = counts.most_common(1)[0]
    confidence = winner_count / total if total else 0.0

    if winner == "neutral" or counts.most_common(2)[0][1] == counts.most_common(2)[1][1]:
        # Tie or neutral plurality → apply last-known bias
        direction = _last_known_bias(ticker) or "neutral"
        confidence = 0.0  # neutral carries no directional confidence
    else:
        direction = winner

    reasoning = _build_reasoning(ticker, counts, bullish_reasons, bearish_reasons)
    return direction, confidence, reasoning
```

### Pattern 3: Last-Known Bias from `prediction_cycles`
**What:** When the 25-column vote is a tie (including a neutral plurality), query the most recent persisted prediction cycle for the ticker, locate the previous `technical_analyst` report in the JSONB snapshot, and use its direction as the carry-forward bias.
**Source:** `orchestration/persistence.py` PredictionCycleRow schema and CONTEXT.md D-10/D-11 [VERIFIED: codebase]
**When to use:** Only on tie/neutral plurality; optional in-memory fallback when DB is unavailable.
**Example:**
```python
from sqlalchemy import select

from fin_prediction.orchestration.persistence import PredictionCycleRow


async def _fetch_last_known_bias(session, ticker: str) -> str | None:
    """Return previous technical_analyst direction from prediction_cycles."""
    stmt = (
        select(PredictionCycleRow)
        .where(PredictionCycleRow.ticker == ticker)
        .order_by(PredictionCycleRow.created_at.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    cycle = result.scalar_one_or_none()
    if cycle is None:
        return None

    snapshot = cycle.blackboard_snapshot or {}
    for report in snapshot.get("agent_reports", []):
        if report.get("agent_id") == "technical_analyst":
            return report.get("direction")
    return None


# In-memory fallback cache, reset on process restart
_LAST_BIAS_CACHE: dict[str, str] = {}


def _last_known_bias(ticker: str) -> str | None:
    """Return cached last-known bias or fetch from DB."""
    if ticker in _LAST_BIAS_CACHE:
        return _LAST_BIAS_CACHE[ticker]

    try:
        bias = asyncio.run(_fetch_last_known_bias_from_db(ticker))
    except Exception:
        bias = None

    if bias is not None:
        _LAST_BIAS_CACHE[ticker] = bias
    return bias
```

### Anti-Patterns to Avoid
- **Recomputing indicators in the agent:** The agent must read `IndicatorRow`, not call TA-Lib again. Recomputing violates D-13, duplicates Phase 1 work, and makes point-in-time integrity harder to guarantee.
- **Using LLM for reasoning:** Any LLM call violates TECH-03. Reasoning must be a deterministic string template built from threshold results.
- **Ignoring NULL indicator values:** Many columns can be `NULL` (early lookback or insufficient data). Each NULL should either skip that column's vote or cast a neutral vote; never crash on `None` comparison.
- **Returning raw indicator values in AgentReport:** D-08 says raw values stay in the DB. The `reasoning` field can summarize key values, but the report schema does not include an indicator dict.
- **Calling `asyncio.run()` inside an already-running event loop:** In async tests or async LangGraph invocations, `asyncio.run()` raises `RuntimeError`. Tests should call the async `_analyze()` directly; the sync `technical_analyst()` wrapper is only for LangGraph's sync node path.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Async DB session management | Manual connection pooling or sync SQLAlchemy in async code | Existing `get_session()` async context manager | `engine.py` already configures pool size, pre-ping, and `expire_on_commit=False`. Hand-rolling risks connection leaks and detached-instance errors. [VERIFIED: codebase] |
| Technical indicator computation | TA-Lib calls inside the agent | Read pre-computed `IndicatorRow` from Phase 1 | Phase 1 enforces 250-day lookback and stores idempotent results. Recomputing duplicates logic and breaks point-in-time guarantees. [VERIFIED: codebase] |
| Agent discovery wiring | Hard-coded node names per agent | Existing `register_agent()` + fan-out node | Phase 2 already implements dynamic fan-out via Send API. Hard-wiring agents would require graph changes for every new agent type. [VERIFIED: codebase] |
| Structured report schema | Custom dict return type | Existing `AgentReport` Pydantic model | The blackboard reducer and downstream ensemble engine expect `AgentReport` with typed `direction`, `confidence`, and `reasoning`. [VERIFIED: codebase] |
| Majority/tie logic | ad-hoc nested if-statements | `collections.Counter` over a flat list of 25 votes | A flat vote list makes the confidence calculation obvious and testable, and makes tie detection a simple count comparison. |

**Key insight:** The entire value of this phase is in the deterministic rule set and the integration with existing orchestration/data layers. There is no reason to introduce new libraries or custom infrastructure when Phase 1 and Phase 2 have already solved data access, state management, and agent discovery.

## Common Pitfalls

### Pitfall 1: Nested Event Loop from `asyncio.run()` in Async Tests
**What goes wrong:** Tests that call `technical_analyst(ticker)` directly inside an async test (with pytest-asyncio) fail with `RuntimeError: asyncio.run() cannot be called from a running event loop`.
**Why it happens:** pytest-asyncio runs the test body inside an active event loop, and `asyncio.run()` requires that no loop is running.
**How to avoid:** Expose the async `_analyze(ticker)` helper and test that directly in async tests. Test the sync `technical_analyst()` wrapper only in sync test contexts or by mocking `_analyze`.
**Warning signs:** `RuntimeError` mentioning "running event loop" in agent tests.

### Pitfall 2: Counting Fewer or More Than 25 Votes
**What goes wrong:** Confidence bands are wrong because some columns are skipped when NULL or because composite indicators (MACD triple, BB triple, Ichimoku 5-line) are over/under-counted.
**Why it happens:** The 25-column rule (D-02) is precise: each column in `IndicatorRow` is one vote. MACD has 3 columns (`macd`, `macd_signal`, `macd_hist`), Bollinger has 3, Ichimoku has 5. If rules only cover 15 conceptual indicators, the vote count and confidence denominator will be inconsistent.
**How to avoid:** Maintain a checklist/tests that assert exactly 25 votes are cast (or 25 - number of NULL values) and that every `IndicatorRow` column is handled. Use `Counter` over a flat list and assert `len(votes) == expected_count`.
**Warning signs:** Confidence values that don't align with the visible indicator mix; test failures on missing columns after schema changes.

### Pitfall 3: Treating a Neutral Plurality as a Tie
**What goes wrong:** If 10 columns vote bullish, 8 bearish, and 7 neutral, the agent incorrectly returns neutral because neutral is the largest single category, even though bullish has the most directional votes.
**Why it happens:** Confusing "majority of all votes" with "plurity of directional votes".
**How to avoid:** Compare bullish vs bearish vs neutral counts. If one category strictly exceeds the other two, that is the direction. Only when no category has strictly more votes than the others (true tie or neutral plurality equal to another category) should the agent fall back to last-known bias.
**Warning signs:** Confusing neutral outputs when bullish/bearish signals are clearly split but one side leads.

### Pitfall 4: Reasoning Text Exceeds AgentReport max_length
**What goes wrong:** `AgentReport` validates `reasoning` with `max_length=10000`. A verbose template listing every indicator can exceed this for tickers with many active signals.
**Why it happens:** The reasoning string is built by concatenating per-indicator notes without truncation.
**How to avoid:** Build a concise summary: total vote counts, top 3-5 supporting indicators, and the confidence band. Keep per-indicator notes short. Add an explicit length guard or test.
**Warning signs:** `pydantic.ValidationError` for `reasoning` on certain tickers.

### Pitfall 5: Last-Known Bias Query Fails Silently
**What goes wrong:** On tie, the agent raises an exception because the `prediction_cycles` table doesn't exist or the JSONB snapshot doesn't have `agent_reports`, instead of returning a safe neutral.
**Why it happens:** No fallback when the bias query fails or returns no rows.
**How to avoid:** Wrap the bias fetch in try/except and return `neutral` (or cached in-memory bias) on any failure. Log the failure at warning level.
**Warning signs:** Agent failures only for tickers with no prior cycle or when persistence is disabled.

## Code Examples

### Example 1: Repository Helper for Latest Indicator Row
```python
# src/fin_prediction/data/storage/repository.py
from sqlalchemy import select

from fin_prediction.data.models.indicators import IndicatorRow


async def get_latest_indicators(
    session: AsyncSession,
    ticker: str,
) -> IndicatorRow | None:
    """Return the most recent indicator row for a ticker.

    Orders by date descending and limits to one row. Returns None
    if no indicators exist for the ticker.
    """
    stmt = (
        select(IndicatorRow)
        .where(IndicatorRow.ticker == ticker)
        .order_by(IndicatorRow.date.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()
```
Source: SQLAlchemy 2.0 select/order_by/limit pattern [CITED: docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html] and existing repository style [VERIFIED: codebase]

### Example 2: Concise Reasoning Builder
```python
def _build_reasoning(
    ticker: str,
    counts: Counter,
    bullish_reasons: list[str],
    bearish_reasons: list[str],
    max_notes: int = 5,
) -> str:
    """Build a deterministic reasoning string under the max_length limit."""
    total = sum(counts.values())
    band = "high" if counts["bullish"] / total >= 0.8 else "medium" if counts["bullish"] / total >= 0.6 else "low"

    notes = []
    notes.extend(bullish_reasons[:max_notes])
    notes.extend(bearish_reasons[:max_notes])

    summary = (
        f"Technical analysis for {ticker}: {counts['bullish']} bullish, "
        f"{counts['bearish']} bearish, {counts['neutral']} neutral votes "
        f"out of {total} indicators ({band} confidence). "
    )
    if notes:
        summary += "Key signals: " + "; ".join(notes) + "."

    # Guard against accidental overflow
    return summary[:10000]
```

### Example 3: Async Test Pattern for the Agent
```python
# tests/test_technical_analyst.py
import pytest

from fin_prediction.agents.technical_analyst import _analyze
from fin_prediction.data.models.indicators import IndicatorRow


@pytest.mark.asyncio
async def test_analyze_bullish_majority(db_session):
    """Agent reports bullish when majority of indicators vote bullish."""
    from fin_prediction.data.storage.repository import store_indicators

    row = {
        "date": date(2024, 6, 1),
        "ticker": "AAPL",
        "rsi": 25.0,          # bullish
        "macd": 1.5,          # bullish
        "macd_signal": 1.0,   # bullish (arbitrary for this stub)
        "macd_hist": 0.5,
        # ... remaining columns neutral or bullish
    }
    await store_indicators(db_session, [row])

    report = await _analyze("AAPL")

    assert report.agent_id == "technical_analyst"
    assert report.direction == "bullish"
    assert 0.0 < report.confidence <= 1.0
    assert "AAPL" in report.reasoning
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Technical analysis agents that recompute indicators from raw OHLCV on every cycle | Read pre-computed indicators from a wide hypertable | Phase 1 D-21/D-23 | Faster cycles, consistent point-in-time data, less code duplication |
| LLM-based technical narrative generation | Deterministic threshold rules and majority voting | Phase 3 D-01/D-03/TECH-03 | Zero LLM cost/latency, fully reproducible, testable signal logic |
| Per-agent graph wiring | Dynamic registration via `register_agent()` | Phase 2 D-15 | New agents plug in without modifying LangGraph graph code |

**Deprecated/outdated:**
- Recomputing indicators inside the agent: violates D-13 and duplicates Phase 1 logic.
- Returning raw indicator dicts from agents: the blackboard contract is `AgentReport`; raw values stay in the DB per D-08.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | 25 indicator columns in `IndicatorRow` map exactly to the 25 votes required by D-02 | Architecture Patterns | Medium — if the model gains/loses columns, the voting logic must be updated and tests will catch the mismatch. The current column list is in `data/models/indicators.py`. [VERIFIED: codebase] |
| A2 | `asyncio.run()` is safe inside LangGraph's sync `run_agent` node path because the graph is invoked synchronously via `graph.invoke()` | Architecture Patterns | Low — this matches the working `ingest_node` pattern in Phase 2. [VERIFIED: codebase] |
| A3 | A tie is defined as "no single category (bullish/bearish/neutral) has strictly more votes than the others" | Architecture Patterns | Medium — if the user intended a different tie rule (e.g., bullish/bearish tie only, ignoring neutral), confidence behavior changes. This interpretation follows D-02/D-09/D-10 most naturally. |
| A4 | Last-known bias should be read from `prediction_cycles.blackboard_snapshot["agent_reports"]` where `agent_id == "technical_analyst"` | Architecture Patterns | Low — this is the exact schema persisted by Phase 2 `persistence.py`. [VERIFIED: codebase] |
| A5 | `AgentReport.reasoning` max_length of 10000 is sufficient for a concise summary | Common Pitfalls | Low — a deterministic template with a top-N signal list easily fits within the limit. |

## Open Questions

1. **How should NULL indicator values be treated in voting?**
   - What we know: D-02 says all 25 columns vote equally; indicator columns are nullable because early rows lack lookback.
   - What's unclear: Should NULLs cast a neutral vote, or should the denominator shrink to count only non-NULL columns?
   - Recommendation: Cast NULLs as neutral votes so the total denominator remains 25 and confidence bands are consistent. Document this clearly in code comments.

2. **What is the exact rule for composite indicators like MACD?**
   - What we know: D-02 says sub-components each get one vote. The model has `macd`, `macd_signal`, and `macd_hist`.
   - What's unclear: Should all three MACD columns vote independently, or should only `macd` (line vs zero) vote while `macd_signal`/`macd_hist` provide context?
   - Recommendation: Per D-02, all three vote independently. `macd` vs 0, `macd_hist` vs 0, and `macd_signal` vs 0 (or vs `macd` for crossover) are all valid deterministic rules. Keep rules simple and document the choice.

3. **How should OBV direction be determined from a single latest row?**
   - What we know: D-07 says OBV rising=bullish/falling=bearish, but D-04 says the agent uses only the latest values.
   - What's unclear: A single row has no prior OBV to compare.
   - Recommendation: Fetch the second-latest indicator row for OBV comparison, or treat OBV as neutral when only one row is available. The latter is simpler and consistent with D-04; note the limitation in reasoning text.

4. **Where should the agent obtain the latest closing price for trend rules?**
   - What we know: D-06 rules compare `close > SMA/EMA`, but `IndicatorRow` does not store the closing price — only indicator values. D-13 says the agent reads the indicators hypertable.
   - What's unclear: Is reading the latest `market_data` row acceptable, or should the close price be denormalized into `indicators`?
   - Recommendation: Read the latest `OhlcvRow.close` in the same async session. This does not recompute indicators and preserves point-in-time integrity. If performance becomes an issue later, denormalize `close` into `IndicatorRow` as a non-voting column.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python | Runtime | ✓ | 3.14.0 | — |
| SQLAlchemy | Async DB queries | ✓ | 2.0.50 | — |
| Pydantic | AgentReport validation | ✓ | 2.13.4 | — |
| structlog | Logging | ✓ | 26.1.0 | — |
| pytest | Testing | ✓ | 9.0.3 | — |
| pytest-asyncio | Async tests | ✓ | 1.4.0 | — |
| testcontainers | Integration test DB | ✓ | installed (no `__version__`) | Docker Compose URL `postgresql+asyncpg://finpred:finpred_dev@localhost:5432/fin_prediction` |
| TimescaleDB | Indicator/persistence storage | ✓ (via testcontainers or Docker Compose) | latest-pg16 (fixture) | Docker Compose service defined in project |

**Missing dependencies with no fallback:** None.

**Missing dependencies with fallback:** None.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest + pytest-asyncio (existing project standard) |
| Config file | `pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `pytest tests/test_technical_analyst.py -x -v` |
| Full suite command | `pytest tests/ -x -v` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| TECH-01 | Agent reads at least 15 pre-computed indicators (25 columns) | unit/integration | `pytest tests/test_technical_analyst.py::test_reads_all_indicator_columns -x` | ❌ Wave 0 |
| TECH-02 | Agent returns AgentReport with direction, confidence, and reasoning | unit | `pytest tests/test_technical_analyst.py::test_agent_report_structure -x` | ❌ Wave 0 |
| TECH-03 | No LLM calls during analysis | unit | `pytest tests/test_technical_analyst.py::test_no_llm_calls -x` | ❌ Wave 0 |
| D-02/D-09 | 25-column majority voting produces correct direction and confidence | unit | `pytest tests/test_technical_analyst.py::test_majority_voting -x` | ❌ Wave 0 |
| D-10/D-11 | Ties resolve to last-known bias from prediction_cycles | integration | `pytest tests/test_technical_analyst.py::test_tie_uses_last_known_bias -x` | ❌ Wave 0 |
| D-04 | Agent uses latest row only | unit | `pytest tests/test_technical_analyst.py::test_uses_latest_row -x` | ❌ Wave 0 |
| D-14 | Sync/async bridge via asyncio.run() | unit | `pytest tests/test_technical_analyst.py::test_asyncio_run_bridge -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_technical_analyst.py -x -v`
- **Per wave merge:** `pytest tests/ -x -v`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_technical_analyst.py` — covers TECH-01, TECH-02, TECH-03, and all locked voting decisions
- [ ] `src/fin_prediction/agents/__init__.py` — package init that imports technical analyst for registration side-effect
- [ ] `src/fin_prediction/agents/technical_analyst.py` — agent implementation
- [ ] Optional `src/fin_prediction/data/storage/repository.py::get_latest_indicators()` — helper for latest-row lookup

## Security Domain

> Security enforcement is enabled (`workflow.nyquist_validation: true` in `.planning/config.json`).

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V5 Input Validation | yes | Ticker symbol validated by existing `_validate_ticker()` before agent is invoked; `AgentReport` Pydantic constraints enforce direction enum, confidence range, and reasoning length. [VERIFIED: codebase] |
| V6 Cryptography | no | No secrets stored or transmitted by this phase. |
| V8 Data Protection | no | Market data and agent reports are not PII; no encryption requirements beyond project baseline. |

### Known Threat Patterns for Python/SQLAlchemy Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| SQL injection via ticker symbol | Tampering | Ticker is passed as a bound parameter in SQLAlchemy `select(...).where(IndicatorRow.ticker == ticker)`, not concatenated into SQL. [CITED: docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html] |
| Information disclosure via verbose reasoning | Information Disclosure | Keep reasoning to top-N signal summary; no raw internal state or DB details. Respect `AgentReport.reasoning` max_length. [VERIFIED: codebase] |
| Denial of service via missing data loop | Denial of Service | Agent returns a safe neutral report when no indicator data exists; does not retry indefinitely or block on unavailable DB. |

## Sources

### Primary (HIGH confidence)
- [VERIFIED: codebase] `src/fin_prediction/data/models/indicators.py` — 25 indicator column schema
- [VERIFIED: codebase] `src/fin_prediction/orchestration/registry.py` — `register_agent()` API
- [VERIFIED: codebase] `src/fin_prediction/orchestration/blackboard.py` — `AgentReport` schema
- [VERIFIED: codebase] `src/fin_prediction/orchestration/nodes/analysis.py` — how agents are called by fan-out
- [VERIFIED: codebase] `src/fin_prediction/orchestration/nodes/ingest.py` — `asyncio.run()` sync/async bridge pattern
- [VERIFIED: codebase] `src/fin_prediction/data/storage/engine.py` — `get_session()` async session factory
- [VERIFIED: codebase] `src/fin_prediction/data/storage/repository.py` — repository pattern and indicator storage
- [VERIFIED: codebase] `src/fin_prediction/orchestration/persistence.py` — `PredictionCycleRow` schema for last-known bias

### Secondary (MEDIUM confidence)
- [CITED: docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html] — AsyncSession usage, `scalar_one_or_none()`, and bound-parameter query patterns
- [CITED: docs.sqlalchemy.org/en/20/dialects/postgresql.html] — PostgreSQL JSONB type and query semantics

### Tertiary (LOW confidence)
- [ASSUMED] Common threshold interpretations for RSI, MACD, Bollinger Bands, Stochastic, Ichimoku — these are locked by CONTEXT.md D-05/D-06/D-07 and not re-derived from external sources.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new packages; existing versions verified by direct import
- Architecture: HIGH — patterns derived from existing working Phase 1/Phase 2 code
- Pitfalls: HIGH — risks are project-specific and observable from the schema/agent contract
- Code examples: MEDIUM — synthesized from official SQLAlchemy docs and project patterns; not yet executed in the target codebase

**Research date:** 2026-06-13
**Valid until:** 2026-07-13 (30 days — deterministic domain, low churn)
