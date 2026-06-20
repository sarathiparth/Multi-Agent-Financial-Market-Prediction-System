import numpy as np
import pandas as pd
import pytest
from datetime import date
from types import SimpleNamespace


np.random.seed(42)


@pytest.fixture
def sample_trading_dates():
    return list(
        pd.bdate_range(
            start="2021-01-04",
            end="2021-12-31",
        )
    )


@pytest.fixture
def sample_close_prices(sample_trading_dates):
    prices = np.cumprod(1 + np.random.normal(0, 0.015, len(sample_trading_dates))) * 150.0
    return prices


@pytest.fixture
def sample_daily_returns(sample_close_prices):
    return np.diff(np.log(sample_close_prices))


@pytest.fixture
def sample_indicator_df(sample_trading_dates, sample_close_prices):
    n = len(sample_trading_dates)
    return pd.DataFrame(
        {
            "close": sample_close_prices,
            "volume": np.random.uniform(1e6, 5e6, n),
            "rsi_14": np.random.uniform(30, 70, n),
            "macd": np.random.uniform(-2, 2, n),
            "bb_upper": sample_close_prices * 1.02,
            "bb_lower": sample_close_prices * 0.98,
            "sma_20": pd.Series(sample_close_prices).rolling(20).mean().values,
            "sma_50": pd.Series(sample_close_prices).rolling(50).mean().values,
        },
        index=pd.DatetimeIndex(sample_trading_dates),
    )


@pytest.fixture
def sample_cycle_result():
    return SimpleNamespace(
        test_date=date(2021, 6, 15),
        predicted_direction="bullish",
        confidence_score=0.75,
        actual_direction="bullish",
        was_correct=True,
        volatility=0.25,
        value_at_risk=0.035,
        actual_return=0.012,
    )


@pytest.fixture
def sample_fold_result(sample_cycle_result):
    return SimpleNamespace(
        fold_index=0,
        metrics={
            "sharpe_ratio": 1.25,
            "max_drawdown": -0.15,
            "calmar_ratio": 0.85,
            "win_rate": 0.6,
            "profit_factor": 1.8,
        },
        cycle_results=[sample_cycle_result] * 5,
    )


@pytest.fixture
def sample_backtest_result(sample_fold_result):
    return SimpleNamespace(
        ticker="AAPL",
        start_date=date(2021, 1, 4),
        end_date=date(2021, 6, 30),
        config={"quick": True, "purge": 20, "embargo": 20},
        calibration={
            "per_bin": [
                {"bin": "0-10", "count": 5, "confidence": 0.05, "accuracy": 0.0, "error": 0.05},
                {"bin": "90-100", "count": 10, "confidence": 0.95, "accuracy": 0.90, "error": 0.05},
            ],
            "ece": 0.05,
            "total_predictions": 15,
        },
        summary={
            "sharpe_ratio": 1.25,
            "max_drawdown": -0.15,
            "calmar_ratio": 0.85,
            "win_rate": 0.6,
            "profit_factor": 1.8,
        },
        fold_results=[sample_fold_result] * 2,
    )
