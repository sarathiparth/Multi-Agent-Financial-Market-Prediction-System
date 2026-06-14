# Phase 4: Sentiment Analysis Agent - Context

**Gathered:** 2026-06-14
**Status:** Ready for planning

<domain>
## Phase Boundary

A sentiment analysis agent that fetches financial news articles for a given ticker from NewsAPI, classifies article sentiment using FinBERT (local HuggingFace model), and returns a structured AgentReport with aggregate sentiment score, top headlines, article count, confidence level, and source URLs. Optional LLM fallback when FinBERT confidence is low. No article persistence — fetched in-memory each cycle. Covers SENT-01 through SENT-04.

</domain>

<decisions>
## Implementation Decisions

### News API Source
- **D-01:** NewsAPI (newsapi.org) — free tier (100 requests/day, 1 month back history)
- **D-02:** 10 most relevant articles per ticker per prediction cycle
- **D-03:** Search window: last 24 hours only
- **D-04:** Filter to financial news sources (Bloomberg, CNBC, Reuters, Financial Times, etc.)
- **D-05:** API key stored as `NEWSAPI_KEY` environment variable (not in config files)
- **D-06:** 5-10 tickers at ~1-2 calls each stays under 100/day free tier comfortably. Cache/upgrade deferred.

### FinBERT Deployment
- **D-07:** Local inference via HuggingFace `transformers` pipeline — download once, run offline
- **D-08:** Model: `ProsusAI/finbert` — 3 labels (positive/negative/neutral), well-tested on financial news
- **D-09:** Per-article classification (not batch) — each article scored individually
- **D-10:** Model auto-downloads on first run (HuggingFace cache)
- **D-11:** Aggregate confidence = simple average of all article sentiment scores

### LLM Role
- **D-12:** FinBERT is the primary classifier. LLM acts as fallback only.
- **D-13:** LLM fallback triggered when FinBERT confidence < 0.4 (per article)
- **D-14:** Fallback uses the configured `fast_model` from ModelRoutingSettings (currently `ollama:llama3`)
- **D-15:** LLM fallback is optional — disabled if no ModelRouter configured or fast_model unavailable

### Article Storage
- **D-16:** In-memory only — articles fetched fresh each cycle, discarded after AgentReport produced
- **D-17:** No TimescaleDB persistence for articles or per-article scores. Audit trail preserved via PredictionBlackboard snapshot (Phase 2 persistence).

### Integration Pattern (Carried Forward)
- **D-18:** Agent registers via `register_agent("sentiment_analyst", fn)` at import time (Phase 2 D-15)
- **D-19:** Agent entry point: `sentiment_analyst(ticker: str) -> AgentReport` (Phase 2 D-08)
- **D-20:** Async/sync bridge via `asyncio.run()` — same pattern as Phase 3 technical analyst
- **D-21:** HTTP fetching via `httpx` (already in dependencies) — async HTTP client for NewsAPI calls

### the agent's Discretion
- Exact NewsAPI endpoint construction (everything endpoint vs top-headlines with source filter)
- FinBERT inference implementation details (pipeline object lifecycle, model cache location)
- LLM fallback prompt template for sentiment re-evaluation
- AgentReport.reasoning text format (how top headlines, scores, and source URLs are structured)
- Error handling for API failures, missing articles, FinBERT load failures
- NewsAPI source list (which financial sources to include)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project Definition
- `.planning/ROADMAP.md` — Phase 4 goal, success criteria, and phase boundaries
- `.planning/REQUIREMENTS.md` — SENT-01 through SENT-04 requirements with full detail
- `.planning/PROJECT.md` — Project constraints, context, and out-of-scope items

### Phase Context
- `.planning/phases/04-sentiment-analysis-agent/04-CONTEXT.md` — This file (all decisions above)
- `.planning/phases/03-technical-analysis-agent/03-CONTEXT.md` — Phase 3 agent patterns (registration, asyncio bridge, DB access)
- `.planning/phases/02-orchestration-foundation/02-CONTEXT.md` — Phase 2 decisions (AgentReport schema, Send API fan-out, ModelRouter)

### Existing Code Reference
- `src/fin_prediction/orchestration/registry.py` — `register_agent()` function for self-registration
- `src/fin_prediction/orchestration/blackboard.py` — `AgentReport` schema (agent_id, direction, confidence, reasoning)
- `src/fin_prediction/orchestration/nodes/analysis.py` — How agents are called (ticker -> AgentReport)
- `src/fin_prediction/orchestration/nodes/ingest.py` — `asyncio.run()` pattern for sync/async bridge
- `src/fin_prediction/agents/technical_analyst.py` — Reference agent implementation following same patterns
- `src/fin_prediction/data/storage/engine.py` — `get_session()` async session factory
- `src/fin_prediction/config/settings.py` — Pydantic settings pattern (for NewsAPI config extension)
- `src/fin_prediction/orchestration/router.py` — `ModelRouter` for LLM fallback (D-12..D-15)

No external specs or ADRs exist — requirements are fully captured in the documents above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `register_agent()` in `registry.py` — agent self-registration without graph changes (D-18)
- `asyncio.run()` pattern in `nodes/ingest.py` and `technical_analyst.py` — proven sync/async bridge for HTTP fetching (D-20)
- `AgentReport` Pydantic model in `blackboard.py` — agent output schema with direction, confidence, reasoning
- `ModelRouter` in `router.py` — provides `get_fast_model()` for LLM fallback (D-14)
- `httpx` async HTTP client — already in dev dependencies, suitable for NewsAPI calls

### Established Patterns
- Agent interface: `agent_fn(ticker) -> AgentReport` — established in Phase 2 D-14/D-15
- Module-level singleton registry — agent registers once at import or app startup (D-18)
- `asyncio.run()` for sync/async bridging — used by ingest_node and technical_analyst (D-20)
- Agent module file location: `src/fin_prediction/agents/` package (established Phase 3)
- Pydantic field constraints (max_length, frozen) — already enforced by AgentReport schema

### Integration Points
- Phase 2 orchestration: agent registers via `register_agent("sentiment_analyst", fn)` and is auto-discovered by Send API fan-out
- Phase 2 ModelRouter: LLM fallback uses `router.get_fast_model()` when FinBERT confidence < 0.4
- Phase 5 (Ensemble Engine): consumes the AgentReport produced by this agent from the blackboard
- Phase 2 persistence: PredictionBlackboard snapshot preserves the sentiment report for audit trail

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

*Phase: 4-Sentiment Analysis Agent*
*Context gathered: 2026-06-14*
