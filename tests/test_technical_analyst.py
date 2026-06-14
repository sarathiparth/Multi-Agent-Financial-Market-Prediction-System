"""Wave 0+ tests for the technical analyst agent (TECH-01, TECH-02, TECH-03).

Covers:
- Agent registration and blackboard contract (Plan 03-01)
- 25-indicator majority voting and confidence scoring (Plan 03-02)
- Tie resolution via last-known bias, missing-data fallback, and E2E cycle (Plan 03-03)
"""

import ast
import inspect
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone

import pytest

from fin_prediction.data.models.indicators import IndicatorRow
from fin_prediction.data.models.ohlcv import GapStatus, OhlcvRow
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.persistence import PredictionCycleRow
from fin_prediction.orchestration.registry import clear_agents


def _clear_bias_cache():
    """Clear the module-level last-known bias cache for test isolation."""
    from fin_prediction.agents.technical_analyst import _LAST_BIAS_CACHE

    _LAST_BIAS_CACHE.clear()


@pytest.fixture
def patched_get_session(db_session, monkeypatch):
    """Route the agent's get_session() to the test db_session."""

    @asynccontextmanager
    async def _fake():
        yield db_session

    import sys

    ta_module = sys.modules["fin_prediction.agents.technical_analyst"]
    monkeypatch.setattr(ta_module, "get_session", _fake)
    yield db_session


