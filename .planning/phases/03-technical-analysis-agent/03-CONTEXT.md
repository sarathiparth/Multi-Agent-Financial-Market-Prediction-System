# Phase 3: Technical Analysis Agent - Context

**Gathered:** 2026-06-13
**Status:** Ready for planning

<domain>
## Phase Boundary

A deterministic agent that reads pre-computed indicators from the indicators hypertable, generates structured technical analysis signals (bullish/bearish/neutral) using threshold-based rules across all 25 indicator columns, and registers itself with the orchestration framework via `register_agent()`. No LLM calls (TECH-03). Covers TECH-01, TECH-02, TECH-03.

</domain>

<decisions>
## Implementation Decisions

### Signal Generation Logic
- **D-01:** Standard threshold rules for all indicators — defined as hard-coded constants in the agent module
- **D-02:** All 25 indicator columns vote equally. Majority decides direction. Sub-components (macd_signal, bb_upper, ichimoku_senkou_a, etc.) each get one vote
- **D-03:** Thresholds are hard-coded constants in the agent module (not YAML config)
- **D-04:** Agent uses latest values only (single most recent completed trading day)
- **D-05:** Momentum rules: RSI (>70 bearish, <30 bullish), MACD (>0 bullish, <0 bearish), ROC (>0 bullish, <0 bearish), CCI (>100 bearish, <-100 bullish), Williams %R (>-20 bearish, <-80 bullish)
- **D-06:** Trend/volatility rules: close>SMA/EMA=bullish (vice versa), ADX>25=trending neutral, price>BB_upper=bearish, price<BB_lower=bullish, ATR and Keltner vote neutral (volatility context only)
- **D-07:** Volume/stochastic/Ichimoku rules: OBV rising=bullish/falling=bearish, VWAP price>line=neutral-bullish, Stoch K>80=bearish/<20=bullish, price>Ichimoku cloud=bullish/below=bearish, Tenkan>Kijun=bullish

### Confidence Scoring
- **D-08:** Tiered confidence bands: >=80% agreement = high confidence, >=60% = medium, >50% = low
- **D-09:** Winning side's vote share determines band; direction from majority vote
- **D-10:** Ties (50/50 split or no clear majority) → neutral direction with last-known bias from DB
- **D-11:** Last-known bias read from `prediction_cycles` table (previous blackboard snapshot from Phase 2 persistence)
- **D-12:** In-memory fallback if DB unavailable (resets on process restart)

### Data Source Strategy
- **D-13:** Agent reads pre-computed indicators from the indicators hypertable via async SQLAlchemy session — does NOT recompute from raw OHLCV

### Async/Sync Bridge
- **D-14:** `asyncio.run()` inside the agent function to bridge async DB reads (same pattern as Phase 2 ingest_node in `orchestration/nodes/ingest.py`)
- **D-15:** Use existing `get_session()` from `data/storage/engine.py` for DB access

### the agent's Discretion
- Agent module file location and internal structure (within `orchestration/` or new `agents/` package)
- DB query details (how latest indicator row is fetched — repository function or inline query)
- Exact field mapping from 25 indicator columns to AgentReport reasoning text
- Error handling for missing indicator data (no rows found for ticker)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project Definition
- `.planning/ROADMAP.md` — Phase 3 goal, success criteria, and phase boundaries
- `.planning/REQUIREMENTS.md` — TECH-01, TECH-02, TECH-03 requirements with full detail
- `.planning/PROJECT.md` — Project constraints, context, and out-of-scope items

### Phase Context
- `.planning/phases/03-technical-analysis-agent/03-CONTEXT.md` — This file (all decisions above)
- `.planning/phases/02-orchestration-foundation/02-CONTEXT.md` — Phase 2 decisions on agent registration, AgentReport schema, Send API fan-out
- `.planning/phases/01-core-cli/01-CONTEXT.md` — Phase 1 decisions on indicator storage (D-20..D-23), TA-Lib usage (D-19), database patterns

### Existing Code Reference
- `src/fin_prediction/orchestration/registry.py` — `register_agent()` function for self-registration
- `src/fin_prediction/orchestration/blackboard.py` — `AgentReport` schema (agent_id, direction, confidence, reasoning)
- `src/fin_prediction/orchestration/nodes/analysis.py` — How agents are called (ticker -> AgentReport)
- `src/fin_prediction/orchestration/nodes/ingest.py` — `asyncio.run()` pattern for sync/async bridge
- `src/fin_prediction/data/models/indicators.py` — `IndicatorRow` model (25 columns, wide schema, D-23)
- `src/fin_prediction/data/indicators/calculator.py` — `compute_all_indicators()` reference (indicator definitions)
- `src/fin_prediction/data/storage/engine.py` — `get_session()` async session factory
- `src/fin_prediction/data/storage/repository.py` — Repository functions for data access
- `src/fin_prediction/orchestration/persistence.py` — `PredictionCycleRow` for last-known bias (D-10/D-11)

No external specs or ADRs exist yet — requirements are fully captured in the documents above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `register_agent()` in `registry.py` — agent self-registration without graph changes
- `asyncio.run()` pattern in `nodes/ingest.py` — proven sync/async bridge for DB access
- `AgentReport` Pydantic model in `blackboard.py` — agent output schema (direction, confidence, reasoning)
- `IndicatorRow` model in `data/models/indicators.py` — all 25 indicator columns accessible via SQLAlchemy

### Established Patterns
- Agent interface: `agent_fn(ticker) -> AgentReport` — established in Phase 2 D-14/D-15
- Module-level singleton registry — agent registers once at import or app startup
- `asyncio.run()` for sync/async bridging — used by `ingest_node`
- Pydantic field constraints (max_length, frozen) — already enforced by AgentReport schema
- Hard-coded constants for thresholds (D-03) — keeps agent self-contained

### Integration Points
- Phase 2 orchestration: agent registers via `register_agent("technical_analyst", fn)` and is auto-discovered by Send API fan-out
- Phase 1 data layer: reads pre-computed indicators from `indicators` hypertable via async SQLAlchemy
- Phase 2 persistence: reads `prediction_cycles` table for last-known bias carry-forward
- Phase 5 (Ensemble Engine): consumes the AgentReport produced by this agent from the blackboard

</code_context>

<specifics>
## Specific Ideas

No specific references or examples discussed — open to standard approaches consistent with the decisions above.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 3-Technical Analysis Agent*
*Context gathered: 2026-06-13*
