# Requirements: Multi-Agent Financial Market Prediction System

**Defined:** 2025-06-13
**Core Value:** Generate actionable, well-reasoned financial market predictions by combining diverse analytical perspectives through coordinated AI agents.

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Data Pipeline

- [x] **DATA-01**: System ingests daily OHLCV market data for a configurable ticker universe from at least one data source (yfinance)
- [x] **DATA-02**: System normalizes ingested market data to a consistent schema with fields: timestamp, ticker, open, high, low, close, volume
- [x] **DATA-03**: System stores normalized data in a time-series database with incremental update capability requiring no full refresh
- [x] **DATA-04**: System explicitly marks missing data intervals rather than imputing or forward-filling silently
- [x] **DATA-05**: System computes and persists at least 15 technical indicators (RSI, MACD, Bollinger Bands, SMA, EMA, ADX, Stochastic, OBV, ATR, Ichimoku) for each ticker
- [x] **DATA-06**: System enforces point-in-time data integrity by recording the availability timestamp alongside each data point

### Orchestration

- [ ] **ORCH-01**: System executes prediction cycles via a state machine with defined phases: data ingestion, parallel agent analysis, ensemble, risk check, and output
- [ ] **ORCH-02**: System runs independent analyst agents in parallel within a single prediction cycle
- [ ] **ORCH-03**: System uses hub-and-spoke communication topology where agents communicate through a central shared blackboard, not peer-to-peer
- [ ] **ORCH-04**: System implements a typed PredictionBlackboard schema (Pydantic) defining shared state for agent reports, debate history, ensemble result, and risk assessment
- [ ] **ORCH-05**: System routes deterministic tasks to fast/cheap LLM models and reasoning tasks to deep/expensive models via a configurable ModelRouter
- [ ] **ORCH-06**: System provides an abstract Agent base class with a standard `analyze(context) -> Signal` interface enabling new agent types without orchestration changes
- [ ] **ORCH-07**: System persists completed prediction cycle state (blackboard contents, agent reports, final prediction) to a database for audit and reproducibility

### Technical Analysis

- [ ] **TECH-01**: Technical Analysis Agent computes at least 15 technical indicators including RSI, MACD, Bollinger Bands, SMA, EMA, ADX, Stochastic, OBV, ATR, and Ichimoku
- [ ] **TECH-02**: Technical Analysis Agent outputs a structured report with signal direction (bullish/bearish/neutral), confidence score (0.0-1.0), and supporting indicator values
- [ ] **TECH-03**: Technical Analysis Agent operates without LLM inference — all computation uses deterministic libraries (TA-Lib or pandas-ta)

### Sentiment Analysis

- [x] **SENT-01**: Sentiment Analysis Agent ingests financial news articles relevant to a given ticker from at least one news API
- [x] **SENT-02**: Sentiment Analysis Agent classifies article sentiment using FinBERT as the primary model
- [x] **SENT-03**: Sentiment Analysis Agent outputs a structured report with aggregate sentiment score, top headlines, article count, and confidence level
- [x] **SENT-04**: Sentiment Analysis Agent cites a retrievable source for every numerical claim or quotation in its output

### Ensemble Engine

- [x] **ENSM-01**: Ensemble Engine combines all agent outputs into a single prediction using weighted voting
- [x] **ENSM-02**: Ensemble Engine outputs an ordinal recommendation (Strong Sell, Sell, Neutral, Buy, Strong Buy) with a confidence score (0-100)
- [x] **ENSM-03**: Ensemble Engine applies a correlation penalty to reduce the combined weight of highly correlated agent predictions
- [x] **ENSM-04**: Ensemble Engine generates a prediction audit trail containing each agent's contribution, reasoning summary, and final synthesis
- [x] **ENSM-05**: Ensemble Engine optimizes its weights on a time period completely separate from individual agent parameter tuning (triple hold-out)

### Backtesting

- [ ] **BACK-01**: Backtesting framework runs walk-forward analysis with Combinatorial Purged Cross-Validation to prevent information leakage
- [ ] **BACK-02**: Backtesting framework enforces point-in-time data constraints where no future information is available to any prediction at any point in the backtest
- [ ] **BACK-03**: Backtesting framework reports standard performance metrics: Sharpe ratio, maximum drawdown, Calmar ratio, win rate, and profit factor
- [ ] **BACK-04**: Backtesting framework uses survivorship-bias-free historical data including delisted securities
- [ ] **BACK-05**: Risk assessment module computes volatility, Value-at-Risk (VaR), and position sizing recommendations alongside each prediction
- [ ] **BACK-06**: Backtesting framework validates prediction calibration by comparing actual accuracy to predicted confidence across all confidence bands

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Fundamental Analysis

