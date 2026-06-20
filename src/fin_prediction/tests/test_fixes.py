"""Regression tests for the root-cause fixes in the prediction pipeline.

Covers:
  * technical analyst confidence no longer collapses to 0.0 on neutral/tie
  * disabled sentiment agent is excluded from ensemble weighting
  * model provider validation fails fast
  * _get_actual_direction backward compatibility
  * --save flag triggers DB persistence
  * risk sizing caps prevent 100% allocation
  * backtest metrics use real strategy returns
  * async agent entry points do not emit RuntimeWarnings
"""

from __future__ import annotations

import warnings
from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from typer.testing import CliRunner

from fin_prediction.agents.sentiment_analyst import sentiment_analyst
from fin_prediction.agents.technical_analyst import (
    RSI_OVERBOUGHT,
    technical_analyst,
    _evaluate,
)
from fin_prediction.backtest.config import BacktestConfig
from fin_prediction.backtest.db_models import BacktestRunRow
from fin_prediction.backtest.metrics import max_drawdown, sharpe_ratio
from fin_prediction.backtest.models import CycleResult, compute_metrics
from fin_prediction.backtest.risk import compute_volatility_sizing
from fin_prediction.backtest.runner import _get_actual_direction, run_backtest
from fin_prediction.cli.app import app
from fin_prediction.data.models.indicators import IndicatorRow
from fin_prediction.data.storage.engine import get_sync_session
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.nodes.ensemble import _weighted_vote
from fin_prediction.orchestration.router import ModelConfig

runner = CliRunner()


# -----------------------------------------------------------------------------
# Confidence bug — technical analyst
# -----------------------------------------------------------------------------


def _build_neutral_plurality_row(close: float = 150.0) -> IndicatorRow:
    """Build an IndicatorRow where bearish votes narrowly win.

    After Phase 4.1 (ADX directional, Kijun directional), the vote tally is:
    8 bullish, 9 bearish, 8 neutral (out of 25).  ADX=30 with price < SMA20
    now votes bearish, and Kijun with price <= Kijun votes bearish.
    """
    return IndicatorRow(
        date=date(2020, 9, 15),
        ticker="AAPL",
        rsi=50.0,  # neutral
        macd=-1.0,  # bearish
        macd_signal=-1.0,  # bearish
        macd_hist=0.2,  # bullish
        roc=-1.0,  # bearish
        cci=-115.0,  # bullish (oversold)
        williams_r=-94.0,  # bullish (oversold)
        sma_20=152.0,  # bearish (price below)
        ema_20=152.0,  # bearish
        adx=30.0,  # bearish (trending, price < SMA20)  [Phase 4.1]
        bb_upper=155.0,  # neutral
        bb_middle=148.0,  # bullish
        bb_lower=145.0,  # neutral
        atr=1.0,  # neutral
        keltner_upper=155.0,  # neutral
        keltner_lower=145.0,  # neutral
        obv=1_000_000.0,  # neutral (obv_sma_20 not passed)
        vwap=152.0,  # bearish
        stoch_k=4.0,  # bullish
        stoch_d=7.0,  # bullish
        ichimoku_tenkan=148.0,  # bearish (below kijun)
        ichimoku_kijun=150.0,  # bearish (price <= kijun)  [Phase 4.1]
        ichimoku_senkou_a=148.0,  # bullish
        ichimoku_senkou_b=148.0,  # bullish
        ichimoku_chikou=150.0,  # neutral
    )


def test_technical_neutral_plurality_confidence_nonzero():
    """After Phase 4.1, bearish wins plurality; confidence must not be 0.0."""
    row = _build_neutral_plurality_row()
    direction, confidence, _ = _evaluate(row, 150.0, "AAPL")
    assert direction == "bearish"
    assert confidence == pytest.approx(9 / 25, abs=1e-9)
    assert confidence > 0.0


