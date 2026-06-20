# Plan 06-06 Summary — CLI Command

## Status: ✅ Complete

### Files Modified/Created
| File | Purpose |
|------|---------|
| `src/fin_prediction/cli/backtest_cmd.py` | `backtest` Typer command with Rich table display and --save persistence |
| `src/fin_prediction/cli/app.py` | Registered backtest command in `_add_commands()` |
| `tests/backtest/test_cli.py` | 9 tests covering CLI flags, display functions, and persistence |

### CLI Usage
```
fin-prediction backtest AAPL --start 2020-01-01 --end 2020-06-01 --quick
fin-prediction backtest AAPL --start 2020-01-01 --end 2020-12-31 --folds 10 --save
```

### Display Tables
- **Summary table**: Number of Folds, Total Cycles, Sharpe Ratio, Max Drawdown, Calmar Ratio, Win Rate, Profit Factor
- **Per-Window Breakdown**: Fold index, test date range, all 5 metrics per fold
- **Calibration Validation**: Decile bins with count, avg confidence, accuracy, calibration error + ECE footer

### Key Decisions
- **Flat command** (`backtest` not `backtest run`): Matches existing `predict`/`ingest` flat command pattern
- **asyncio.run bridge**: Sync CLI calls async runner via `asyncio.run()` (matching graph.py pattern)
- **Error handling**: Wraps in try/except, prints error via Rich, exits with code 1 (matching predict_cmd.py)

### Test Results
```
9 passed in 6.63s
```
