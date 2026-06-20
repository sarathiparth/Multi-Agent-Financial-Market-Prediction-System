# Roadmap: Multi-Agent Financial Market Prediction System

## Overview

Build a multi-agent AI system that generates actionable financial market predictions by combining specialized analytical agents. Starting with a reliable data pipeline and orchestration foundation, the system progressively adds technical and sentiment analysis agents, an ensemble engine to consolidate predictions, and a rigorous backtesting framework for validation. Each phase delivers an end-to-end user capability, from data ingestion to verified predictions.

## Phases

- [ ] **Phase 1: Core CLI** - Ingest, normalize, store, and compute indicators for market data with point-in-time integrity, exposed via CLI
- [x] **Phase 2: Orchestration Foundation** - LangGraph-based multi-agent workflow with state machine, blackboard, and model routing
- [x] **Phase 3: Technical Analysis Agent** - Deterministic technical indicator computation with structured signal reports (completed 2026-06-13)
- [x] **Phase 4: Sentiment Analysis Agent** - Financial news sentiment analysis using FinBERT with source-grounded output (completed 2026-06-15)
- [x] **Phase 5: Ensemble Engine** - Weighted voting ensemble with correlation penalty, audit trail, and triple hold-out optimization
- [ ] **Phase 6: Backtesting Framework** - Walk-forward validation with CPCV, risk assessment, and point-in-time enforcement

## Phase Details

### Phase 1: Core CLI

**Goal**: Users can reliably ingest, normalize, store, and verify financial market data with full point-in-time integrity for a configurable ticker universe.
**Mode**: mvp
**Depends on**: Nothing (first phase)
**Requirements**: DATA-01, DATA-02, DATA-03, DATA-04, DATA-05, DATA-06
**Success Criteria** (what must be TRUE):

  1. User can configure a ticker universe and trigger OHLCV data ingestion from yfinance (or equivalent source)
  2. User observes normalized market data stored in a time-series database with incremental updates requiring no full refresh
  3. User can identify missing data intervals explicitly marked in storage rather than silently imputed
  4. User can query at least 15 computed technical indicators (RSI, MACD, Bollinger Bands, SMA, EMA, ADX, Stochastic, OBV, ATR, Ichimoku, plus 5 more) per ticker
  5. User can verify that every stored data point has an associated availability timestamp for point-in-time integrity

**Plans**: 6 plans

Plans:

- [x] 01-01-PLAN.md — Project scaffold, Docker Compose, config loading, logging
- [x] 01-02-PLAN.md — SQLAlchemy models, async engine, Alembic migration, test container fixture
- [x] 01-03-PLAN.md — DataSource Protocol, yfinance adapter, repository, CLI ingest command, ingestion pipeline
- [x] 01-04-PLAN.md — Gap detection via exchange_calendars with inline marker insertion
- [x] 01-05-PLAN.md — TA-Lib indicator computation (15 indicators) wired into ingestion pipeline
- [x] 01-06-PLAN.md — Quality report CLI command showing coverage stats and gap details

### Phase 2: Orchestration Foundation

**Goal**: Users can execute coordinated multi-agent prediction cycles with a LangGraph-based state machine, shared blackboard communication, and configurable model routing.
**Mode**: mvp
**Depends on**: Phase 1
**Requirements**: ORCH-01, ORCH-02, ORCH-03, ORCH-04, ORCH-05, ORCH-06, ORCH-07
**Success Criteria** (what must be TRUE):

  1. User can trigger a prediction cycle that progresses through defined phases: data ingestion, parallel agent analysis, ensemble, risk check, and output
  2. User can observe multiple independent analyst agents running in parallel within a single prediction cycle
  3. User can inspect the shared PredictionBlackboard state containing agent reports, debate history, ensemble results, and risk assessment
  4. User can add a new agent type by extending an abstract Agent base class without modifying orchestration code
  5. User can retrieve persisted prediction cycle state (complete blackboard contents, agent reports, final prediction) from the database for audit

**Plans**: 5 plans

Plans:

- [x] 02-01-PLAN.md — End-to-end prediction cycle backbone (CLI + graph + blackboard)
- [x] 02-02-PLAN.md — Dynamic agent fan-out (registry + Send API)
- [x] 02-03-PLAN.md — Configurable model router (ModelRoutingSettings + ModelRouter)
- [x] 02-04-PLAN.md — Cycle persistence (ORCH-07 audit trail to TimescaleDB)
- [x] 02-05-PLAN.md — Security hardening (ticker validation + schema constraints)

### Phase 3: Technical Analysis Agent

