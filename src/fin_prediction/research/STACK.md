# Stack Research

**Domain:** Multi-Agent Financial Market Prediction System
**Researched:** 2026-06-13
**Confidence:** HIGH

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| **Python** | 3.11+ | Runtime language | De facto standard for financial ML and data science. All LLM agent frameworks, time-series libraries, and backtesting engines are Python-native. 3.10 minimum required by LangGraph and neuralforecast; 3.11+ gives performance improvements and better error messages. |
| **LangGraph** | 1.2.x | Multi-agent orchestration framework | Graph-based state machine architecture gives explicit control over agent execution order, state management, and branching — critical for coordinating specialized financial analysis agents (technical, fundamental, sentiment, macro). Used in production by Klarna, Lyft, Coinbase for complex agent workflows. Ships with typed state schemas, checkpointing/persistence, human-in-the-loop, and LangSmith observability. 59M monthly PyPI downloads proves ecosystem dominance. |
| **Nixtla StatsForecast** | 2.0.x | Statistical time-series models | Fastest Python implementation of AutoARIMA, AutoETS, AutoCES, Theta, MSTL — 20x faster than pmdarima, 500x faster than Prophet. Numba-compiled for performance. Essential for baseline/benchmark models that every financial prediction system needs. |
| **Nixtla NeuralForecast** | 3.1.x | Deep learning time-series | State-of-the-art neural forecasting models: NBEATS, NHITS, TFT, PatchTST, LSTM, TimesNet, iTransformer. Unified sklearn-like API. Supports probabilistic forecasting, exogenous variables, and automatic hyperparameter tuning. Covers the deep-learning paradigm for when statistical models plateau. |
| **Nixtla MLForecast** | Latest | Gradient boosting for TS | Wraps LightGBM/XGBoost/CatBoost for time-series forecasting with proper feature engineering (lags, rolling windows, calendar features). The bridge between classical ML and time series — LightGBM consistently wins financial forecasting competitions. |
| **Pandas** | 2.x | Data manipulation | Uncontested standard for time-series data wrangling in Python. Every market data source outputs to DataFrames. Required by every library in this stack. |
| **NumPy** | 2.x | Numerical computing | Foundation for all array operations in Python financial computing. Required dependency of every ML and data processing library. |
| **TA-Lib** | 0.6.9 (Python), 0.6.4 (C core) | Technical indicators | Industry standard for 158+ technical indicators (RSI, MACD, Bollinger Bands, Ichimoku, etc.). C-optimized for speed. Used by the Technical Analysis agent. |
| **FinBERT (ProsusAI)** | transformers 4.x | Financial sentiment analysis | BERT fine-tuned on financial corpus. 88.9% accuracy on Financial PhraseBank vs 54.3% for VADER. Purpose-built for financial text sentiment. Used by the Sentiment Analysis agent. |
| **LightGBM** | 4.x | Gradient boosting machine | Best-in-class for tabular financial data. Leaf-wise tree growth captures complex nonlinear patterns in market data faster than XGBoost. Used within MLForecast and as standalone for feature-based predictions. |
| **scikit-learn** | 1.6.x | ML toolkit | Required for ensemble meta-model stacking, train/test splitting, cross-validation, and standard ML metrics. The meta-learner layer in the ensemble prediction engine. |
| **NautilusTrader** | Latest | Backtesting engine | Rust-core event-driven backtesting for production-grade simulation. Trade-level accuracy with partial fills, slippage models, cross-asset correlation. Same code path for backtest and live. 10-20x faster than Backtrader. Best-in-class 2026 recommendation. |
| **PostgreSQL** | 16+ | Historical data storage | Handles time-series market data with native partitioning and TimescaleDB extension. ACID compliance for data integrity. Better than SQLite for multi-user or larger datasets. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| **yfinance** | 0.2.x | Free market data from Yahoo Finance | Initial prototyping, research, and development. Gets you running in minutes with stock/crypto data. Not suitable for production (rate-limited, no SLA). |
| **Alpaca-py** | Latest | Brokerage-grade market data API | Production data ingestion — historical and real-time OHLCV, trades, quotes for stocks and crypto. Free tier available, paid for higher limits. |
| **Pydantic AI** | 1.x | Type-safe LLM agent tooling | Optional alternative agent framework with dependency injection and stronger type safety. Good for simpler agent workflows within this system. |
| **pandas-ta** | Latest | Technical indicators (Python-native) | When TA-Lib installation is problematic (Windows without C compiler). Slower but Python-native alternative with 130+ indicators. |
| **VADER** | Latest | Rule-based sentiment | Lightweight sentiment fallback for when GPU/transformer inference is too costly. Only 54% accuracy on financial text — use FinBERT for quality. |
| **newspaper3k** | Latest | Article scraping | Extract financial news article text from URLs for sentiment analysis pipeline. |
| **SQLAlchemy** | 2.x | Database ORM | Database abstraction layer for storing market data, predictions, agent outputs. Required for PostgreSQL integration. |
| **pytest** | 8.x | Testing framework | Backtesting validation, agent unit tests, regression testing of prediction accuracy. |
| **Ray** | Latest | Distributed computing | Parallel training of multiple forecasting models across the ensemble. Optional — useful when scaling to many securities. |
| **Logfire / LangSmith** | Latest | Observability | Trace agent decisions, LLM calls, and prediction pipeline. Critical for debugging why the system made a particular forecast. |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| **uv / pip** | Package management | `uv` for fast, reliable Python dependency resolution (10-100x faster than pip) |
| **Jupyter Lab** | Interactive research | Standard for financial data exploration, model prototyping, and backtest analysis |
| **Poetry** | Dependency management | Reproducible builds with lock files — critical for a system with many interdependent ML libraries |
| **Git LFS** | Large data versioning | Market datasets can be large; LFS prevents bloating the repo |
| **Docker** | Environment consistency | Ensures TA-Lib C library and ML dependencies are reproducible across machines |

