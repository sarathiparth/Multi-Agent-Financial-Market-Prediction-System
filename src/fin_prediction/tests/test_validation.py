import numpy as np
import pytest

from fin_prediction.validation.purged_kfold import PurgedKFold
from fin_prediction.validation.embargo import apply_embargo, apply_purge, apply_purge_and_embargo
from fin_prediction.validation.walk_forward import WalkForwardValidator
from fin_prediction.validation.rolling import RollingRetrain
from fin_prediction.validation.leakage import LeakageDetector


class TestPurgedKFold:
    def test_generates_correct_n_splits(self):
        pkf = PurgedKFold(n_splits=5)
        folds = pkf.split(500)
        assert len(folds) == 5

    def test_no_overlap_between_train_and_test(self):
        pkf = PurgedKFold(n_splits=5)
        folds = pkf.split(500)
        for train_idx, test_idx in folds:
            overlap = np.intersect1d(train_idx, test_idx)
            assert len(overlap) == 0

    def test_purge_removes_adjacent_samples(self):
        pkf = PurgedKFold(n_splits=5, purge_pct=0.05)
        folds = pkf.split(500)
        for train_idx, test_idx in folds:
            if len(train_idx) > 0 and len(test_idx) > 0:
                max_train = train_idx.max()
                min_test = test_idx.min()
                if max_train < min_test:
                    gap = min_test - max_train
                    assert gap > 1

    def test_split_with_dates(self):
        dates = np.array([f"2023-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}" for i in range(100)])
        pkf = PurgedKFold(n_splits=3)
        folds = pkf.split_with_dates(dates)
        assert len(folds) == 3
        for train_idx, test_idx, info in folds:
            assert "train_start" in info
            assert "test_end" in info


class TestEmbargo:
    def test_apply_embargo(self):
        train_idx = np.arange(0, 100)
        test_idx = np.arange(100, 150)
        result = apply_embargo(train_idx, test_idx, embargo_periods=10)
        assert all(i < 90 for i in result)

    def test_apply_purge(self):
        train_idx = np.arange(0, 100)
        test_idx = np.arange(100, 150)
        result = apply_purge(train_idx, test_idx, purge_periods=10)
        assert all(i < 90 for i in result)

    def test_apply_purge_and_embargo(self):
        train_idx = np.arange(0, 200)
        test_idx = np.arange(100, 150)
        result = apply_purge_and_embargo(train_idx, test_idx, purge_periods=10, embargo_periods=10)
        assert all(i < 90 or i > 160 for i in result)

    def test_empty_test_idx(self):
        train_idx = np.arange(0, 100)
        test_idx = np.array([], dtype=int)
        result = apply_embargo(train_idx, test_idx)
        assert len(result) == 100


class TestWalkForwardValidator:
    def test_generates_folds(self):
        wf = WalkForwardValidator(min_train_size=100, test_size=20, step_size=20)
        folds = wf.split(300)
        assert len(folds) > 0

    def test_no_overlap(self):
        wf = WalkForwardValidator(min_train_size=100, test_size=20, step_size=20)
        folds = wf.split(300)
        for train_idx, test_idx in folds:
            overlap = np.intersect1d(train_idx, test_idx)
            assert len(overlap) == 0

    def test_expanding_window(self):
        wf = WalkForwardValidator(min_train_size=100, test_size=20, step_size=20, expanding=True)
        folds = wf.split(300)
        if len(folds) >= 2:
            assert len(folds[0][0]) <= len(folds[1][0])

    def test_rolling_window(self):
        wf = WalkForwardValidator(min_train_size=100, test_size=20, step_size=20, expanding=False)
        folds = wf.split(400)
        if len(folds) >= 2:
            sizes = [len(f[0]) for f in folds]
            assert max(sizes) - min(sizes) < 100

    def test_insufficient_data(self):
        wf = WalkForwardValidator(min_train_size=500, test_size=20)
        folds = wf.split(100)
        assert len(folds) == 0


class TestRollingRetrain:
    def test_generates_folds(self):
        rr = RollingRetrain(train_window=200, retrain_every=21, test_horizon=21, min_train=100)
        folds = rr.split(400)
        assert len(folds) > 0

    def test_retrain_points(self):
        rr = RollingRetrain(train_window=200, retrain_every=21, test_horizon=21, min_train=100)
        folds = rr.split(400)
        retrain_points = [f[2] for f in folds]
        assert all(retrain_points[i] < retrain_points[i + 1] for i in range(len(retrain_points) - 1))


class TestLeakageDetector:
    def test_temporal_ordering_pass(self):
        detector = LeakageDetector()
        train_dates = np.array(["2023-01-01", "2023-06-01"])
        test_dates = np.array(["2023-07-01", "2023-12-01"])
        result = detector.check_temporal_ordering(train_dates, test_dates)
        assert result["passed"]

    def test_temporal_ordering_fail(self):
        detector = LeakageDetector()
        train_dates = np.array(["2023-01-01", "2023-08-01"])
        test_dates = np.array(["2023-07-01", "2023-12-01"])
        result = detector.check_temporal_ordering(train_dates, test_dates)
        assert not result["passed"]

    def test_train_test_overlap_pass(self):
        detector = LeakageDetector()
        train_idx = np.arange(0, 100)
        test_idx = np.arange(100, 150)
        result = detector.check_train_test_overlap(train_idx, test_idx)
        assert result["passed"]

    def test_train_test_overlap_fail(self):
        detector = LeakageDetector()
        train_idx = np.arange(0, 100)
        test_idx = np.arange(50, 150)
        result = detector.check_train_test_overlap(train_idx, test_idx)
        assert not result["passed"]

    def test_duplicate_dates_pass(self):
        detector = LeakageDetector()
        dates = np.array(["2023-01-01", "2023-01-02", "2023-01-03"])
        result = detector.check_duplicate_dates(dates)
        assert result["passed"]

    def test_duplicate_dates_fail(self):
        detector = LeakageDetector()
        dates = np.array(["2023-01-01", "2023-01-01", "2023-01-03"])
        result = detector.check_duplicate_dates(dates)
        assert not result["passed"]

    def test_run_all(self):
        detector = LeakageDetector()
        dates = np.array([f"2023-01-{i+1:02d}" if i < 28 else f"2023-02-{i-27:02d}" if i < 56 else f"2023-03-{i-55:02d}" if i < 84 else f"2023-04-{i-83:02d}" if i < 112 else f"2023-05-{i-111:02d}" if i < 140 else f"2023-06-{i-139:02d}" if i < 168 else f"2023-07-{i-167:02d}" for i in range(200)])
        train_idx = np.arange(0, 150)
        test_idx = np.arange(150, 200)
        results = detector.run_all(train_idx, test_idx, dates)
        assert len(results) >= 3
        assert detector.all_passed

    def test_summary(self):
        detector = LeakageDetector()
        dates = np.array([f"2023-01-{i+1:02d}" if i < 28 else f"2023-02-{i-27:02d}" if i < 56 else f"2023-03-{i-55:02d}" if i < 84 else f"2023-04-{i-83:02d}" if i < 112 else f"2023-05-{i-111:02d}" if i < 140 else f"2023-06-{i-139:02d}" if i < 168 else f"2023-07-{i-167:02d}" for i in range(200)])
        train_idx = np.arange(0, 150)
        test_idx = np.arange(150, 200)
        detector.run_all(train_idx, test_idx, dates)
        summary = detector.summary()
        assert "Leakage Detection Report" in summary
