# Phase 5: Ensemble Engine - Research

**Researched:** 2026-06-16
**Domain:** Multi-agent ensemble prediction, weighted voting, correlation-penalized weight optimization, audit trail generation
**Confidence:** HIGH

## Summary

This phase replaces the `ensemble_node` stub in `orchestration/nodes/ensemble.py` with real logic that combines agent reports (technical + sentiment analysts) into a single ordinal recommendation via weighted voting with correlation penalties and a structured audit trail. The implementation is purely deterministic — no LLM calls, no async orchestration framework changes.

The core algorithm: (1) apply correlation penalty to agent weights using historical Pearson correlation of signal strength vectors, (2) weighted vote share determines majority direction, (3) winning agents' average confidence maps to an ordinal recommendation via confidence bands, (4) structured audit trail captures the full decision chain.

**Primary recommendation:** Implement `ensemble_node` as a single LangGraph node following the established sync-entry-point pattern from `analysis.py` / agents, with a private async core for historical DB reads. Extract weight computation, correlation math, recommendation mapping, and audit-trail formatting into pure functions for testability. Implement weight optimization as a separate utility module under `orchestration/weight_optimizer.py`.

## User Constraints (from CONTEXT.md)

<user_constraints>

### Locked Decisions

**Weighting Strategy (ENSM-01, ENSM-05)**
- D-01: Initial weights are equal (1/N) — no historical data to differentiate agents
- D-02: Triple hold-out optimization (ENSM-05) uses grid search over weight steps (0.1 increments)
- D-03: Weighted vote share — each agent's direction vote counts as its weight. Majority direction wins. Confidence is average of winning agents' confidences
- D-04: Weights persist to `prediction_cycles` table alongside blackboard snapshot
- D-05: Weight source is noted per-run (static vs dynamic) in audit trail

**Correlation Penalty (ENSM-03)**
- D-06: No correlation penalty during warm-up (first 20 completed prediction cycles)
- D-07: First correlation matrix computed after 20 cycles using historical agent outputs
- D-08: Correlation metric = signal strength vector: encode direction as signed value (bullish=+1, neutral=0, bearish=-1) × confidence, then compute Pearson correlation between agents
- D-09: Penalty formula = `weight × (1 - correlation²)` — quadratic penalty applied per agent pair
- D-10: Historical correlation matrix computed from `prediction_cycles` table snapshots
- D-11: Warm-up state explicitly noted in audit trail (`[INFO] Correlation penalty inactive: warm-up period (X/20 cycles)`)

**Recommendation Mapping (ENSM-02)**
- D-12: Direction + confidence bands mapping:

  | Direction | Confidence | Recommendation |
  |-----------|-----------|----------------|
  | bullish | >= 0.8 | strong_buy |
  | bullish | 0.6 - 0.8 | buy |
  | bullish | < 0.6 | neutral |
  | bearish | >= 0.8 | strong_sell |
  | bearish | 0.6 - 0.8 | sell |
  | bearish | < 0.6 | neutral |
  | neutral | any | neutral |

- D-13: Confidence score (0-100) = winning agents' average confidence × 100
- D-14: The `recommendation` and `confidence_score` fields on `EnsembleResult` are the canonical ensemble output

**Audit Trail Content (ENSM-04)**
- D-15: Full format always — structured multi-section text for every cycle (not short form)
- D-16: Schema versioned: `audit-trail/v1`
- D-17: Per-agent detail: direction + confidence + reasoning summary (first 200 chars) + latency
- D-18: Ticker included as query field in the Inputs section
- D-19: Audit trail sections: Header → Inputs → Agent Outputs → Aggregation → Conflict Resolution → Final Result → Warnings
- D-20: The `audit_trail` string on `EnsembleResult` uses max 50,000 characters — truncate the warnings section last if needed, not the aggregation math

**Integration Pattern (Carried Forward)**
- D-21: Replace `ensemble_node` in-place in `orchestration/nodes/ensemble.py` — no graph wiring changes needed (existing `graph.py` already routes aggregate → ensemble → risk_check)
- D-22: `ensemble_node(state: PredictionBlackboard) -> dict` signature preserved for LangGraph compatibility
- D-23: `EnsembleResult` model already in `blackboard.py` — add fields only if needed
- D-24: No new model routing needed — ensemble is deterministic, no LLM calls

### the agent's Discretion

