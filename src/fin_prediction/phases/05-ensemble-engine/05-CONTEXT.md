# Phase 5: Ensemble Engine - Context

**Gathered:** 2026-06-16
**Status:** Ready for planning

<domain>
## Phase Boundary

A node that replaces the current `ensemble_node` stub in the prediction graph, combining all agent reports (`AgentReport` from technical + sentiment analysts) via weighted voting into a single ordinal recommendation with confidence score, correlation-penalized weights, and a structured audit trail. Replaces the `EnsembleResult` stub with real logic. No persistence changes — existing `prediction_cycles` table stores the full blackboard snapshot (including `ensemble_result`). Covers ENSM-01 through ENSM-05.

</domain>

<decisions>
## Implementation Decisions

### Weighting Strategy (ENSM-01, ENSM-05)
- **D-01:** Initial weights are equal (1/N) — no historical data to differentiate agents
- **D-02:** Triple hold-out optimization (ENSM-05) uses grid search over weight steps (0.1 increments)
- **D-03:** Weighted vote share — each agent's direction vote counts as its weight. Majority direction wins. Confidence is average of winning agents' confidences
- **D-04:** Weights persist to `prediction_cycles` table alongside blackboard snapshot
- **D-05:** Weight source is noted per-run (static vs dynamic) in audit trail

### Correlation Penalty (ENSM-03)
- **D-06:** No correlation penalty during warm-up (first 20 completed prediction cycles)
- **D-07:** First correlation matrix computed after 20 cycles using historical agent outputs
- **D-08:** Correlation metric = signal strength vector: encode direction as signed value (bullish=+1, neutral=0, bearish=-1) × confidence, then compute Pearson correlation between agents
- **D-09:** Penalty formula = `weight × (1 - correlation²)` — quadratic penalty applied per agent pair
- **D-10:** Historical correlation matrix computed from `prediction_cycles` table snapshots
- **D-11:** Warm-up state explicitly noted in audit trail (`[INFO] Correlation penalty inactive: warm-up period (X/20 cycles)`)

### Recommendation Mapping (ENSM-02)
- **D-12:** Direction + confidence bands mapping:

  | Direction | Confidence | Recommendation |
  |-----------|-----------|----------------|
  | bullish | >= 0.8 | strong_buy |
  | bullish | 0.6 - 0.8 | buy |
  | bullish | < 0.6 | neutral |
  | bearish | >= 0.8 | strong_sell |
  | bearish | 0.6 - 0.8 | sell |
  | bearish | < 0.6 | neutral |
  | neutral | any | neutral |

- **D-13:** Confidence score (0-100) = winning agents' average confidence × 100
- **D-14:** The `recommendation` and `confidence_score` fields on `EnsembleResult` are the canonical ensemble output

### Audit Trail Content (ENSM-04)
- **D-15:** Full format always — structured multi-section text for every cycle (not short form)
- **D-16:** Schema versioned: `audit-trail/v1`
- **D-17:** Per-agent detail: direction + confidence + reasoning summary (first 200 chars) + latency
- **D-18:** Ticker included as query field in the Inputs section
- **D-19:** Audit trail sections: Header → Inputs → Agent Outputs → Aggregation → Conflict Resolution → Final Result → Warnings
- **D-20:** The `audit_trail` string on `EnsembleResult` uses max 50,000 characters — truncate the warnings section last if needed, not the aggregation math

### Integration Pattern (Carried Forward)
- **D-21:** Replace `ensemble_node` in-place in `orchestration/nodes/ensemble.py` — no graph wiring changes needed (existing `graph.py` already routes aggregate → ensemble → risk_check)
- **D-22:** `ensemble_node(state: PredictionBlackboard) -> dict` signature preserved for LangGraph compatibility
- **D-23:** `EnsembleResult` model already in `blackboard.py` — add fields only if needed
- **D-24:** No new model routing needed — ensemble is deterministic, no LLM calls

### the agent's Discretion
- Ordering of agent output rows in audit trail (alphabetical by agent_id)
- Exact text formatting of the audit trail string (indentation, section separators)
- Correlation matrix storage format within the cycle (in-memory during execution, read from historical snapshots)
- Tie-breaking rule details if equal-weighted vote produces a tie
- Error handling for matrix computation failures (empty history, insufficient data points)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Blackboard & Ensemble Models
- `src/fin_prediction/orchestration/blackboard.py` — `EnsembleResult`, `AgentReport`, `PredictionBlackboard` model definitions
- `src/fin_prediction/orchestration/nodes/ensemble.py` — Current stub to be replaced

### Graph Wiring
- `src/fin_prediction/orchestration/graph.py` — Node ordering, edge chain (aggregate → ensemble → risk_check)

### Persistence & Historical Data
- `src/fin_prediction/orchestration/persistence.py` — `prediction_cycles` table structure for reading historical agent outputs

### Requirements
- `.planning/REQUIREMENTS.md` §Ensemble Engine — ENSM-01 through ENSM-05

### Prior Phase Patterns
- `src/fin_prediction/orchestration/nodes/analysis.py` — Fan-out/fan-in pattern that ensemble node receives from
- `src/fin_prediction/agents/technical_analyst.py` — `AgentReport` producer (direction + confidence + reasoning)
- `src/fin_prediction/agents/sentiment_analyst.py` — `AgentReport` producer

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `EnsembleResult(BaseModel)` — Already defined in `blackboard.py` with `recommendation`, `confidence_score`, `audit_trail` fields
- `ensemble_node` stub — Already wired in the graph, just needs real logic
- `PredictionBlackboard.agent_reports` — List populated by fan-out, consumed by ensemble
- `operator.add` reducer on `agent_reports` — Parallel-safe collection

### Established Patterns
- Node signature: `def node_name(state: PredictionBlackboard) -> dict` — returns dict with single key for the field being set
- Deterministic computation in analysis nodes (no async, no LLM calls)
- Error handling: return safe default on failure (see `_safe_report` pattern in agents)

### Integration Points
- `aggregate` node output feeds into `ensemble` node via graph edge
- Ensemble writes `ensemble_result` to blackboard; `risk_check` reads it next
- No CLI or config changes needed — ensemble is an internal graph node

</code_context>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 05-ensemble-engine*
*Context gathered: 2026-06-16*