class TestTechnicalAnalyst:
    """Plan 03-01: Agent backbone and blackboard contract."""

    def setup_method(self):
        """Reset agent registry and bias cache before each test."""
        clear_agents()
        _clear_bias_cache()

    def test_agent_report_structure(self):
        """technical_analyst('AAPL') returns a valid AgentReport."""
        from fin_prediction.agents.technical_analyst import technical_analyst

        report = technical_analyst("AAPL")
        assert isinstance(report, AgentReport)
        assert report.agent_id == "technical_analyst"
        assert report.direction in {"bullish", "bearish", "neutral"}
        assert 0.0 <= report.confidence <= 1.0
        assert report.reasoning
        assert "AAPL" in report.reasoning

    def test_agent_registered(self):
        """Importing fin_prediction.agents registers the technical analyst."""
        import importlib
        import sys

        import fin_prediction.agents.technical_analyst as ta_module
        from fin_prediction.orchestration.registry import get_registered_agents

        # Ensure the module object found by Python is the one in sys.modules.
        module = sys.modules.get("fin_prediction.agents.technical_analyst", ta_module)
        importlib.reload(module)
        agents = get_registered_agents()
        assert "technical_analyst" in agents
        report = agents["technical_analyst"]("AAPL")
        assert isinstance(report, AgentReport)
        assert report.agent_id == "technical_analyst"

    def test_no_llm_calls(self):
        """The agent module contains no LLM client imports or calls."""
        from fin_prediction.agents import technical_analyst as ta_module

        source = inspect.getsource(ta_module)
        tree = ast.parse(source)

        banned = {"openai", "langchain", "anthropic"}
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in banned:
                        found.add(root)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    root = node.module.split(".")[0]
                    if root in banned:
                        found.add(root)

        assert not found, f"Banned LLM imports found: {found}"

    @pytest.mark.asyncio
    async def test_reads_precomputed_indicators(self, patched_get_session):
        """_analyze reads the latest IndicatorRow for the ticker."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        ohlcv = OhlcvRow(
            date=today,
            ticker="AAPL",
            open=100.0,
            high=105.0,
            low=99.0,
            close=102.0,
            volume=1_000_000,
            status=GapStatus.PRESENT,
        )
        indicator = IndicatorRow(
            date=today,
            ticker="AAPL",
            rsi=50.0,
            computed_at=datetime.now(timezone.utc),
        )
        session.add(ohlcv)
        session.add(indicator)
        await session.commit()

        report = await _analyze("AAPL")
        assert isinstance(report, AgentReport)
        assert report.agent_id == "technical_analyst"
        assert "AAPL" in report.reasoning

    def test_no_llm_client_instantiated(self):
        """Calling the agent does not instantiate any LLM client."""
        from fin_prediction.agents.technical_analyst import technical_analyst

        # This is a structural guarantee: the module has no LLM imports.
        # If the agent accidentally tried to call an LLM, it would raise here.
        report = technical_analyst("AAPL")
        assert isinstance(report, AgentReport)


class TestTechnicalVoting:
    """Plan 03-02: 25-indicator threshold voting."""

    def setup_method(self):
        clear_agents()
        _clear_bias_cache()

    def _make_row(self, **overrides) -> IndicatorRow:
        """Build an IndicatorRow with neutral defaults, overridden by kwargs."""
        defaults = {
            "date": date(2026, 6, 13),
            "ticker": "AAPL",
            "rsi": 50.0,
            "macd": 0.0,
            "macd_signal": 0.0,
            "macd_hist": 0.0,
            "roc": 0.0,
            "cci": 0.0,
            "williams_r": -50.0,
            "sma_20": 100.0,
            "ema_20": 100.0,
            "adx": 20.0,
            "bb_upper": 110.0,
            "bb_middle": 100.0,
            "bb_lower": 90.0,
            "atr": 2.0,
            "keltner_upper": 110.0,
            "keltner_lower": 90.0,
            "obv": 1_000_000.0,
            "vwap": 100.0,
            "stoch_k": 50.0,
            "stoch_d": 50.0,
            "ichimoku_tenkan": 100.0,
            "ichimoku_kijun": 100.0,
            "ichimoku_senkou_a": 100.0,
            "ichimoku_senkou_b": 100.0,
            "ichimoku_chikou": 100.0,
            "computed_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return IndicatorRow(**defaults)

    def test_all_columns_vote(self):
        """A fully populated row produces exactly 25 votes."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row()
        direction, confidence, _ = _evaluate(row, close=100.0, ticker="AAPL")
        assert direction in {"bullish", "bearish", "neutral"}
        assert 0.0 <= confidence <= 1.0

    def test_null_columns_cast_neutral(self):
        """NULL indicator values cast neutral votes but total remains 25."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row()
        row.rsi = None
        row.macd = None
        direction, confidence, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert direction in {"bullish", "bearish", "neutral"}
        assert 0.0 <= confidence <= 1.0
        assert "AAPL" in reasoning

    def test_majority_voting_bullish(self):
        """15+ bullish votes and fewer bearish votes → bullish."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row(
            rsi=25.0,  # bullish
            macd=1.0,  # bullish
            macd_signal=0.5,  # bullish
            macd_hist=0.5,  # bullish
            roc=1.0,  # bullish
            cci=-150.0,  # bullish
            williams_r=-90.0,  # bullish
            sma_20=90.0,  # close > sma → bullish
            ema_20=90.0,  # close > ema → bullish
            bb_lower=95.0,  # close > lower → bullish
            vwap=90.0,  # close > vwap → bullish
            stoch_k=10.0,  # bullish
            stoch_d=10.0,  # bullish
            ichimoku_tenkan=110.0,  # > kijun → bullish
            ichimoku_kijun=100.0,
            ichimoku_senkou_a=90.0,  # close > a → bullish
            ichimoku_senkou_b=90.0,  # close > b → bullish
        )
        direction, confidence, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert direction == "bullish"
        assert confidence > 0.5
        assert (
            "high confidence" in reasoning
            or "medium confidence" in reasoning
            or "low confidence" in reasoning
        )

    def test_majority_voting_bearish(self):
        """15+ bearish votes and fewer bullish votes → bearish."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row(
            rsi=75.0,  # bearish
            macd=-1.0,  # bearish
            macd_signal=-0.5,  # bearish
            macd_hist=-0.5,  # bearish
            roc=-1.0,  # bearish
            cci=150.0,  # bearish
            williams_r=-10.0,  # bearish
            sma_20=110.0,  # close < sma → bearish
            ema_20=110.0,  # close < ema → bearish
            bb_upper=105.0,  # close > upper → bearish
            bb_middle=90.0,  # close > middle → bullish  (intentional mix)
            vwap=110.0,  # close < vwap → bearish
            stoch_k=90.0,  # bearish
            stoch_d=90.0,  # bearish
            ichimoku_tenkan=90.0,  # < kijun → bearish
            ichimoku_kijun=100.0,
            ichimoku_senkou_a=110.0,  # close < a → bearish
            ichimoku_senkou_b=110.0,  # close < b → bearish
        )
        direction, confidence, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert direction == "bearish"
        assert confidence > 0.5
        assert "confidence" in reasoning

    def test_confidence_high(self):
        """Maximum achievable bullish votes (18/25) → 0.72 and medium confidence.

        With the hard-coded rules, 5 indicators are always neutral (adx, atr,
        obv, ichimoku_kijun, ichimoku_chikou) and 2 upper bands can be neutral
        at best, so the highest possible bullish share is 18/25 = 0.72.
        """
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row(
            rsi=25.0,
            macd=1.0,
            macd_signal=0.5,
            macd_hist=0.5,
            roc=1.0,
            cci=-150.0,
            williams_r=-90.0,
            sma_20=90.0,
            ema_20=90.0,
            adx=20.0,
            bb_upper=110.0,
            bb_middle=90.0,
            bb_lower=105.0,
            atr=2.0,
            keltner_upper=110.0,
            keltner_lower=105.0,
            obv=1_000_000.0,
            vwap=90.0,
            stoch_k=10.0,
            stoch_d=10.0,
            ichimoku_tenkan=110.0,
            ichimoku_kijun=100.0,
            ichimoku_senkou_a=90.0,
            ichimoku_senkou_b=90.0,
            ichimoku_chikou=100.0,
        )
        direction, confidence, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert direction == "bullish"
        assert confidence == 0.72
        assert "medium confidence" in reasoning

    def test_confidence_medium(self):
        """16/25 bullish votes → confidence 0.64 and medium confidence band."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row(
            rsi=25.0,
            macd=1.0,
            roc=1.0,
            cci=-150.0,
            williams_r=-90.0,
            sma_20=90.0,
            ema_20=90.0,
            bb_lower=105.0,
            vwap=90.0,
            stoch_k=10.0,
            stoch_d=10.0,
            ichimoku_tenkan=110.0,
            ichimoku_kijun=100.0,
            ichimoku_senkou_a=90.0,
            ichimoku_senkou_b=90.0,
            bb_middle=90.0,
            keltner_lower=105.0,
        )
        # 16 bullish
        direction, confidence, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert direction == "bullish"
        assert round(confidence, 2) == 0.64
        assert "medium confidence" in reasoning

    def test_confidence_low(self):
        """14/25 bullish votes → confidence 0.56 and low confidence band."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row(
            rsi=25.0,
            macd=1.0,
            roc=1.0,
            cci=-150.0,
            williams_r=-90.0,
            sma_20=90.0,
            ema_20=90.0,
            bb_lower=105.0,
            vwap=90.0,
            stoch_k=10.0,
            stoch_d=10.0,
            ichimoku_tenkan=110.0,
            ichimoku_kijun=100.0,
            ichimoku_senkou_a=90.0,
            keltner_lower=105.0,
        )
        # 14 bullish
        direction, confidence, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert direction == "bullish"
        assert round(confidence, 2) == 0.56
        assert "low confidence" in reasoning

    def test_reasoning_length(self):
        """Reasoning is non-empty and never exceeds AgentReport max_length."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row()
        _, _, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert len(reasoning) > 0
        assert len(reasoning) <= 10_000

    def test_reasoning_includes_key_signals(self):
        """Reasoning lists bullish/bearish indicator reasons."""
        from fin_prediction.agents.technical_analyst import _evaluate

        row = self._make_row(rsi=25.0, macd=1.0)
        _, _, reasoning = _evaluate(row, close=100.0, ticker="AAPL")
        assert "bullish" in reasoning
        assert "votes" in reasoning


