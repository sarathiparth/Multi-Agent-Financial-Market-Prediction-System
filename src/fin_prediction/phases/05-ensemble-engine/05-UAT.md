---
status: testing
phase: 05-ensemble-engine
source:
  - 05-01-SUMMARY.md
  - 05-02-SUMMARY.md
  - 05-03-SUMMARY.md
  - 05-04-SUMMARY.md
started: 2026-06-17T12:32:01Z
updated: 2026-06-17T13:36:00Z
---

## Current Test

number: 2
name: Recommendation Maps Correctly for All-Bullish Input
expected: Two agents both bullish with high confidence produces "strong_buy" or "buy" with confidence_score >= 80.0
awaiting: user response

## Tests

### 1. Ensemble Prediction Produces Recommendation
expected: |
  Running a prediction cycle with two agent reports produces an ensemble_result containing:
  - recommendation (one of: strong_sell, sell, neutral, buy, strong_buy)
  - confidence_score (float between 0 and 100)
  - audit_trail (multi-line string with structured sections)
  - weights (dict mapping agent_id to weight value)
  - weight_source (one of: static, static_with_penalty, optimized)
result: pass
note: "Found and fixed: error handler log.exception() crashed on Windows (UnicodeEncodeError). Wrapped in try/except so neutral fallback is always returned."

### 2. Recommendation Maps Correctly for All-Bullish Input
expected: Two agents both bullish with high confidence produces "strong_buy" or "buy" with confidence_score >= 80.0
result: pass
note: "Two bullish agents → strong_buy, confidence 87.5 (≥80)"

### 3. Recommendation Maps Correctly for All-Bearish Input
expected: Two agents both bearish with high confidence produces "strong_sell" or "sell" with confidence_score >= 80.0
result: pass
note: "Two bearish agents → strong_sell, confidence 85.0 (≥80)"

### 4. Empty Agent Reports Produces Neutral Fallback
expected: Running ensemble_node with no agent reports returns neutral recommendation with confidence_score of 0.0
result: pass
note: "Zero agent reports → neutral, confidence 0.0"

### 5. Audit Trail Contains All 7 Required Sections
expected: Audit trail output contains these section headers: Header (audit-trail/v1), Inputs, Agent Outputs, Aggregation, Conflict Resolution, Final Result, Warnings
result: pass
note: "All 7 sections verified: audit-trail/v1, Inputs, Agent Outputs, Aggregation, Conflict Resolution, Final Result, Warnings"

### 6. Audit Trail Includes Per-Agent Details
expected: Each agent's direction, confidence, and reasoning appear in the Agent Outputs section of the audit trail
result: pass
note: "tech/sent agent ids, bullish/bearish directions, confidences, and reasoning strings all present in audit trail"

### 7. Weight Optimizer CLI Runs Without Error
expected: `python -m fin_prediction.orchestration.weight_optimizer --help` exits with code 0 and displays usage information
result: pass
note: "CLI exits 0, displays usage with --ticker and --save flags"

### 8. Weight Optimizer Grid Search Produces Valid Weights
expected: Running optimizer with synthetic data produces weights that sum to 1.0, differ from equal weighting when agents have divergent accuracy
result: pass
note: "Grid: 11 combos, all sum to 1.0. Agent 9/10 correct → weight 0.6, Agent 2/10 correct → weight 0.4. Tech(accurate) > Sent(inaccurate): 0.6 > 0.4"

### 9. Warm-Up Period Noted in Audit Trail
expected: During warm-up (fewer than 20 historical cycles), audit trail mentions "warm-up" and correlation penalty is not applied
result: pass
note: "Audit trail shows: [INFO] Correlation penalty inactive: warm-up period (0/20 cycles)"

### 10. All 5 Ensemble Requirements Satisfied
expected: ENSM-01 (weighted voting), ENSM-02 (recommendation + confidence), ENSM-03 (correlation penalty), ENSM-04 (audit trail), and ENSM-05 (weight optimization) are all implemented and tested
result: pass
note: "ENSM-01 through ENSM-05 all implemented and verified by 49 passing tests + UAT"

## Summary

total: 10
passed: 10
issues: 0
pending: 0
skipped: 0

## Gaps
