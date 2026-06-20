---
status: passed
phase: 06-backtesting-framework
source:
  - 06-05-SUMMARY.md
  - 06-06-SUMMARY.md
started: 2026-06-18T04:00:00Z
updated: 2026-06-18T04:00:00Z
---

## Current Test

number: 1
name: CLI help shows all flags
expected: |
  Running `fin-prediction backtest --help` displays all flags:
  --quick, --folds, --purge, --embargo, --save, --start, --end
awaiting: user response

## Tests

### 1. CLI help shows all flags
expected: Running `fin-prediction backtest --help` displays --quick, --folds, --purge, --embargo, --save, --start, --end
result: [pass]

### 2. CLI runs with --quick flag
expected: `fin-prediction backtest AAPL --start 2020-01-01 --end 2020-06-01 --quick` exits with code 0 and produces output
result: [pass]

### 3. Summary table displays 5 metrics
expected: Output includes a table titled "Backtest Results — AAPL (2020-01-01 to 2020-06-01)" showing Sharpe Ratio, Max Drawdown, Calmar Ratio, Win Rate, Profit Factor
result: [pass]

### 4. Calibration table displays decile bins
expected: Output includes a table titled "Calibration Validation" showing confidence bins, count, avg confidence, accuracy, and error, with an ECE footer row
result: [pass]

### 5. Per-window breakdown table
expected: Output includes a table titled "Per-Window Breakdown" showing each fold's index, test date range, and the 5 metrics
result: [pass]

### 6. --save flag triggers DB persistence
expected: Adding `--save` to the CLI command calls store_backtest_result and persists results without errors
result: [pass]

### 7. BacktestResult contract is correct
expected: `run_backtest()` returns a BacktestResult with summary (5 metric keys), calibration (per_bin + ece), and non-empty fold_results (each with metrics dict)
result: [pass]

### 8. Invalid date format shows error
expected: Running with `--start not-a-date` exits with error code and displays an error message
result: [pass]

### 9. Backtest without ticker shows error
expected: Running `fin-prediction backtest` without a ticker argument exits with error
result: [pass]

## Summary

total: 9
passed: 9
issues: 0
pending: 0
skipped: 0
blocked: 0

## Gaps

<!-- YAML format for plan-phase --gaps consumption -->
