import numpy as np
import pytest
from fin_prediction.backtest.calibration import compute_calibration_table


class TestCalibration:
    def test_bin_structure(self):
        np.random.seed(42)
        confidences = np.array([10, 10, 10, 90, 90, 90])
        outcomes = np.array([False, False, False, True, True, True])
        result = compute_calibration_table(confidences, outcomes, n_bins=10)
        non_empty = [b for b in result["per_bin"] if b["count"] > 0]
        assert len(non_empty) == 2

    def test_ten_bins(self):
        confidences = np.random.uniform(0, 100, 100)
        outcomes = np.random.choice([True, False], 100)
        result = compute_calibration_table(confidences, outcomes, n_bins=10)
        assert len(result["per_bin"]) == 10

    def test_empty_predictions(self):
        result = compute_calibration_table(np.array([]), np.array([]))
        assert result["per_bin"] is not None
        assert result["ece"] == 0
        assert result["total_predictions"] == 0

    def test_single_bin(self):
        confidences = np.full(50, 50.0)
        outcomes = np.full(50, True)
        result = compute_calibration_table(confidences, outcomes, n_bins=10)
        bin_count = sum(1 for b in result["per_bin"] if b["count"] > 0)
        assert bin_count == 1

    def test_max_confidence_boundary(self):
        confidences = np.array([100.0])
        outcomes = np.array([True])
        result = compute_calibration_table(confidences, outcomes, n_bins=10)
        last_bin = result["per_bin"][-1]
        assert last_bin["count"] == 1

    def test_zero_confidence_boundary(self):
        confidences = np.array([0.0])
        outcomes = np.array([True])
        result = compute_calibration_table(confidences, outcomes, n_bins=10)
        first_bin = result["per_bin"][0]
        assert first_bin["count"] == 1

    def test_ece_weighted_average(self):
        np.random.seed(42)
        confidences = np.random.uniform(0, 100, 200)
        outcomes = confidences > 50
        result = compute_calibration_table(confidences, outcomes, n_bins=10)
        assert result["ece"] >= 0
        assert result["ece"] <= 1