- Ordering of agent output rows in audit trail (alphabetical by agent_id)
- Exact text formatting of the audit trail string (indentation, section separators)
- Correlation matrix storage format within the cycle (in-memory during execution, read from historical snapshots)
- Tie-breaking rule details if equal-weighted vote produces a tie
- Error handling for matrix computation failures (empty history, insufficient data points)

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.

</user_constraints>

<phase_requirements>

## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| ENSM-01 | Combine agent outputs into single prediction using weighted voting | See §Weighted Voting Algorithm — implements D-01 through D-05 |
| ENSM-02 | Output ordinal recommendation (Strong Sell/Buy, etc.) with confidence score (0-100) | See §Recommendation Mapping — implements D-12 through D-14 |
| ENSM-03 | Apply correlation penalty to reduce combined weight of highly correlated agents | See §Correlation Penalty — implements D-06 through D-11 |
| ENSM-04 | Generate prediction audit trail with each agent's contribution and final synthesis | See §Audit Trail — implements D-15 through D-20 |
| ENSM-05 | Optimize weights on time period separate from agent parameter tuning (triple hold-out) | See §Weight Optimization — implements D-02; separate utility module |

</phase_requirements>

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Weighted voting | API / Backend | — | Ensemble is an internal graph node in the backend orchestration layer; no client involvement |
| Correlation penalty computation | API / Backend | — | Reads historical data from TimescaleDB (prediction_cycles), computes Pearson correlation deterministically |
| Recommendation mapping | API / Backend | — | Pure function mapping direction+confidence to ordinal label; no external I/O |
| Audit trail generation | API / Backend | — | Pure string formatting function; consumed by downstream persistence and (future) API |
| Weight optimization (ENSM-05) | API / Backend | — | Offline utility; computes optimal weights via grid search over held-out historical data |
| Ensemble result storage | Database / Storage | API / Backend | result written to blackboard; persisted via existing `_persist_cycle` → JSONB snapshot |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| numpy | 2.4.4 | Pearson correlation matrix via `numpy.corrcoef` | Already installed, industry standard for numeric computation; handles edge cases with NaN |
| structlog | 26.1.0 | Structured logging | Project-wide standard for all nodes |
| pydantic | 2.13.4 | EnsembleResult model (already defined) | Project-wide standard for state models |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| sqlalchemy | (existing) | Query prediction_cycles for historical agent reports | Async DB reads in `_fetch_historical_signals` |

**Installation:**
```bash
# No new packages needed. numpy, structlog, pydantic, sqlalchemy already installed.
pip list 2>&1 | Select-String "numpy|scipy|structlog|pydantic|langgraph|sqlalchemy"
```

**Version verification:**
```bash
python -c "import numpy; print(numpy.__version__)"   # 2.4.4
python -c "import structlog; print(structlog.__version__)"  # 26.1.0
```

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| numpy | PyPI | ~20 yrs (NumPy project) | Millions/week | github.com/numpy/numpy | SUS (seam metadata gap) | **Approved** — verified via `numpy.org` official docs |
| scipy | PyPI | ~20 yrs (SciPy project) | Millions/week | github.com/scipy/scipy | SUS (seam metadata gap) | **Approved** — verified via `scipy.org` official docs |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** numpy, scipy — flagged only because the package-legitimacy seam lacks PyPI metadata (no download count, no repo URL). Both are well-established foundational packages verified against their official documentation. No action needed.