**Goal**: As a user, I want to receive deterministic technical analysis signals for any configured ticker, so that I can see bullish/bearish/neutral direction and confidence derived from pre-computed indicators with no LLM dependency.
**Mode**: mvp
**Depends on**: Phase 2
**Requirements**: TECH-01, TECH-02, TECH-03
**Success Criteria** (what must be TRUE):

  1. User can request technical analysis for any configured ticker and receive computed values for 15+ indicators (RSI, MACD, Bollinger Bands, SMA, EMA, ADX, Stochastic, OBV, ATR, Ichimoku, plus 5 more)
  2. User receives a structured report with signal direction (bullish/bearish/neutral), confidence score (0.0-1.0), and supporting indicator values
  3. User can verify that zero LLM calls are made during technical analysis — all computation uses deterministic libraries (TA-Lib or pandas-ta)

**Plans**: 4 plans

Plans:

- [x] 03-01-PLAN.md — Agent backbone and registration with Wave 0 tests
- [x] 03-02-PLAN.md — 25-indicator threshold voting and confidence scoring
- [x] 03-03-PLAN.md — Tie resolution, missing-data fallback, and orchestration integration
- [x] 03-04-PLAN.md — Fix CLI entry point agent registration gap

### Phase 4: Sentiment Analysis Agent

**Goal**: Users receive structured sentiment signals from financial news with FinBERT classification and retrievable source attribution.
**Mode**: mvp
**Depends on**: Phase 2
**Requirements**: SENT-01, SENT-02, SENT-03, SENT-04
**Success Criteria** (what must be TRUE):

  1. User can request sentiment analysis for any configured ticker and receive analysis of relevant financial news articles from at least one news API
  2. User receives a structured report with aggregate sentiment score, top headlines, article count, and confidence level
  3. User can verify that sentiment classification uses FinBERT as the primary model
  4. User can retrieve the source URL for any numerical claim or quotation in the sentiment output

**Plans**: 6 plans
Plans:
**Wave 1**

- [x] 04-01-PLAN.md — NewsAPI client and Article model

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 04-02-PLAN.md — Sentiment analyst skeleton and registration

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 04-03-PLAN.md — FinBERT local classifier and dependencies

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 04-04-PLAN.md — Source attribution and reasoning format

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 04-05-PLAN.md — LLM fallback for low-confidence articles

**Wave 6** *(blocked on Wave 5 completion)*

- [x] 04-06-PLAN.md — Environment docs and full-cycle integration test

### Phase 5: Ensemble Engine

**Goal**: Users receive a consolidated prediction combining all agent analyses via correlation-penalized weighted voting with full audit trail.
**Mode**: mvp
**Depends on**: Phase 3, Phase 4
**Requirements**: ENSM-01, ENSM-02, ENSM-03, ENSM-04, ENSM-05
**Success Criteria** (what must be TRUE):

  1. User receives a single ensemble prediction combining technical and sentiment agent outputs via weighted voting
  2. User receives an ordinal recommendation (Strong Sell, Sell, Neutral, Buy, Strong Buy) with a confidence score (0-100)
  3. User can inspect a prediction audit trail showing each agent's contribution, reasoning summary, and final synthesis
  4. User can verify that ensemble weights are optimized on a time period completely separate from individual agent parameter tuning (triple hold-out)

**Plans**: 4 plans

Plans:
**Wave 0**

- [x] 05-01-PLAN.md — Test infrastructure, conftest fixtures, EnsembleResult model update (weights, weight_source)

**Wave 1** *(parallel: 05-02 + 05-04)*

- [x] 05-02-PLAN.md — Pure functions for weighted voting, correlation penalty, recommendation mapping, audit trail builder
- [x] 05-04-PLAN.md — Weight optimizer utility with grid search and triple hold-out (ENSM-05)

**Wave 2**

- [x] 05-03-PLAN.md — ensemble_node wiring with sync→async bridge, error handling, integration tests

### Phase 6: Backtesting Framework

**Goal**: Users can rigorously validate prediction accuracy against historical data with point-in-time enforcement, CPCV, survivorship-bias-free data, and integrated risk assessment.
**Mode**: mvp
**Depends on**: Phase 5
**Requirements**: BACK-01, BACK-02, BACK-03, BACK-04, BACK-05, BACK-06
**Success Criteria** (what must be TRUE):

  1. User can run walk-forward backtest analysis with Combinatorial Purged Cross-Validation that prevents information leakage
  2. User can verify that no future information is available to any prediction at any point in the backtest (point-in-time data enforcement)
  3. User receives standard performance metrics: Sharpe ratio, maximum drawdown, Calmar ratio, win rate, and profit factor
  4. User can run backtests on survivorship-bias-free historical data including delisted securities
  5. User receives risk assessment (volatility, Value-at-Risk, position sizing recommendations) alongside each prediction

**Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Core CLI | 6/6 | Complete | 2026-06-13 |
| 2. Orchestration Foundation | 5/5 | Complete | ✓ |
| 3. Technical Analysis Agent | 4/4 | Complete   | 2026-06-14 |
| 4. Sentiment Analysis Agent | 6/6 | Complete    | 2026-06-16 |
| 5. Ensemble Engine | 4/4 | Complete    | 2026-06-17 |
| 6. Backtesting Framework | 0/0 | Not started | - |
