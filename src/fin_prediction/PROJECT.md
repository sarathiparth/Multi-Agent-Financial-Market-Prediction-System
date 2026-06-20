# Multi-Agent Financial Market Prediction System

## What This Is

A multi-agent AI system that analyzes financial markets and generates predictions by coordinating specialized agents. Each agent handles a distinct aspect of market analysis (technical, fundamental, sentiment, macroeconomic) and they collaborate to produce ensemble predictions.

## Core Value

Generate actionable, well-reasoned financial market predictions by combining diverse analytical perspectives through coordinated AI agents.

## Requirements

### Validated

- ✓ Data pipeline — ingest, normalize, and store market data from multiple sources — Phase 1
- ✓ Multi-agent orchestration framework — agents can communicate, share context, and coordinate — Phase 2
- ✓ Technical analysis agent — analyzes price patterns, indicators, and chart formations — Phase 3
- ✓ Sentiment analysis agent — processes news, social media, and market sentiment signals — Phase 4
- ✓ Ensemble prediction engine — combines agent outputs into correlation-penalized weighted predictions with confidence scores and full audit trail — Phase 5

### Active

- [ ] Fundamental analysis agent — evaluates company financials, earnings, and valuation metrics
- [ ] Macroeconomic agent — analyzes interest rates, inflation, GDP, and macro indicators
- [ ] Backtesting framework — evaluate prediction accuracy against historical data

### Out of Scope

- Real-time trading execution — prediction only, no automated trading
- Portfolio management — asset allocation and rebalancing are separate concerns
- Retail brokerage integration — focus on prediction quality, not order placement

## Context

Financial market prediction is inherently complex and noisy. A multi-agent approach allows decomposition of the problem into specialized sub-domains, with each agent focusing on what it does best. Ensemble methods can reduce individual model bias and improve prediction robustness. The system is designed for research and analysis, not direct trading.

## Constraints

- **Data Quality**: Predictions are only as good as input data — data pipeline must handle missing, delayed, or erroneous data gracefully
- **Latency**: Analysis does not require real-time execution — batch processing at market-relevant intervals is acceptable
- **Extensibility**: New agent types should be addable without modifying core orchestration

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Multi-agent orchestration | Decomposition improves specialization and ensemble quality | Implemented — LangGraph state machine, blackboard, dynamic agent fan-out, model routing, and cycle persistence in Phase 2 |
| Agent specialization by domain | Each agent focused on one analytical dimension | Implemented — technical analyst (Phase 3) and sentiment analyst (Phase 4) registered and producing structured AgentReports |

---

*Last updated: 2026-06-16 after Phase 4 completion*