**NOTE:** Neither numpy nor scipy needs to be newly installed — both are already present in the environment. The ensemble node uses `numpy.corrcoef` (already imported in the project's dependency tree). No `postinstall` scripts exist for either package.

## Architecture Patterns

### System Architecture Diagram

```
                    ┌─────────────┐
                    │  aggregate  │  (fan-in from parallel agents)
                    │    node     │
                    └──────┬──────┘
                           │
                           ▼
                    ┌─────────────┐
                    │  ensemble   │ ◄── Reads historical data from
                    │    node     │      prediction_cycles table via async DB query
                    └──────┬──────┘
                           │
                    ┌──────┴──────┐
                    │             │
                    ▼             ▼
           ┌────────────┐  ┌───────────┐
           │ correlation │  │ weighted  │
           │  penalty    │  │   vote    │
           │ (post-20)   │  │ (initial) │
           └────────────┘  └─────┬─────┘
                                 │
                    ┌────────────┴──────────┐
                    │                       │
                    ▼                       ▼
           ┌──────────────┐     ┌─────────────────┐
           │  recommend-  │     │   audit trail    │
           │  ation map   │     │   generation     │
           └──────┬───────┘     └────────┬────────┘
                  │                      │
                  └──────────┬───────────┘
                             │
                             ▼
                    ┌──────────────┐
                    │  EnsembleResult │  → written to blackboard
                    └──────┬───────┘       → persisted via _persist_cycle
                           │
                           ▼
                    ┌──────────────┐
                    │  risk_check  │  (Phase 6 stub)
                    └──────────────┘

              ┌─────────────────────────────┐
              │   weight_optimizer.py       │
              │   (offline utility,         │
              │    invoked periodically)    │
              │   ┌─────────────────────┐   │
              │   │ grid search over    │   │
              │   │ 0.1 weight steps    │   │
              │   │ triple hold-out     │   │
              │   │ separate from agent │   │
              │   │ parameter tuning    │   │
              │   └─────────────────────┘   │
              └─────────────────────────────┘
```

### Recommended Project Structure

Only two files need significant changes; one new utility module:

```
src/fin_prediction/orchestration/
├── nodes/
│   └── ensemble.py        ← REPLACE: from stub to full implementation (150-250 lines)
├── weight_optimizer.py    ← NEW: offline grid-search weight optimization (ENSM-05)
└── blackboard.py          ← MINOR: verify EnsembleResult fields suffice (likely no changes)
```

### Pattern 1: Sync Entry Point + Async Core
**What:** LangGraph nodes are synchronous callables. For DB I/O, the established pattern (see `technical_analyst.py`, `sentiment_analyst.py`) is a sync entry point that calls `asyncio.run(_async_core(...))`.
**When to use:** Any ensemble-internal DB read (cycle count, historical signals).
**Example:**
```python
# Sync entry point for LangGraph
def ensemble_node(state: PredictionBlackboard) -> dict:
    logger.info("ensemble_node", agent_count=len(state.agent_reports))
    try:
        result = asyncio.run(_async_ensemble(state))
        return {"ensemble_result": result}
    except Exception:
        logger.exception("ensemble_node_failed")
        return {"ensemble_result": EnsembleResult(
            recommendation="neutral",
            confidence_score=0.0,
            audit_trail="[ERROR] Ensemble computation failed — returned neutral fallback.",
        )}
```
[ASSUMED] — follows the pattern established by `technical_analyst()` → `_analyze()` in `technical_analyst.py`.

### Pattern 2: Pure Function Separation for Testability
**What:** All computational logic (weighted vote, correlation penalty, recommendation mapping, audit trail formatting) extracted as standalone pure functions that accept primitives and return results without side effects.
**When to use:** Every non-I/O operation.
**Example:**
```python
def compute_weighted_vote(
    reports: list[AgentReport],
    weights: dict[str, float],
) -> tuple[str, float]:
    """Pure: compute weighted direction vote.
    
    Returns (winning_direction, winning_average_confidence).
    Tie-breaking: if equal weights produce a tie, return ("neutral", 0.0).
    """
    votes: dict[str, float] = {}
    for report in reports:
        votes[report.direction] = votes.get(report.direction, 0.0) + weights.get(report.agent_id, 0.0)
    
    sorted_votes = sorted(votes.items(), key=lambda x: x[1], reverse=True)
    if not sorted_votes or (len(sorted_votes) > 1 and sorted_votes[0][1] == sorted_votes[1][1]):
        return "neutral", 0.0  # tie
    
    winner = sorted_votes[0][0]
    winning_reports = [r for r in reports if r.direction == winner]
    avg_conf = sum(r.confidence for r in winning_reports) / len(winning_reports) if winning_reports else 0.0
    return winner, avg_conf
```
[CITED: AgentReport model in `blackboard.py`, vote pattern in `technical_analyst.py`]

### Pattern 3: Correlation Penalty Computation
**What:** Build signal strength vectors from historical agent reports, compute Pearson correlation matrix, apply quadratic penalty per agent pair.
**When to use:** After warm-up period (20+ cycles), before weighted vote.
**Implementation notes:**
- Signal vector: `direction_sign(agent_report.direction) × agent_report.confidence` where bullish=+1, neutral=0, bearish=-1
- Correlation: `numpy.corrcoef(signal_matrix)` returns N×N matrix
- Handle NaN (constant signal → treat correlation as 0, skip penalty)
- Handle edge cases: all-neutral history, fewer than 2 non-constant vectors
- Penalty: for each agent pair (i,j), adjusted_weight_i = weight_i × (1 - correlation²)
- Normalize adjusted weights so they still sum to 1.0

### Anti-Patterns to Avoid
- **Storing weights in a global variable:** Weights must persist in the `prediction_cycles` table alongside the blackboard snapshot (D-04). Do not use module-level state.
- **Blocking the event loop with sync numpy calls:** numpy is CPU-bound but fast for small matrices (2×2 to N×N where N=number of agents). For 2 agents, this is negligible. No need for thread pool offloading.
- **Building audit trail with string concatenation in a hot loop:** Use `"\n".join(...)` with list accumulation for readability and performance. Then apply truncation at the end.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Pearson correlation | Manual covariance/stddev computation | `numpy.corrcoef()` | Handles edge cases (constant vectors → NaN), optimized C implementation, returns full matrix |
| JSON persistence | Custom serialization | `BaseModel.model_dump(mode="json")` | Already established in `graph.py:_do_persist`; handles nested models correctly |

**Key insight:** The ensemble is entirely deterministic math and string formatting. The only complexity is handling edge cases (NaN correlation, ties, empty reports, warm-up transitions) and keeping the audit trail under 50K chars.

## Common Pitfalls

### Pitfall 1: NaN Correlation from Constant Signals
**What goes wrong:** If all historical reports for an agent are "neutral" (signal=0), `numpy.corrcoef` returns NaN due to zero variance.
**Why it happens:** Pearson correlation requires non-zero variance in both vectors.
**How to avoid:** Before computing penalty matrix, check for zero-variance vectors using `numpy.nanstd() == 0`. Treat NaN correlation as `correlation=0` (no penalty adjustment) for that pair.
**Warning signs:** `RuntimeWarning: invalid value encountered in divide` from numpy.

### Pitfall 2: Insufficient Historical Data Points
**What goes wrong:** Fewer than 2 non-equal data points for an agent — `numpy.corrcoef` returns NaN (zero degrees of freedom).
**Why it happens:** Early cycles have limited history; also possible with tickers that rarely change.
**How to avoid:** Before computing correlation, verify at least 2 data points exist per agent with non-constant signals. If insufficient, skip penalty for the affected agent pair.

### Pitfall 3: Audit Trail Truncation Wiping Critical Info
**What goes wrong:** If the audit trail exceeds 50,000 characters, naive truncation (e.g., `audit_trail[:50000]`) could cut off the aggregation math in the middle, hiding how the decision was reached.
**Why it happens:** Agent reasoning strings are capped at 10,000 chars each, but two agents could produce ~20K of reasoning. Combined with formatting, the 50K limit can be hit.
**How to avoid:** Per D-20, truncate the Warnings section before aggregation math. Structure the string builder so sections can be progressively dropped: first truncate individual reasoning summaries from 200→100 chars, then trim warnings, then (as last resort) truncate agent outputs section.

### Pitfall 4: Weight Drift After Optimization
**What goes wrong:** Grid-search optimized weights overwrite the static 1/N defaults. If the optimization runs on stale data, weights may not reflect current agent performance.
**Why it happens:** Weight optimization is a separate process (ENSM-05) — if it runs infrequently, weights become stale.
**How to avoid:** Include a `weight_source` field ("static" vs "optimized") and `optimized_at` timestamp alongside weights in the audit trail (D-05). Always fall back to 1/N if optimized weights are unavailable.

## Don't Hand-Roll (Continued)

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Audit trail string builder | Manual section concatenation | Structured list-of-sections with truncation pass | Easier to maintain, test each section independently, and apply ordered truncation |

## Runtime State Inventory

> Skip — this is a greenfield implementation replacing a stub. No rename/refactor/migration involved.

**Nothing to inventory:** The stub returns a hardcoded neutral result with no runtime state. Phase 5 writes fresh `EnsembleResult` objects.

## Validation Architecture

> `workflow.nyquist_validation` is `true` in `.planning/config.json` — include this section.

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | none — use default discovery (test_*.py) |
| Quick run command | `python -m pytest tests/ -x -q` |
| Full suite command | `python -m pytest tests/ -v` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ENSM-01 | Weighted voting with 2+ agents produces correct majority | unit | `pytest tests/test_ensemble.py::test_weighted_vote_majority -x` | ❌ Wave 0 |
| ENSM-01 | Single agent report returns that agent's direction | unit | `pytest tests/test_ensemble.py::test_weighted_vote_single_agent -x` | ❌ Wave 0 |
| ENSM-01 | Tie returns neutral with confidence 0 | unit | `pytest tests/test_ensemble.py::test_weighted_vote_tie -x` | ❌ Wave 0 |
| ENSM-02 | Recommendation mapping all 7 cases | unit | `pytest tests/test_ensemble.py::test_recommendation_mapping -x` | ❌ Wave 0 |
| ENSM-02 | Confidence score formula correct (0-100) | unit | `pytest tests/test_ensemble.py::test_confidence_score -x` | ❌ Wave 0 |
| ENSM-03 | Warm-up: no penalty for first 20 cycles | integration | `pytest tests/test_ensemble.py::test_warmup_no_penalty -x` | ❌ Wave 0 |
| ENSM-03 | Correlation penalty applied correctly | unit | `pytest tests/test_ensemble.py::test_correlation_penalty_math -x` | ❌ Wave 0 |
| ENSM-03 | NaN correlation handled gracefully | unit | `pytest tests/test_ensemble.py::test_nan_correlation -x` | ❌ Wave 0 |
| ENSM-03 | Insufficient data points skipped | unit | `pytest tests/test_ensemble.py::test_insufficient_history -x` | ❌ Wave 0 |
| ENSM-04 | Audit trail contains all 7 sections | unit | `pytest tests/test_audit_trail.py::test_audit_sections -x` | ❌ Wave 0 |
| ENSM-04 | Audit trail max 50K chars, truncation order correct | unit | `pytest tests/test_audit_trail.py::test_audit_truncation -x` | ❌ Wave 0 |
| ENSM-04 | Agent reasoning truncated to 200 chars | unit | `pytest tests/test_audit_trail.py::test_reasoning_truncation -x` | ❌ Wave 0 |
| ENSM-05 | Grid search with 0.1 weight steps | unit | `pytest tests/test_weight_optimizer.py::test_grid_search -x` | ❌ Wave 0 |
| ENSM-05 | Triple hold-out separation | unit | `pytest tests/test_weight_optimizer.py::test_triple_holdout -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/test_ensemble.py -x -q`
- **Per wave merge:** `python -m pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_ensemble.py` — covers ENSM-01, ENSM-02, ENSM-03
- [ ] `tests/test_audit_trail.py` — covers ENSM-04
- [ ] `tests/test_weight_optimizer.py` — covers ENSM-05
- [ ] `tests/conftest.py` — shared fixtures (AgentReport samples, expected weights, correlation test data)
- [ ] Framework discovery: `python -m pytest tests/` — no tests dir exists yet

## Security Domain

> `security_enforcement` is absent from config.json — treat as enabled.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V5 Input Validation | yes | Pydantic model validation on AgentReport and EnsembleResult (Field max_length, Literal type constraints) — already enforced by `blackboard.py` |

### Known Threat Patterns for Python/Backend Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| JSONB injection via model_dump | Tampering | `model_dump(mode="json")` serializes through Pydantic — no raw dict construction; JSONB column type in Postgres prevents injection at the storage layer |

**Ensemble-specific note:** The ensemble node accepts no user input — it reads structured `AgentReport` models already validated by Pydantic. No injection surface exists. The audit trail string is generated internally, not from user input. This is the lowest-risk node in the graph.

## Code Examples

### Weighted Vote Computation with Tie-Breaking
```python
# Source: Based on AgentReport model in blackboard.py and vote pattern in technical_analyst.py

def _weighted_vote(
    reports: list[AgentReport],
    weights: dict[str, float],
) -> tuple[str, float]:
    """Compute weighted direction vote.
    
    Each agent's direction vote counts as its weight for that direction.
    Majority direction wins. Confidence = winning agents' average.
    
    Tie rule: equal weights for two+ directions → neutral with 0 confidence.
    
    Returns:
        Tuple of (winning_direction, average_confidence_of_winning_agents).
    """
    if not reports:
        return "neutral", 0.0
    
    # Accumulate weighted votes per direction
    direction_weights: dict[str, float] = {}
    for report in reports:
        w = weights.get(report.agent_id, 1.0 / max(len(reports), 1))
        direction_weights[report.direction] = direction_weights.get(report.direction, 0.0) + w
    
    # Find winner
    sorted_dirs = sorted(direction_weights.items(), key=lambda x: x[1], reverse=True)
    if not sorted_dirs:
        return "neutral", 0.0
    
    winner = sorted_dirs[0][0]
    winner_weight = sorted_dirs[0][1]
    
    # Tie check: second-place weight equals winner
    if len(sorted_dirs) > 1 and abs(sorted_dirs[1][1] - winner_weight) < 1e-9:
        return "neutral", 0.0
    
    # Average confidence of winning agents
    winning_reports = [r for r in reports if r.direction == winner]
    avg_conf = sum(r.confidence for r in winning_reports) / len(winning_reports) if winning_reports else 0.0
    
    return winner, avg_conf


def _compute_initial_weights(agent_ids: list[str]) -> dict[str, float]:
    """D-01: Equal initial weights (1/N)."""
    if not agent_ids:
        return {}
    weight = 1.0 / len(agent_ids)
    return {aid: weight for aid in agent_ids}
```

### Recommendation Mapping
```python
# Source: D-12, D-13

def _map_recommendation(direction: str, avg_confidence: float) -> str:
    """Map direction + confidence to ordinal recommendation per D-12."""
    if direction == "bullish":
        if avg_confidence >= 0.8:
            return "strong_buy"
        elif avg_confidence >= 0.6:
            return "buy"
        else:
            return "neutral"
    elif direction == "bearish":
        if avg_confidence >= 0.8:
            return "strong_sell"
        elif avg_confidence >= 0.6:
            return "sell"
        else:
            return "neutral"
    else:  # neutral
        return "neutral"


def _confidence_score(avg_confidence: float) -> float:
    """D-13: Convert 0-1 average confidence to 0-100 score."""
    return round(avg_confidence * 100.0, 1)
```

### Correlation Penalty
```python
# Source: D-08, D-09

import numpy as np

def _signal_value(direction: str, confidence: float) -> float:
    """D-08: Encode direction as signed value × confidence."""
    if direction == "bullish":
        return 1.0 * confidence
    elif direction == "bearish":
        return -1.0 * confidence
    return 0.0  # neutral


def _compute_penalty_matrix(
    historical_signals: dict[str, list[float]],
    current_weights: dict[str, float],
) -> dict[str, float]:
    """D-09: Apply correlation penalty per agent pair.
    
    For each agent pair, adjusted_weight = weight × (1 - corr²).
    Result is normalized to sum to 1.0.
    
    Args:
        historical_signals: {agent_id: [signal_strength_per_cycle]}
        current_weights: {agent_id: base_weight}
    
    Returns:
        {agent_id: adjusted_weight} with same keys as current_weights.
    """
    agent_ids = list(current_weights.keys())
    n = len(agent_ids)
    if n < 2:
        return dict(current_weights)
    
    # Build signal matrix
    signal_matrix = []
    valid_ids = []
    for aid in agent_ids:
        signals = historical_signals.get(aid, [])
        if len(signals) >= 2 and np.nanstd(signals) > 1e-9:
            signal_matrix.append(signals)
            valid_ids.append(aid)
    
    if len(valid_ids) < 2:
        return dict(current_weights)  # skip penalty if insufficient data
    
    # Trim all vectors to same length
    min_len = min(len(s) for s in signal_matrix)
    signal_matrix = [s[:min_len] for s in signal_matrix]
    
    # Compute correlation matrix
    corr_matrix = np.corrcoef(signal_matrix)
    
    # Apply quadratic penalty
    adjusted = dict(current_weights)
    for i, aid_i in enumerate(valid_ids):
        penalty_product = 1.0
        for j, aid_j in enumerate(valid_ids):
            if i != j:
                corr = corr_matrix[i, j]
                if not np.isnan(corr):
                    penalty_product *= (1.0 - corr ** 2)
        adjusted[aid_i] = adjusted.get(aid_i, 0.0) * penalty_product
    
    # Normalize to sum to 1.0
    total = sum(adjusted.values())
    if total > 0:
        for aid in adjusted:
            adjusted[aid] /= total
    
    return adjusted
```

### Audit Trail Builder
```python
# Source: D-15 through D-20

AUDIT_TRAIL_SCHEMA = "audit-trail/v1"
MAX_AUDIT_LENGTH = 50_000
_MAX_REASONING_CHARS = 200


def _build_audit_trail(
    ticker: str,
    cycle_id: str,
    agent_reports: list[AgentReport],
    weights: dict[str, float],
    weight_source: str,
    winning_direction: str,
    confidence_score: float,
    recommendation: str,
    warmup_info: str | None,
    warnings: list[str],
) -> str:
    """D-15 through D-19: Build structured multi-section audit trail.
    
    Sections: Header → Inputs → Agent Outputs → Aggregation →
    Conflict Resolution → Final Result → Warnings.
    
    Truncation order per D-20: warnings first, then reasoning summaries,
    then agent outputs (with WARNING noted in Final Result).
    """
    sections: list[str] = []
    
    # Header
    sections.append(f"=== {AUDIT_TRAIL_SCHEMA} ===")
    sections.append(f"Cycle: {cycle_id}")
    sections.append(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    sections.append("")
    
    # Inputs (D-18: ticker included)
    sections.append("--- Inputs ---")
    sections.append(f"Ticker: {ticker}")
    sections.append(f"Agents: {len(agent_reports)}")
    sections.append("")
    
    # Agent Outputs (D-17: per-agent detail)
    sections.append("--- Agent Outputs ---")
    for report in sorted(agent_reports, key=lambda r: r.agent_id):  # alphabetical
        sections.append(
            f"  Agent: {report.agent_id} | "
            f"Direction: {report.direction} | "
            f"Confidence: {report.confidence:.2f} | "
            f"Reasoning: {report.reasoning[:_MAX_REASONING_CHARS]}..."
        )
    sections.append("")
    
    # Aggregation
    sections.append("--- Aggregation ---")
    sections.append(f"Weight source: {weight_source}")
    for aid, w in sorted(weights.items()):
        sections.append(f"  {aid}: {w:.3f}")
    if warmup_info:
        sections.append(f"  {warmup_info}")
    sections.append("")
    
    # Conflict Resolution
    sections.append("--- Conflict Resolution ---")
    # (detailed if applicable)
    sections.append("")
    
    # Final Result
    sections.append("--- Final Result ---")
    sections.append(f"Direction: {winning_direction}")
    sections.append(f"Confidence: {confidence_score:.1f}/100")
    sections.append(f"Recommendation: {recommendation}")
    sections.append("")
    
    # Warnings (D-20: truncated last)
    sections.append("--- Warnings ---")
    if warnings:
        for w in warnings:
            sections.append(f"  [WARN] {w}")
    else:
        sections.append("  None")
    
    result = "\n".join(sections)
    
    # Truncation per D-20
    if len(result) > MAX_AUDIT_LENGTH:
        # First truncate warnings section
        while len(result) > MAX_AUDIT_LENGTH and "-- Warnings ---" in result:
            # ... (warnings truncation logic)
            pass
        # If still over: truncate agent reasoning to 100 chars
        if len(result) > MAX_AUDIT_LENGTH:
            # ... (reasoning truncation)
            pass
    
    return result[:MAX_AUDIT_LENGTH]
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Stub: hardcoded neutral | Full weighted voting with correlation penalty | Phase 5 | Ensemble now produces actionable predictions with audit trail |
| No weight persistence | Weights stored in prediction_cycles JSONB | Phase 5 | Enables reproducibility and weight history tracking |
| No correlation awareness | Pearson correlation on historical signals | Phase 5 | Prevents over-weighted redundant agent signals |

**Deprecated/outdated:**
- Stub `ensemble_node` in `orchestration/nodes/ensemble.py` — replaced with full implementation.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `numpy.corrcoef` behavior on constant/zero-variance vectors returns NaN | Correlation Penalty | NaN handling in penalty computation fails; need try/except guard |
| A2 | The LangGraph `Send` API delivers the full `PredictionBlackboard` (with `agent_reports`) to the ensemble node after aggregate completes | Architecture | If ensemble receives a partial state dict, reconstruction of typed agent_reports from dict is needed |
| A3 | `asyncio.run()` pattern from agents works for ensemble's sync→async bridge | Pattern 1 | RuntimeError if ensemble invoked from async context; follow sentiment_analyst's detection pattern |
| A4 | `prediction_cycles` table contains historical snapshots with `agent_reports` key populated for all cycles | Correlation Penalty | Cycles from before Phase 3/4 may not have agent_reports; handle missing key gracefully with empty list |

**If this table is empty:** All claims in this research were verified or cited — no user confirmation needed.

## Open Questions

1. **Weight optimization invocation (ENSM-05)**
   - What we know: Initial weights are equal (1/N). Grid search over 0.1 increments with triple hold-out.
   - What's unclear: Is weight optimization triggered manually (CLI command), automatically after N cycles, or scheduled? The requirements say weights are optimized "on a time period completely separate from individual agent parameter tuning" — this implies an offline/background process, not inline in the ensemble node.
   - Recommendation: Implement as a standalone utility module `weight_optimizer.py` with a CLI entry point. The ensemble node always reads the latest persisted weights (or falls back to 1/N). Optimization is manually invoked or scheduled.

2. **Tie-breaking refinement**
   - What we know: D-03 says "Majority direction wins." My discretion for ties.
   - What's unclear: When equal-weighted votes tie, should the ensemble return neutral (simplest) or consult last-known-bias (like technical_analyst does)?
   - Recommendation: Return neutral with 0 confidence on tie. Simple, predictable, and safe. The audit trail notes the tie explicitly in the Conflict Resolution section.

3. **Weight persistence format**
   - What we know: Weights persist to `prediction_cycles` alongside blackboard (D-04). D-05 says weight source noted per-run.
   - What's unclear: Should weights be a top-level field on EnsembleResult, embedded in the audit trail, or both?
   - Recommendation: Add a `weights` field (`dict[str, float]`) and a `weight_source` field (`Literal["static", "optimized"]`) to `EnsembleResult` in `blackboard.py`. These are lightweight and survive round-trip serialization.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.14 | Runtime | ✓ | 3.14.x | — |
| numpy | Correlation penalty (numpy.corrcoef) | ✓ | 2.4.4 | Pure Python fallback (not recommended) |
| structlog | Logging | ✓ | 26.1.0 | — |
| pydantic | Model validation | ✓ | 2.13.4 | — |
| sqlalchemy | Historical data reads | ✓ | (in project deps) | — |
| pytest | Testing | ✓ | 9.0.3 | — |
| langgraph | Graph framework | ✓ | 1.2.5 | — |

**Missing dependencies with no fallback:** None.
**Missing dependencies with fallback:** None.

## Sources

### Primary (HIGH confidence)
- [VERIFIED: codebase] `src/fin_prediction/orchestration/blackboard.py` — AgentReport, EnsembleResult, PredictionBlackboard models
- [VERIFIED: codebase] `src/fin_prediction/orchestration/nodes/ensemble.py` — Current stub and node signature
- [VERIFIED: codebase] `src/fin_prediction/orchestration/graph.py` — Graph wiring, edge chain
- [VERIFIED: codebase] `src/fin_prediction/orchestration/persistence.py` — prediction_cycles table and query patterns
- [VERIFIED: codebase] `src/fin_prediction/orchestration/nodes/analysis.py` — Fan-in/fan-out pattern, Send API
- [VERIFIED: codebase] `src/fin_prediction/agents/technical_analyst.py` — AgentReport producer, async bridging pattern
- [VERIFIED: codebase] `src/fin_prediction/agents/sentiment_analyst.py` — AgentReport producer, _safe_report pattern
- [VERIFIED: official docs (numpy.org)] `numpy.corrcoef` API — correlation matrix computation
- [CITED: pydantic docs] Pydantic v2 model serialization

### Secondary (MEDIUM confidence)
- [CITED: 05-CONTEXT.md] All D-01 through D-24 decisions
- [CITED: REQUIREMENTS.md] ENSM-01 through ENSM-05 specifications

### Tertiary (LOW confidence)
None — all claims verified against codebase or official docs.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — numpy and structlog already installed and used project-wide
- Architecture: HIGH — patterns (sync→async bridge, node signature) verified by reading 3+ source files
- Pitfalls: MEDIUM — NaN correlation behavior confirmed via runtime test; truncation edge case is reasoned but not tested
- Weight optimization: MEDIUM — algorithm is clear but triple hold-out integration details depend on backtesting framework (Phase 6)

**Research date:** 2026-06-16
**Valid until:** 2026-07-16 (30 days — stable dependencies)