## Installation

```bash
# Core environment
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows

# Multi-agent orchestration
pip install "langgraph>=1.2.0" "langchain-core>=0.3" "langchain-openai>=0.2"

# Time-series forecasting ecosystem (Nixtla)
pip install "statsforecast>=2.0" "neuralforecast>=3.1" "mlforecast>=0.14"

# Technical analysis
pip install "TA-Lib>=0.6.9"  # Requires C library on Windows — see notes below

# Machine learning / ensemble
pip install "lightgbm>=4.0" "scikit-learn>=1.6" "xgboost>=2.0"

# Sentiment analysis
pip install "torch>=2.0" "transformers>=4.30" "finbert-utils" "newspaper3k"

# Data processing
pip install "pandas>=2.0" "numpy>=2.0" "sqlalchemy>=2.0" "psycopg2-binary>=2.9"

# Market data
pip install "yfinance>=0.2" "alpaca-py>=0.30"

# Backtesting
pip install "nautilus-trader>=1.0"

# Development
pip install "pytest>=8.0" "jupyter>=1.0" "logfire"
```

### Windows TA-Lib Installation

TA-Lib requires the C library installed first. On Windows, this is a known pain point:

```powershell
# Option 1: Pre-built MSI installer
# Download from https://github.com/ta-lib/ta-lib/releases/download/v0.6.4/ta-lib-0.6.4-windows-x86_64.msi
# Run the MSI, then:
pip install TA-Lib

# Option 2: Use unofficial wheels (if above fails)
pip install https://github.com/cgohlke/talib-build/releases/download/v0.6.9/TA_Lib-0.6.9-cp311-cp311-win_amd64.whl

# Option 3: Pure Python alternative (no C library needed)
pip install pandas-ta
```

## Version Compatibility

| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| **langgraph 1.2.x** | Python >= 3.10 | Requires pydantic >= 2.x |
| **neuralforecast 3.1.x** | Python >= 3.10, torch >= 2.0 | Dropped Python 3.9 support |
| **statsforecast 2.0.x** | Python >= 3.9, numpy 2.x | Uses numba for JIT compilation |
| **TA-Lib 0.6.9** | Python 3.9-3.13, numpy 2.x | Windows wheels available for 0.6.x |
| **lightgbm 4.x** | Python >= 3.8 | No known conflicts with any listed package |
| **FinBERT (transformers)** | torch >= 1.6 | Available on HuggingFace hub; no version conflicts |

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| **LangGraph** | **CrewAI** (1.14.x) | Use CrewAI when rapid prototyping with role-based agents is priority over execution control. CrewAI is excellent for getting a multi-agent demo running in hours. LangGraph is better for production-grade financial systems where state management and error recovery matter. |
| **LangGraph** | **Pydantic AI** (1.x) | Use Pydantic AI when type safety and dependency injection are the highest priority, or when integrating with FastAPI apps. LangGraph wins for complex multi-agent workflows. Both can coexist — use Pydantic AI for individual agent tool definitions within a LangGraph orchestrated system. |
| **LangGraph** | **AutoGen/AG2** | Use AG2 when research exploration and conversational agent patterns are the focus. AutoGen's conversational multi-agent pattern is less suitable for the structured "each agent analyzes a domain" architecture this project needs. |
| **Nixtla StatsForecast** | **statsmodels** | Use statsmodels when educational exploration of statistical model internals is needed. StatsForecast is 4x faster and production-ready. |
| **Nixtla NeuralForecast** | **GluonTS** (Amazon) | Use GluonTS when probabilistic forecasting with deep learning is the sole concern and you're already on AWS. NeuralForecast is more actively maintained (45M+ downloads) and has a friendlier API. |
| **NautilusTrader** | **VectorBT** | Use VectorBT for rapid research iteration — it's 167x faster for parameter sweeps. Use NautilusTrader for realistic event-driven backtesting that translates to live trading. The optimal workflow: VectorBT for discovery, NautilusTrader for validation. |
| **NautilusTrader** | **Backtrader** | Do NOT use Backtrader for new projects in 2026. It hasn't been meaningfully updated since 2020, lacks type hints, and live trading is community forks of varying quality. |
| **PostgreSQL** | **SQLite** | Use SQLite for single-user development. Use PostgreSQL when the system needs to support multiple users/agents querying historical data concurrently. |
| **yfinance + Alpaca** | **Polygon.io** | Use Polygon.io when you need SEC filings, options chains, and deeper historical data beyond 5 years. Alpaca covers the 80% case. |
| **FinBERT** | **OpenAI GPT-4/GPT-5** | Use GPT-4/5 for sentiment when you need nuanced understanding of complex financial narratives (e.g., earnings call transcripts). Use FinBERT for throughput — it's cheaper, faster, and purpose-built for financial text classification. |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| **Backtrader** | Unmaintained since 2020, no type hints, community forks for live trading are unreliable. In 2026 it's legacy technology. | NautilusTrader (event-driven) or VectorBT (vectorized research) |
| **Prophet (Meta)** | Abandoned by Meta. 500x slower than StatsForecast's AutoARIMA, no native Python improvement in years. Not suitable for 2026 production systems. | StatsForecast's AutoARIMA or AutoETS |
| **Zipline** (original) | Quantopian shut down. Zipline-Reloaded continues but development pace lags. Limited to research-only use case. | NautilusTrader or VectorBT |
| **VADER for primary sentiment** | Only 54.3% accuracy on financial text. Misclassifies 70% of negative financial headlines. Fine for social media, not for financial analysis. | FinBERT (88.9% accuracy) |
| **Pinecone / external vector DB for agent memory** | Adds operational complexity and latency for what LangGraph's built-in checkpointing and SQLite/PostgreSQL can handle. Unnecessary early-stage overhead. | LangGraph's built-in checkpointer + PostgreSQL |
| **Kafka for agent communication** | Massively over-engineered for a batch-analysis system where agents run sequentially/conditionally. Agents communicate via shared state, not message queues. | LangGraph shared state |
| **TensorFlow** | PyTorch has won the DL framework war for research and most production systems. TF is harder to debug, has worse Pythonic API, and fewer financial domain models ship with TF. | PyTorch |
| **pmdarima** | 20x slower than StatsForecast's AutoARIMA. No longer necessary given StatsForecast's dominance. | StatsForecast's AutoARIMA |
| **Redis for prediction cache** | Premature optimization. The system produces batch predictions at market intervals — there's no sub-second latency requirement. | PostgreSQL or in-memory dict for simple cases |