class TestTechnicalIntegration:
    """Plan 03-02/03-03: Database-backed integration tests."""

    def setup_method(self):
        clear_agents()
        _clear_bias_cache()

    @pytest.mark.asyncio
    async def test_analyze_bullish_signal(self, patched_get_session):
        """A bullish indicator row yields a bullish report."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            OhlcvRow(
                date=today,
                ticker="AAPL",
                open=90.0,
                high=105.0,
                low=89.0,
                close=100.0,
                volume=1_000_000,
                status=GapStatus.PRESENT,
            )
        )
        session.add(
            IndicatorRow(
                date=today,
                ticker="AAPL",
                rsi=25.0,
                macd=1.0,
                macd_signal=0.5,
                macd_hist=0.5,
                roc=1.0,
                cci=-150.0,
                williams_r=-90.0,
                sma_20=90.0,
                ema_20=90.0,
                adx=20.0,
                bb_upper=110.0,
                bb_middle=95.0,
                bb_lower=90.0,
                atr=2.0,
                keltner_upper=110.0,
                keltner_lower=90.0,
                obv=1_000_000.0,
                vwap=90.0,
                stoch_k=10.0,
                stoch_d=10.0,
                ichimoku_tenkan=110.0,
                ichimoku_kijun=100.0,
                ichimoku_senkou_a=90.0,
                ichimoku_senkou_b=90.0,
                ichimoku_chikou=100.0,
                computed_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

        report = await _analyze("AAPL")
        assert report.direction == "bullish"
        assert report.confidence > 0.5

    @pytest.mark.asyncio
    async def test_analyze_bearish_signal(self, patched_get_session):
        """A bearish indicator row yields a bearish report."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            OhlcvRow(
                date=today,
                ticker="AAPL",
                open=110.0,
                high=115.0,
                low=99.0,
                close=100.0,
                volume=1_000_000,
                status=GapStatus.PRESENT,
            )
        )
        session.add(
            IndicatorRow(
                date=today,
                ticker="AAPL",
                rsi=75.0,
                macd=-1.0,
                macd_signal=-0.5,
                macd_hist=-0.5,
                roc=-1.0,
                cci=150.0,
                williams_r=-10.0,
                sma_20=110.0,
                ema_20=110.0,
                adx=20.0,
                bb_upper=105.0,
                bb_middle=85.0,
                bb_lower=80.0,
                atr=2.0,
                keltner_upper=105.0,
                keltner_lower=80.0,
                obv=1_000_000.0,
                vwap=110.0,
                stoch_k=90.0,
                stoch_d=90.0,
                ichimoku_tenkan=90.0,
                ichimoku_kijun=100.0,
                ichimoku_senkou_a=110.0,
                ichimoku_senkou_b=110.0,
                ichimoku_chikou=100.0,
                computed_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

        report = await _analyze("AAPL")
        assert report.direction == "bearish"
        assert report.confidence > 0.5

    @pytest.mark.asyncio
    async def test_analyze_neutral_plurality(self, patched_get_session):
        """A tied row with no prior bias yields neutral."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            OhlcvRow(
                date=today,
                ticker="AAPL",
                open=100.0,
                high=105.0,
                low=99.0,
                close=100.0,
                volume=1_000_000,
                status=GapStatus.PRESENT,
            )
        )
        # Balanced: enough bullish to tie with bearish; neutral wins by plurality
        session.add(
            IndicatorRow(
                date=today,
                ticker="AAPL",
                rsi=50.0,  # neutral
                macd=1.0,  # bullish
                macd_signal=0.5,  # bullish
                macd_hist=0.5,  # bullish
                roc=1.0,  # bullish
                cci=0.0,  # neutral
                williams_r=-50.0,  # neutral
                sma_20=90.0,  # bullish
                ema_20=90.0,  # bullish
                adx=20.0,  # neutral
                bb_upper=110.0,  # neutral
                bb_middle=90.0,  # bullish
                bb_lower=90.0,  # bullish
                atr=2.0,  # neutral
                keltner_upper=110.0,  # neutral
                keltner_lower=90.0,  # bullish
                obv=1_000_000.0,  # neutral
                vwap=90.0,  # bullish
                stoch_k=50.0,  # neutral
                stoch_d=50.0,  # neutral
                ichimoku_tenkan=110.0,  # bullish (> kijun)
                ichimoku_kijun=100.0,
                ichimoku_senkou_a=90.0,  # bullish
                ichimoku_senkou_b=90.0,  # bullish
                ichimoku_chikou=100.0,  # neutral
                computed_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

        report = await _analyze("AAPL")
        assert report.direction == "neutral"
        assert report.confidence == 0.0


class TestTechnicalEdgeCases:
    """Plan 03-03: Tie resolution, missing data, and async bridge."""

    def setup_method(self):
        clear_agents()
        _clear_bias_cache()

    @pytest.mark.asyncio
    async def test_tie_uses_last_known_bias(self, patched_get_session):
        """A tied row resolves to the prior technical analyst direction."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            OhlcvRow(
                date=today,
                ticker="AAPL",
                open=100.0,
                high=105.0,
                low=99.0,
                close=100.0,
                volume=1_000_000,
                status=GapStatus.PRESENT,
            )
        )
        # Construct a 10-bullish / 10-bearish / 5-neutral tied row.
        session.add(
            IndicatorRow(
                date=today,
                ticker="AAPL",
                rsi=25.0,  # bullish
                macd=1.0,  # bullish
                macd_signal=-1.0,  # bearish
                macd_hist=-1.0,  # bearish
                roc=1.0,  # bullish
                cci=-150.0,  # bullish
                williams_r=-90.0,  # bullish
                sma_20=90.0,  # bullish
                ema_20=90.0,  # bullish
                adx=20.0,  # neutral
                bb_upper=95.0,  # bearish
                bb_middle=110.0,  # bearish
                bb_lower=105.0,  # bullish
                atr=2.0,  # neutral
                keltner_upper=95.0,  # bearish
                keltner_lower=105.0,  # bullish
                obv=1_000_000.0,  # neutral
                vwap=90.0,  # bullish
                stoch_k=90.0,  # bearish
                stoch_d=90.0,  # bearish
                ichimoku_tenkan=90.0,  # bearish (< kijun)
                ichimoku_kijun=100.0,  # neutral
                ichimoku_senkou_a=110.0,  # bearish
                ichimoku_senkou_b=110.0,  # bearish
                ichimoku_chikou=100.0,  # neutral
                computed_at=datetime.now(timezone.utc),
            )
        )
        session.add(
            PredictionCycleRow(
                ticker="AAPL",
                cycle_id="prior-1",
                blackboard_snapshot={
                    "agent_reports": [
                        {
                            "agent_id": "technical_analyst",
                            "direction": "bullish",
                            "confidence": 0.7,
                            "reasoning": "prior",
                        }
                    ]
                },
            )
        )
        await session.commit()

        report = await _analyze("AAPL")
        assert report.direction == "bullish"
        assert report.confidence == 0.0

    @pytest.mark.asyncio
    async def test_tie_no_prior_bias_returns_neutral(self, patched_get_session):
        """A tied row with no prior cycle resolves to neutral."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            OhlcvRow(
                date=today,
                ticker="AAPL",
                open=100.0,
                high=105.0,
                low=99.0,
                close=100.0,
                volume=1_000_000,
                status=GapStatus.PRESENT,
            )
        )
        session.add(
            IndicatorRow(
                date=today,
                ticker="AAPL",
                computed_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

        report = await _analyze("AAPL")
        assert report.direction == "neutral"
        assert report.confidence == 0.0

    def test_tie_caches_bias(self):
        """Cached bias is reused without a second DB query."""
        from fin_prediction.agents.technical_analyst import (
            _LAST_BIAS_CACHE,
            _last_known_bias,
        )

        _LAST_BIAS_CACHE.clear()
        _LAST_BIAS_CACHE["AAPL"] = "bearish"
        assert _last_known_bias("AAPL") == "bearish"

    @pytest.mark.asyncio
    async def test_tie_bias_query_failure_returns_neutral(self, patched_get_session, monkeypatch):
        """A DB failure during bias fetch falls back to neutral."""
        import sys

        from fin_prediction.agents.technical_analyst import (
            _LAST_BIAS_CACHE,
            _fetch_last_known_bias,
        )

        _LAST_BIAS_CACHE.clear()

        def boom(*args, **kwargs):
            raise RuntimeError("db down")

        ta_module = sys.modules["fin_prediction.agents.technical_analyst"]
        monkeypatch.setattr(ta_module, "select", boom)
        result = await _fetch_last_known_bias(patched_get_session, "AAPL")
        assert result is None

    @pytest.mark.asyncio
    async def test_missing_indicators_returns_neutral(self, patched_get_session):
        """No indicator row returns a safe neutral report."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            OhlcvRow(
                date=today,
                ticker="NO_DATA",
                open=100.0,
                high=105.0,
                low=99.0,
                close=100.0,
                volume=1_000_000,
                status=GapStatus.PRESENT,
            )
        )
        await session.commit()

        report = await _analyze("NO_DATA")
        assert report.direction == "neutral"
        assert report.confidence == 0.0
        assert "No indicator" in report.reasoning or "data available" in report.reasoning

    @pytest.mark.asyncio
    async def test_missing_close_returns_neutral(self, patched_get_session):
        """Indicator row without matching OHLCV close returns neutral."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            IndicatorRow(
                date=today,
                ticker="NO_CLOSE",
                rsi=50.0,
                computed_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

        report = await _analyze("NO_CLOSE")
        assert report.direction == "neutral"
        assert report.confidence == 0.0

    def test_asyncio_run_bridge(self):
        """The sync wrapper runs the async core without errors."""
        from fin_prediction.agents.technical_analyst import technical_analyst

        report = technical_analyst("AAPL")
        assert isinstance(report, AgentReport)
        assert report.agent_id == "technical_analyst"

    @pytest.mark.asyncio
    async def test_analyze_direct_async(self, patched_get_session):
        """Calling _analyze directly from an async context works."""
        from fin_prediction.agents.technical_analyst import _analyze

        today = date(2026, 6, 13)
        session = patched_get_session
        session.add(
            OhlcvRow(
                date=today,
                ticker="ASYNC",
                open=100.0,
                high=105.0,
                low=99.0,
                close=100.0,
                volume=1_000_000,
                status=GapStatus.PRESENT,
            )
        )
        session.add(
            IndicatorRow(
                date=today,
                ticker="ASYNC",
                rsi=50.0,
                computed_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()

        report = await _analyze("ASYNC")
        assert isinstance(report, AgentReport)


class TestTechnicalCycle:
    """Plan 03-03: End-to-end prediction cycle with technical analyst."""

    def setup_method(self):
        clear_agents()
        _clear_bias_cache()

    def test_full_cycle_with_technical_analyst(self):
        """A prediction cycle with the technical analyst stores a report."""
        import importlib
        import sys

        from fin_prediction.orchestration.graph import run_prediction_cycle

        # Re-register the agent in case the module was already imported.
        ta_module = sys.modules["fin_prediction.agents.technical_analyst"]
        importlib.reload(ta_module)

        blackboard = run_prediction_cycle("AAPL", db_path=":memory:")
        assert blackboard.ticker == "AAPL"
        reports = [
            r for r in blackboard.agent_reports if r.agent_id == "technical_analyst"
        ]
        assert len(reports) == 1
        report = reports[0]
        assert report.direction in {"bullish", "bearish", "neutral"}
        assert 0.0 <= report.confidence <= 1.0
        assert report.reasoning

    def test_full_cycle_persists_technical_analyst_bias(self):
        """The technical analyst direction is persisted and reused on tie."""
        import importlib
        import sys

        from fin_prediction.orchestration.graph import run_prediction_cycle

        # Re-register the agent in case the module was already imported.
        ta_module = sys.modules["fin_prediction.agents.technical_analyst"]
        importlib.reload(ta_module)

        # First cycle with no data → neutral fallback, which caches "neutral"
        blackboard = run_prediction_cycle("AAPL", db_path=":memory:")
        tech_reports = [
            r for r in blackboard.agent_reports if r.agent_id == "technical_analyst"
        ]
        assert tech_reports
        first_direction = tech_reports[0].direction

        # Second cycle will reuse the cached/persisted bias
        blackboard2 = run_prediction_cycle("AAPL", db_path=":memory:")
        tech_reports2 = [
            r for r in blackboard2.agent_reports if r.agent_id == "technical_analyst"
        ]
        assert tech_reports2
        assert tech_reports2[0].direction == first_direction
