# Phase 3: Technical Analysis Agent - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-13
**Phase:** 3-technical-analysis-agent
**Areas discussed:** Signal Generation Logic, Confidence Scoring, Data Source Strategy, Async/Sync Bridge

---

## Signal Generation Logic

| Option | Description | Selected |
|--------|-------------|----------|
| Standard threshold rules | RSI>70=overbought=bearish, MACD>0=bullish, Price>BB_upper=overextended=bearish | ✓ |
| Z-score / deviation scoring | Score each indicator by standard deviation from history | |
| Hybrid approach | Threshold-based primary with z-score calibration | |

**User's choice:** Standard threshold rules

---

| Option | Description | Selected |
|--------|-------------|----------|
| All indicators equally | Each of 25 columns votes equally, simple majority | ✓ |
| By category | Group into 4-5 categories, category-level voting | |
| By classic signal groups | Only 10 classic indicators with known cross/level rules | |

**User's choice:** All indicators equally

---

| Option | Description | Selected |
|--------|-------------|----------|
| Hard-coded constants | Thresholds as module-level constants | ✓ |
| YAML config | Thresholds in config file alongside model_routing | |

**User's choice:** Hard-coded constants

---

| Option | Description | Selected |
|--------|-------------|----------|
| Latest values only | Single most recent completed day | ✓ |
| Recent window | 3-5 day trend window for direction confirmation | |

**User's choice:** Latest values only

---

| Option | Description | Selected |
|--------|-------------|----------|
| All 25 columns | Every indicator column including sub-components | ✓ |
| 15 classic indicators | Named indicator groups only, skip sub-components | |

**User's choice:** All 25 columns

---

| Option | Description | Selected |
|--------|-------------|----------|
| Standard thresholds | RSI 30/70, MACD 0-cross, ROC 0-cross, CCI +/-100, Williams %R -20/-80 | ✓ |
| Custom thresholds | User specifies different values | |

**User's choice:** Standard thresholds as described

---

| Option | Description | Selected |
|--------|-------------|----------|
| Standard rules | Close>SMA/EMA=bullish, ADX>25=trending, BB price relative, ATR/Keltner neutral | ✓ |
| Custom rules | User specifies different rules | |

**User's choice:** Standard rules

---

| Option | Description | Selected |
|--------|-------------|----------|
| Standard rules | OBV rising/falling, VWAP relative, Stoch K 20/80, Ichimoku cloud position, Tenkan/Kijun cross | ✓ |
| Custom rules | User specifies different rules | |

**User's choice:** Standard rules

---

## Confidence Scoring

| Option | Description | Selected |
|--------|-------------|----------|
| Simple proportion | confidence = winning vote share / total | |
| Strength-weighted | Each indicator weighted by decisiveness | |
| Tiered confidence bands | Map vote % to discrete bands (high/medium/low) | ✓ |

**User's choice:** Tiered confidence bands

---

| Option | Description | Selected |
|--------|-------------|----------|
| 70/55 split | >=70% high, >=55% medium, >50% low | |
| 80/60 split | >=80% high, >=60% medium, >50% low | ✓ |
| 75/60 split | >=75% high, >=60% medium, >50% low | |

**User's choice:** 80/60 split

---

| Option | Description | Selected |
|--------|-------------|----------|
| Neutral with zero confidence | Return neutral, 0.0 confidence | |
| Neutral with last-known bias | Carry forward previous session's confidence | ✓ |

**User's choice:** Neutral with last-known bias

---

| Option | Description | Selected |
|--------|-------------|----------|
| In-memory module-level dict | Simple dict, resets on restart | |
| Database (prediction_cycles table) | Read previous blackboard snapshot | ✓ |

**User's choice:** Database (prediction_cycles table)

---

## Data Source Strategy

| Option | Description | Selected |
|--------|-------------|----------|
| Read from DB (indicators table) | Pre-computed indicators already stored by ingestion | ✓ |
| Recompute from OHLCV | Read raw OHLCV and recompute with TA-Lib | |

**User's choice:** Read from DB (indicators table)

---

## Async/Sync Bridge

| Option | Description | Selected |
|--------|-------------|----------|
| asyncio.run() inside agent | Wrap async DB in asyncio.run(), same pattern as ingest_node | ✓ |
| Make agent async | Change agent_fn to async, modify graph node | |

**User's choice:** asyncio.run() inside the agent

---

| Option | Description | Selected |
|--------|-------------|----------|
| Use existing engine session | Import get_session from engine.py | ✓ |
| Agent-specific connection | Separate DB config for agent | |

**User's choice:** Use existing engine session

---

## the agent's Discretion

- Agent module file location and internal structure
- DB query details for fetching indicator rows
- Field mapping from 25 indicator columns to AgentReport reasoning text
- Error handling for missing indicator data

## Deferred Ideas

None.
