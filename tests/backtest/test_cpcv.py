from datetime import date

import numpy as np
import pandas as pd
import pytest

from fin_prediction.backtest.config import BacktestConfig
from fin_prediction.backtest.cpcv import (
    generate_cpcv_folds,
    generate_quick_folds,
    generate_folds,
)


@pytest.fixture
def trading_dates():
    return list(
        pd.bdate_range(start="2020-01-01", end="2020-12-31")
    )


class TestCPCVFolds:
    def test_fold_count(self, trading_dates):
        folds = generate_cpcv_folds(trading_dates, n_groups=10, n_test_groups=3)
        assert len(folds) == 120

    def test_fold_structure(self, trading_dates):
        folds = generate_cpcv_folds(trading_dates, n_groups=5, n_test_groups=2)
        for train_idx, test_idx in folds:
            assert isinstance(train_idx, np.ndarray)
            assert isinstance(test_idx, np.ndarray)
            assert len(train_idx) > 0
            assert len(test_idx) > 0

    def test_purge_removes_overlap(self):
        dates = [date(2020, 1, 1) + pd.Timedelta(days=i) for i in range(100)]
        folds = generate_cpcv_folds(dates, n_groups=5, n_test_groups=2, purge_gap=10)
        for train_idx, test_idx in folds:
            test_start = int(test_idx[0])
            overlap = train_idx[(train_idx >= test_start - 10) & (train_idx < test_start)]
            assert len(overlap) == 0

    def test_embargo_removes_after(self):
        dates = [date(2020, 1, 1) + pd.Timedelta(days=i) for i in range(100)]
        folds = generate_cpcv_folds(dates, n_groups=5, n_test_groups=2, embargo=10)
        for train_idx, test_idx in folds:
            test_end = int(test_idx[-1])
            overlap = train_idx[(train_idx > test_end) & (train_idx <= test_end + 10)]
            assert len(overlap) == 0

    def test_disjoint_train_test(self, trading_dates):
        folds = generate_cpcv_folds(trading_dates, n_groups=5, n_test_groups=2)
        for train_idx, test_idx in folds:
            assert len(np.intersect1d(train_idx, test_idx)) == 0

    def test_insufficient_data(self):
        dates = [date(2020, 1, 1)] * 5
        folds = generate_cpcv_folds(dates, n_groups=10, n_test_groups=3)
        assert len(folds) == 0

    def test_max_combinations(self, trading_dates):
        folds = generate_cpcv_folds(trading_dates, n_groups=10, n_test_groups=3, max_combinations=10)
        assert len(folds) <= 10

    def test_full_coverage(self, trading_dates):
        folds = generate_cpcv_folds(trading_dates, n_groups=5, n_test_groups=2)
        all_train = set()
        all_test = set()
        for train_idx, test_idx in folds:
            all_train.update(train_idx.tolist())
            all_test.update(test_idx.tolist())
        all_indices = all_train | all_test
        assert len(all_indices) == len(trading_dates)


class TestQuickFolds:
    def test_quick_folds_structure(self, trading_dates):
        folds = generate_quick_folds(trading_dates, purge_gap=5, embargo=5)
        assert len(folds) > 0
        for train_idx, test_idx in folds:
            assert len(train_idx) > 0
            assert len(test_idx) > 0

    def test_quick_expanding_window(self, trading_dates):
        folds = generate_quick_folds(trading_dates, purge_gap=5, embargo=5)
        for train_idx, test_idx in folds:
            assert np.intersect1d(train_idx, test_idx).shape[0] == 0

    def test_quick_purge(self):
        dates = [date(2020, 1, 1) + pd.Timedelta(days=i) for i in range(250)]
        folds = generate_quick_folds(dates, purge_gap=10, embargo=5)
        for train_idx, test_idx in folds:
            test_start = int(test_idx[0])
            overlap = train_idx[(train_idx >= test_start - 10) & (train_idx < test_start)]
            assert len(overlap) == 0


class TestDispatcher:
    def test_dispatcher_quick_mode(self, trading_dates):
        config = BacktestConfig(quick=True)
        folds = generate_folds(trading_dates, config)
        assert len(folds) > 0

    def test_dispatcher_cpcv_mode(self, trading_dates):
        config = BacktestConfig(quick=False, n_groups=5, n_test_groups=2)
        folds = generate_folds(trading_dates, config)
        assert len(folds) > 0
        assert len(folds) == 10

    def test_dispatcher_cpcv_default(self, trading_dates):
        config = BacktestConfig()
        folds = generate_folds(trading_dates, config)
        assert len(folds) > 0

    def test_empty_dates(self):
        folds = generate_folds([], BacktestConfig())
        assert len(folds) == 0
        folds = generate_quick_folds([])
        assert len(folds) == 0
        folds = generate_cpcv_folds([], n_groups=5, n_test_groups=2)
        assert len(folds) == 0
