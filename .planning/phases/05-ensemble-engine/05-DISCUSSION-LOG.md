# Phase 5: Ensemble Engine - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-16
**Phase:** 05-ensemble-engine
**Areas discussed:** Weighting Strategy, Correlation Penalty, Recommendation Mapping, Audit Trail Content

---

## Weighting Strategy

| Option | Description | Selected |
|--------|-------------|----------|
| Equal weights | Equal weights (1/N) when no historical data | ✓ |
| Confidence-weighted | Weights based on reported confidence | |
| Fixed config weights | Hard-coded weights in settings | |

**User's choice:** Equal weights (1/N)
**Notes:** Decided in a prior session (loaded from checkpoint)

| Option | Description | Selected |
|--------|-------------|----------|
| Grid search (0.1 increments) | Grid search over weight steps for triple hold-out | ✓ |
| Bayesian optimization | Bayesian approach for weight optimization | |
| Defer optimization | Skip optimization for now | |

**User's choice:** Grid search over weight steps (0.1 increments)
**Notes:** Decided in a prior session (loaded from checkpoint)

| Option | Description | Selected |
|--------|-------------|----------|
| Weighted vote share | Each agent's direction vote counts as its weight. Majority wins | ✓ |
| Continuous score blend | Blend scores continuously instead of discrete voting | |

**User's choice:** Weighted vote share
**Notes:** Decided in a prior session (loaded from checkpoint)

| Option | Description | Selected |
|--------|-------------|----------|
| Persist to DB | Optimal weights stored in prediction_cycles table | ✓ |
| Per-cycle only | Weights recalculated each cycle | |

**User's choice:** Persist to DB
**Notes:** Decided in a prior session (loaded from checkpoint)

---

## Correlation Penalty

| Option | Description | Selected |
|--------|-------------|----------|
| Equal weights, no penalty | No correlation penalty until N cycles complete | ✓ |
| Flat default correlation | Assume 0.3 default correlation until historical data | |
| Real-time fallback | Use agreement heuristic until matrix is ready | |

**User's choice:** Equal weights, no penalty
**Notes:** Warm-up period with no penalty

| Option | Description | Selected |
|--------|-------------|----------|
| 5 cycles | Quick warm-up, meaningful within a day | |
| 10 cycles | More statistically stable | |
| 20 cycles | Conservative — solid sample size | ✓ |

**User's choice:** 20 cycles
**Notes:** First correlation matrix after 20 cycles

| Option | Description | Selected |
|--------|-------------|----------|
| Direction agreement only | Binary: do agents agree on direction? | |
| Direction + confidence delta | Confidence-weighted agreement | |
| Signal strength vector | Encode direction as signed (-1/0/+1) × confidence, Pearson correlation | ✓ |

**User's choice:** Signal strength vector
**Notes:** Most informative metric for financial signal data

| Option | Description | Selected |
|--------|-------------|----------|
| Weight × (1 - correlation) | Proportional penalty | |
| Weight × max(0, 0.5 - correlation) | Only penalize above 0.5 | |
| Weight × (1 - correlation²) | Quadratic penalty | ✓ |

**User's choice:** Weight × (1 - correlation²)
**Notes:** Quadratic provides lighter penalty at low correlation, harsher at high

---

## Recommendation Mapping

| Option | Description | Selected |
|--------|-------------|----------|
| Direction + confidence bands | Map direction + confidence level to ordinal recommendation | ✓ |
| Continuous score line | Map weighted vote share (-1 to +1) to 5 equal bands | |
| Threshold-based rules | Custom thresholds per level | |

**User's choice:** Direction + confidence bands
**Notes:** Bullish+conf>=0.8→strong_buy, 0.6-0.8→buy, <0.6→neutral. Bearish mirrors. Neutral→neutral.

| Option | Description | Selected |
|--------|-------------|----------|
| Winning agents' avg confidence × 100 | Scale 0-1 to 0-100 | ✓ |
| Margin of victory | How much the winning side won by | |
| Blend: margin + confidence | Weighted combo (70% margin, 30% confidence) | |

**User's choice:** Winning agents' avg confidence × 100
**Notes:** Simple, directly from vote outcome

| Option | Description | Selected |
|--------|-------------|----------|
| Equal bands | 0-0.2, 0.2-0.4, 0.4-0.6, 0.6-0.8, 0.8-1.0 | ✓ |
| Skewed toward conviction | Narrower low bands, wider high bands | |
| Narrow neutral, wide extremes | Minimal neutral zone | |

**User's choice:** Equal bands
**Notes:** Confidence bands use even division of 0-1 range

| Option | Description | Selected |
|--------|-------------|----------|
| Below 0.6 = neutral | Low-confidence bullish defaults to neutral | ✓ |
| Minimum buy | Even low-confidence bullish → buy | |

**User's choice:** Below 0.6 = neutral
**Notes:** Low-confidence signals don't produce extreme recommendations

---

## Audit Trail Content

| Option | Description | Selected |
|--------|-------------|----------|
| Full format always | Structured multi-section trail for every cycle | ✓ |
| Short form by default, full on warn | Short for clean runs, full detail on warnings | |

**User's choice:** Full format always
**Notes:** Since cycles are batched (not real-time), storage isn't a concern

| Option | Description | Selected |
|--------|-------------|----------|
| Direction + confidence + reasoning summary | Direction, confidence, reasoning snippet (first 200 chars), latency | ✓ |
| Direction + confidence only | Minimal, just the signal | |
| Full AgentReport contents | Include entire reasoning text | |

**User's choice:** Direction + confidence + reasoning summary
**Notes:** Reasoning summary (first 200 chars) balances diagnostic value with size constraints

| Option | Description | Selected |
|--------|-------------|----------|
| Include ticker as query | The ticker symbol is public/non-sensitive | ✓ |
| Skip preview section | Redundant — already in blackboard | |

**User's choice:** Include ticker as query
**Notes:** Ticker included in audit trail Inputs section for self-containment

---

## the agent's Discretion

- Ordering of agent output rows in audit trail
- Exact text formatting of audit trail string
- Correlation matrix storage format within the cycle
- Tie-breaking rule details if equal-weighted vote produces a tie
- Error handling for matrix computation failures

## Deferred Ideas

None.