def test_technical_tie_preserves_confidence():
    """After Phase 4.1, bearish wins plurality; confidence preserved.

    Kijun (close=150 <= kijun=150) now votes bearish instead of neutral,
    breaking the old 9/9/7 tie into 9 bullish, 10 bearish, 6 neutral.
    """
    row = IndicatorRow(
        date=date(2020, 9, 15),
        ticker="AAPL",
        rsi=RSI_OVERBOUGHT + 1.0,  # bearish
        macd=1.0,  # bullish
        macd_signal=1.0,  # bullish
        macd_hist=-0.5,  # bearish
        roc=1.0,  # bullish
        cci=120.0,  # bearish
        williams_r=-10.0,  # bearish
        sma_20=148.0,  # bullish (close above)
        ema_20=148.0,  # bullish
        adx=10.0,  # neutral
        bb_upper=148.0,  # bearish (close above upper)
        bb_middle=148.0,  # bullish (close above middle)
        bb_lower=145.0,  # neutral (close above lower)
        atr=1.0,  # neutral
        keltner_upper=155.0,  # neutral (close below upper)
        keltner_lower=152.0,  # bullish (close below lower)
        obv=1_000_000.0,  # neutral (obv_sma_20 not passed)
        vwap=152.0,  # bearish (close below)
        stoch_k=10.0,  # bullish (oversold)
        stoch_d=90.0,  # bearish (overbought)
        ichimoku_tenkan=148.0,  # bearish (below kijun)
        ichimoku_kijun=150.0,  # bearish (price <= kijun)  [Phase 4.1]
        ichimoku_senkou_a=148.0,  # bullish (close above)
        ichimoku_senkou_b=152.0,  # bearish (close below)
        ichimoku_chikou=150.0,  # neutral
    )
    direction, confidence, _ = _evaluate(row, 150.0, "AAPL")
    assert direction == "bearish"  # bearish plurality (10/25)
    assert confidence == pytest.approx(10 / 25, abs=1e-9)


# -----------------------------------------------------------------------------
# Disabled-agent handling
# -----------------------------------------------------------------------------


def test_ensemble_excludes_disabled_and_renormalizes():
    """A disabled sentiment agent must not dilute the technical analyst vote."""
    reports = [
        AgentReport(
            agent_id="sentiment_analyst",
            direction="neutral",
            confidence=0.0,
            reasoning="FINNHUB_API_KEY not set",
            disabled=True,
        ),
        AgentReport(
            agent_id="technical_analyst",
            direction="bullish",
            confidence=0.44,
            reasoning="bullish",
        ),
    ]
    weights = {"sentiment_analyst": 0.5, "technical_analyst": 0.5}
    direction, avg_conf = _weighted_vote(reports, weights)
    assert direction == "bullish"
    assert avg_conf == pytest.approx(0.44, abs=1e-9)


def test_ensemble_zero_confidence_neutral_is_no_signal():
    """A neutral report with exactly 0.0 confidence is treated as no signal."""
    reports = [
        AgentReport(
            agent_id="sentiment_analyst",
            direction="neutral",
            confidence=0.0,
            reasoning="no articles",
        ),
        AgentReport(
            agent_id="technical_analyst",
            direction="bearish",
            confidence=0.6,
            reasoning="bearish",
        ),
    ]
    direction, avg_conf = _weighted_vote(reports, {"sentiment_analyst": 0.5, "technical_analyst": 0.5})
    assert direction == "bearish"
    assert avg_conf == pytest.approx(0.6, abs=1e-9)


def test_ensemble_all_disabled_returns_neutral():
    """If every agent is disabled, the ensemble returns neutral with 0 confidence."""
    reports = [
        AgentReport(
            agent_id="sentiment_analyst",
            direction="neutral",
            confidence=0.0,
            reasoning="missing key",
            disabled=True,
        ),
    ]
    direction, avg_conf = _weighted_vote(reports, {"sentiment_analyst": 1.0})
    assert direction == "neutral"
    assert avg_conf == 0.0


# -----------------------------------------------------------------------------
# Model provider validation
# -----------------------------------------------------------------------------


def test_model_config_rejects_invalid_provider():
    """An unknown provider must fail fast at configuration time."""
    with pytest.raises(ValidationError):
        ModelConfig(fast_model="nonexistent:fake-model")


def test_model_config_accepts_known_provider():
    """Known providers in provider:model format are accepted."""
    cfg = ModelConfig(fast_model="openai:gpt-4", reasoning_model="ollama:llama3")
    assert cfg.fast_model == "openai:gpt-4"


def test_model_config_requires_provider_prefix():
    """A model string without a provider prefix is rejected."""
    with pytest.raises(ValidationError):
        ModelConfig(fast_model="gpt-4")


# -----------------------------------------------------------------------------
# _get_actual_direction backward compatibility
# -----------------------------------------------------------------------------


def test_get_actual_direction_without_as_of_date(settings):
    """Calling _get_actual_direction without as_of_date uses the latest date."""
    direction, ret = _get_actual_direction(settings, "AAPL")
    assert direction in ("bullish", "bearish", "neutral", "unknown")
    assert isinstance(ret, float)