## Stack Patterns by Variant

**If deploying to cloud (AWS/GCP/Azure):**
- Use **Managed PostgreSQL** (RDS, Cloud SQL, Azure DB) instead of self-hosted
- Use **S3/GCS** for raw market data storage
- Consider **Ray on EC2/Batch** for distributed ensemble training
- Use **Docker + ECS/GKE/ACI** for deployment

**If running locally for research only:**
- Replace PostgreSQL with **SQLite** (simpler, zero-config)
- Replace Alpaca with **yfinance** for data
- Replace NautilusTrader with **VectorBT** for faster research iteration
- Use **Jupyter Lab** as the primary interface

**If focusing on crypto markets:**
- Add **CCXT** library for 100+ exchange data unification
- Consider **Freqtrade** as alternative backtesting if only crypto is needed
- Replace Alpaca with exchange-specific APIs (Binance, Coinbase)

**If Python-only tooling is preferred (avoiding Rust core):**
- Replace NautilusTrader with **VectorBT PRO** for event-driven backtesting
- Note: VectorBT PRO is paid and closed-source
- Or accept lower realism with pure-Python backtesting

## Sources

- **LangGraph PyPI**: pypi.org/project/langgraph — verified v1.2.4+ as of June 2026
- **CrewAI PyPI**: pypi.org/project/crewai — verified v1.14.7 as of June 2026
- **statsforecast PyPI**: pypi.org/project/statsforecast — verified v2.0.3
- **neuralforecast PyPI**: pypi.org/project/neuralforecast — verified v3.1.9
- **TA-Lib PyPI**: pypi.org/project/TA-Lib — verified v0.6.9
- **LangGraph vs CrewAI comparison**: agent.nexus/blog/langgraph-vs-crewai (Nov 2025) — HIGH confidence
- **Agent framework guide 2026**: softmaxdata.com/blog/definitive-guide-to-agentic-frameworks-in-2026 (Mar 2026) — HIGH confidence
- **Nixtla funding + TimeGPT**: pulse2.com/nixtla-16-million-raised (Feb 2026) — HIGH confidence
- **FinBERT accuracy benchmarks**: github.com/amitha-botla/Sentiment-Analysis — verified 88.9% vs 54.3% VADER
- **Backtesting landscape 2026**: python.financial/ (Mar 2026) — HIGH confidence
- **NautilusTrader vs Backtrader**: bullalert.ai/blog/best-python-backtest-engines-2026 (May 2026) — HIGH confidence
- **TA-Lib C library 0.6.4**: ta-lib.org/install — verified latest release
- **Pydantic AI vs LangGraph**: zenml.io/blog/pydantic-ai-vs-langgraph (Sep 2025) — MEDIUM confidence

---
*Stack research for: Multi-Agent Financial Market Prediction System*
*Researched: 2026-06-13*