- **FUND-01**: Fundamental Analysis Agent computes discounted cash flow (DCF) valuation for a given ticker using projected cash flows and terminal value
- **FUND-02**: Fundamental Analysis Agent computes valuation ratios: P/E, P/B, PEG, and debt-to-equity from financial statements
- **FUND-03**: Fundamental Analysis Agent ingests SEC EDGAR filings (10-K, 10-Q) to extract financial statement data for analysis
- **FUND-04**: Fundamental Analysis Agent outputs a structured report with valuation range, ratio summary, financial health score, and confidence level

### Macroeconomic Analysis

- **MACRO-01**: Macroeconomic Agent ingests economic indicators (interest rates, inflation, GDP, unemployment) from FRED API
- **MACRO-02**: Macroeconomic Agent classifies the current market regime (bull, bear, high-volatility, range-bound) based on macro data
- **MACRO-03**: Macroeconomic Agent outputs a structured report with regime classification, key indicator trends, and sector impact assessment

### API/Interface

- **API-01**: System exposes predictions via a REST API (FastAPI) returning structured JSON with ticker, direction, confidence, and timestamp
- **API-02**: API returns the prediction audit trail on request, showing each contributing agent's report and final synthesis
- **API-03**: System provides an interactive dashboard (Streamlit) displaying current predictions with confidence indicators and drill-down per agent
- **API-04**: Dashboard visualizes agent consensus via a radar chart and prediction performance over time

### Advanced Ensemble Methods

- **ENSM-06**: Ensemble Engine detects prevailing market regime using Hidden Markov Models or equivalent change-point detection
- **ENSM-07**: Ensemble Engine dynamically adjusts agent weights based on the detected market regime
- **ENSM-08**: Ensemble Engine supports a structured agent debate protocol with configurable rounds of bull/bear argument and counter-argument

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Real-time trading execution | Prediction-only system; automated execution introduces regulatory risk and infrastructure complexity |
| Brokerage API integration | Massive maintenance burden and security risk; users integrate predictions with their own broker tools |
| High-frequency trading (HFT) support | LLM agents are inherently too slow for sub-second decisions; contradicts batch-processing design constraint |
| Portfolio management | Multi-asset allocation and rebalancing are separate concerns requiring proven single-asset accuracy first |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| DATA-01 | Phase 1 | Complete |
| DATA-02 | Phase 1 | Complete |
| DATA-03 | Phase 1 | Complete |
| DATA-04 | Phase 1 | Pending |
| DATA-05 | Phase 1 | Complete |
| DATA-06 | Phase 1 | Complete |
| ORCH-01 | Phase 2 | Pending |
| ORCH-02 | Phase 2 | Pending |
| ORCH-03 | Phase 2 | Pending |
| ORCH-04 | Phase 2 | Pending |
| ORCH-05 | Phase 2 | Pending |
| ORCH-06 | Phase 2 | Pending |
| ORCH-07 | Phase 2 | Pending |
| TECH-01 | Phase 3 | Pending |
| TECH-02 | Phase 3 | Pending |
| TECH-03 | Phase 3 | Pending |
| SENT-01 | Phase 4 | Complete |
| SENT-02 | Phase 4 | Complete |
| SENT-03 | Phase 4 | Complete |
| SENT-04 | Phase 4 | Complete |
| ENSM-01 | Phase 5 | Complete |
| ENSM-02 | Phase 5 | Complete |
| ENSM-03 | Phase 5 | Complete |
| ENSM-04 | Phase 5 | Complete |
| ENSM-05 | Phase 5 | Complete |
| BACK-01 | Phase 6 | Pending |
| BACK-02 | Phase 6 | Pending |
| BACK-03 | Phase 6 | Pending |
| BACK-04 | Phase 6 | Pending |
| BACK-05 | Phase 6 | Pending |
| BACK-06 | Phase 6 | Pending |

**Coverage:**

- v1 requirements: 31 total
- Mapped to phases: 31
- Unmapped: 0 ✓

---

*Requirements defined: 2025-06-13*
*Last updated: 2026-06-13 after roadmap creation*