# -----------------------------------------------------------------------------
# Backtest --save persistence
# -----------------------------------------------------------------------------


class TestPersistFlag:
    """Regression for the --save flag not being honored by the runner."""

    def test_save_triggers_persistence(self, settings, ticker, start_date, end_date):
        config = BacktestConfig(quick=True, n_groups=2, purge=1, embargo=1, save=True)
        result = run_backtest(ticker, start_date, end_date, config)
        assert result.total_cycles > 0

        with get_sync_session(settings) as session:
            count = session.execute(
                select(func.count(BacktestRunRow.id)).where(
                    BacktestRunRow.ticker == ticker,
                    BacktestRunRow.start_date == start_date,
                    BacktestRunRow.end_date == end_date,
                    BacktestRunRow.config_json["quick"].as_boolean() == True,  # noqa: E712
                )
            ).scalar()
        assert count >= 1


# -----------------------------------------------------------------------------
# Risk management
# -----------------------------------------------------------------------------


def test_volatility_sizing_default_cap():
    """Default sizing must not allocate more than 10% of portfolio."""
    size = compute_volatility_sizing(0.20)
    assert 0.0 < size <= 0.10


def test_volatility_sizing_zero_volatility():
    """Zero/negative volatility returns zero position."""
    assert compute_volatility_sizing(0.0) == 0.0
    assert compute_volatility_sizing(-0.1) == 0.0


# -----------------------------------------------------------------------------
# Backtest metrics use real strategy returns
# -----------------------------------------------------------------------------


def test_compute_metrics_uses_strategy_returns():
    """Metrics must be computed from strategy_return, not binary +/-1."""
    cycles = [
        CycleResult(
            test_date=date(2020, 9, 8),
            predicted_direction="bullish",
            confidence_score=50.0,
            actual_direction="bullish",
            was_correct=True,
            strategy_return=0.001,
            position_size_pct=0.10,
            actual_return=0.01,
        ),
        CycleResult(
            test_date=date(2020, 9, 9),
            predicted_direction="bullish",
            confidence_score=50.0,
            actual_direction="bearish",
            was_correct=False,
            strategy_return=-0.001,
            position_size_pct=0.10,
            actual_return=-0.01,
        ),
    ]
    metrics = compute_metrics(cycles)
    # With tiny +/-0.1% returns, Sharpe should be near 0, not -6.
    assert abs(metrics["sharpe_ratio"]) < 1.0
    assert metrics["max_drawdown"] > -0.01


def test_backtest_produces_strategy_returns(backtest_config, ticker, start_date, end_date):
    """Cycle results must carry position size and strategy return."""
    result = run_backtest(ticker, start_date, end_date, backtest_config)
    assert result.total_cycles > 0
    for fold in result.fold_results:
        for cr in fold.cycle_results:
            assert 0.0 <= cr.position_size_pct <= 1.0
            assert cr.strategy_return == cr.position_size_pct * {
                "bullish": 1.0,
                "bearish": -1.0,
                "neutral": 0.0,
            }.get(cr.predicted_direction, 0.0) * cr.actual_return


# -----------------------------------------------------------------------------
# Async entry points
# -----------------------------------------------------------------------------


def test_technical_analyst_sync_entry_no_runtime_warning():
    """Calling the sync entry point from a sync context must not warn."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        report = technical_analyst("AAPL")
    assert report.agent_id == "technical_analyst"
    assert report.direction in ("bullish", "bearish", "neutral")


def test_sentiment_analyst_sync_entry_no_runtime_warning():
    """Calling the sentiment entry point from a sync context must not warn."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        report = sentiment_analyst("AAPL")
    assert report.agent_id == "sentiment_analyst"
    assert report.disabled is True

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        report_dt = sentiment_analyst("AAPL", as_of_date=date(2020, 9, 15))
    assert report_dt.agent_id == "sentiment_analyst"
    assert report_dt.disabled is True


# -----------------------------------------------------------------------------
# CLI sanity checks
# -----------------------------------------------------------------------------


def test_cli_predict_outputs_non_zero_confidence():
    """The predict CLI must emit non-zero confidence when a signal exists."""
    result = runner.invoke(app, ["predict", "AAPL", "--db-path", ":memory:"])
    assert result.exit_code == 0
    assert '"confidence_score": 0.0' not in result.stdout
    assert '"disabled": true' in result.stdout
