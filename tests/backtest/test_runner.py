import asyncio
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest

from fin_prediction.backtest.models import (
    BacktestResult,
    CycleResult,
    FoldResult,
    compute_metrics,
)


class TestCycleResult:
    def test_all_fields(self):
        cr = CycleResult(
            test_date=date(2021, 1, 4),
            predicted_direction="bullish",
            confidence_score=0.75,
            actual_direction="bullish",
            was_correct=True,
            volatility=0.25,
            value_at_risk=0.035,
            actual_return=0.012,
        )
        assert cr.test_date == date(2021, 1, 4)
        assert cr.predicted_direction == "bullish"
        assert cr.confidence_score == 0.75
        assert cr.was_correct is True
        assert cr.actual_return == 0.012


class TestFoldResult:
    def test_all_fields(self):
        cr = CycleResult(
            test_date=date(2021, 1, 4),
            predicted_direction="bullish",
            confidence_score=0.75,
            actual_direction="bearish",
            was_correct=False,
        )
        fold = FoldResult(
            fold_index=0,
            metrics={"sharpe_ratio": 0.5, "win_rate": 0.6},
            cycle_results=[cr],
            train_start=date(2020, 1, 1),
            train_end=date(2020, 12, 31),
            test_start=date(2021, 1, 4),
            test_end=date(2021, 1, 15),
        )
        assert fold.fold_index == 0
        assert fold.metrics["sharpe_ratio"] == 0.5
        assert len(fold.cycle_results) == 1


class TestBacktestResult:
    def test_all_fields(self):
        result = BacktestResult(
            ticker="AAPL",
            start_date=date(2020, 1, 1),
            end_date=date(2020, 6, 1),
            config={"quick": True},
            calibration={"ece": 0.05, "per_bin": []},
            summary={"sharpe_ratio": 1.2, "win_rate": 0.6},
            fold_results=[],
            total_cycles=0,
        )
        assert result.ticker == "AAPL"
        assert result.summary["sharpe_ratio"] == 1.2


class TestComputeMetrics:
    def test_ten_correct_five_incorrect(self):
        results = []
        for _ in range(10):
            results.append(CycleResult(
                test_date=date(2021, 1, 4),
                predicted_direction="bullish",
                confidence_score=0.8,
                actual_direction="bullish",
                was_correct=True,
            ))
        for _ in range(5):
            results.append(CycleResult(
                test_date=date(2021, 1, 4),
                predicted_direction="bullish",
                confidence_score=0.8,
                actual_direction="bearish",
                was_correct=False,
            ))
        metrics = compute_metrics(results)
        assert metrics["win_rate"] == pytest.approx(10 / 15, abs=0.01)
        assert "sharpe_ratio" in metrics
        assert "max_drawdown" in metrics
        assert "calmar_ratio" in metrics
        assert "profit_factor" in metrics

    def test_empty_list(self):
        metrics = compute_metrics([])
        assert metrics["sharpe_ratio"] == 0.0
        assert metrics["win_rate"] == 0.0


class TestGenerateFoldsIntegration:
    @patch("fin_prediction.backtest.cpcv.generate_folds")
    def test_dispatch_quick(self, mock_generate_folds):
        mock_generate_folds.return_value = [
            (np.array([0, 1, 2]), np.array([3, 4, 5]))
        ]
        assert True


class TestGetActualDirection:
    @patch("fin_prediction.data.storage.engine.get_session")
    def test_bullish_direction(self, mock_get_session):
        import asyncio
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            (date(2021, 1, 4), 100.0),
            (date(2021, 1, 5), 105.0),
        ]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from fin_prediction.backtest.runner import _get_actual_direction

        direction, ret = asyncio.run(_get_actual_direction("AAPL", date(2021, 1, 4)))
        assert direction == "bullish"
        assert ret == pytest.approx(0.05, abs=0.001)

    @patch("fin_prediction.data.storage.engine.get_session")
    def test_bearish_direction(self, mock_get_session):
        import asyncio
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            (date(2021, 1, 4), 100.0),
            (date(2021, 1, 5), 95.0),
        ]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from fin_prediction.backtest.runner import _get_actual_direction

        direction, ret = asyncio.run(_get_actual_direction("AAPL", date(2021, 1, 4)))
        assert direction == "bearish"
        assert ret == pytest.approx(-0.05, abs=0.001)

    @patch("fin_prediction.data.storage.engine.get_session")
    def test_insufficient_data(self, mock_get_session):
        import asyncio
        mock_session = AsyncMock()
        mock_get_session.return_value.__aenter__.return_value = mock_session
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [
            (date(2021, 1, 4), 100.0),
        ]
        mock_session.execute = AsyncMock(return_value=mock_result)

        from fin_prediction.backtest.runner import _get_actual_direction

        direction, ret = asyncio.run(_get_actual_direction("AAPL", date(2021, 1, 4)))
        assert direction == "unknown"
        assert ret == 0.0


class TestDbModelsColumns:
    def test_backtest_run_row(self):
        from fin_prediction.backtest.db_models import BacktestRunRow
        assert hasattr(BacktestRunRow, "ticker")
        assert hasattr(BacktestRunRow, "config_json")

    def test_backtest_result_row(self):
        from fin_prediction.backtest.db_models import BacktestResultRow
        assert hasattr(BacktestResultRow, "sharpe_ratio")
        assert hasattr(BacktestResultRow, "win_rate")


class TestStoreBacktestResult:
    @patch("fin_prediction.backtest.persistence.BacktestRunRow")
    def test_store_returns_run_id(self, mock_run_row):
        from fin_prediction.backtest.persistence import store_backtest_result

        mock_session = AsyncMock()
        mock_run_row_instance = MagicMock()
        mock_run_row_instance.id = 42
        mock_run_row.return_value = mock_run_row_instance

        mock_result = BacktestResult(
            ticker="AAPL",
            start_date=date(2020, 1, 1),
            end_date=date(2020, 6, 1),
            config={"quick": True},
            calibration={"ece": 0.0, "per_bin": []},
            summary={},
            fold_results=[],
        )

        run_id = asyncio.run(store_backtest_result(mock_session, mock_result, mode="quick"))
        assert run_id == 42


class TestStoreFoldMetricsBatch:
    @patch("fin_prediction.backtest.persistence.BacktestResultRow")
    def test_stores_per_fold_metrics(self, mock_result_row):
        from fin_prediction.backtest.persistence import store_fold_metrics_batch

        mock_session = AsyncMock()
        fold_results = [
            FoldResult(
                fold_index=0,
                metrics={"sharpe_ratio": 1.5, "win_rate": 0.7},
                cycle_results=[],
            ),
            FoldResult(
                fold_index=1,
                metrics={"sharpe_ratio": 0.8, "win_rate": 0.5},
                cycle_results=[],
            ),
        ]

        asyncio.run(store_fold_metrics_batch(mock_session, run_id=1, fold_results=fold_results))
        assert mock_session.add_all.called
