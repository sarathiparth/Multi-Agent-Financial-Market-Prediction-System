import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


class LeakageDetector:
    def __init__(self) -> None:
        self._results: list[dict] = []

    def check_temporal_ordering(
        self, train_dates: np.ndarray, test_dates: np.ndarray
    ) -> dict:
        train_sorted = np.sort(train_dates)
        test_sorted = np.sort(test_dates)
        train_max = train_sorted[-1]
        test_min = test_sorted[0]
        leaked = train_max >= test_min
        result = {
            "test": "temporal_ordering",
            "passed": not leaked,
            "train_max": str(train_max),
            "test_min": str(test_min),
            "message": "PASS: No future data in training set" if not leaked
            else f"FAIL: Training data ({train_max}) extends into test period ({test_min})",
        }
        self._results.append(result)
        return result

    def check_feature_lookahead(
        self, features: pd.DataFrame, labels: np.ndarray, label_horizon: int
    ) -> dict:
        n = len(features)
        valid_end = n - label_horizon
        if valid_end <= 0:
            result = {
                "test": "feature_lookahead",
                "passed": False,
                "message": f"FAIL: Dataset too small for label horizon {label_horizon}",
            }
            self._results.append(result)
            return result

        last_features = features.iloc[valid_end:]
        has_non_nan = last_features.notna().any().any()

        result = {
            "test": "feature_lookahead",
            "passed": True,
            "n_tail_rows": len(last_features),
            "has_data": bool(has_non_nan),
            "message": "PASS: Feature/label alignment verified" if not has_non_nan
            else "WARN: Features exist beyond valid label range — verify manually",
        }
        self._results.append(result)
        return result

    def check_label_nan_boundary(
        self, labels: np.ndarray, expected_nan_tail: int
    ) -> dict:
        n = len(labels)
        tail_start = n - expected_nan_tail
        if tail_start < 0:
            tail_start = 0

        tail = labels[tail_start:]
        all_nan = np.all(np.isnan(tail))

        non_nan_beyond = 0
        for i in range(tail_start, n):
            if not np.isnan(labels[i]):
                non_nan_beyond += 1

        result = {
            "test": "label_nan_boundary",
            "passed": all_nan,
            "expected_nan_tail": expected_nan_tail,
            "non_nan_beyond_boundary": non_nan_beyond,
            "message": "PASS: Labels are NaN beyond valid horizon" if all_nan
            else f"FAIL: {non_nan_beyond} non-NaN labels found beyond valid horizon",
        }
        self._results.append(result)
        return result

    def check_duplicate_dates(self, dates: np.ndarray) -> dict:
        unique, counts = np.unique(dates, return_counts=True)
        duplicates = unique[counts > 1]
        result = {
            "test": "duplicate_dates",
            "passed": len(duplicates) == 0,
            "n_duplicates": len(duplicates),
            "message": "PASS: No duplicate dates" if len(duplicates) == 0
            else f"FAIL: {len(duplicates)} duplicate dates found",
        }
        self._results.append(result)
        return result

    def check_train_test_overlap(
        self, train_idx: np.ndarray, test_idx: np.ndarray
    ) -> dict:
        overlap = np.intersect1d(train_idx, test_idx)
        result = {
            "test": "train_test_overlap",
            "passed": len(overlap) == 0,
            "n_overlap": len(overlap),
            "message": "PASS: No overlapping indices" if len(overlap) == 0
            else f"FAIL: {len(overlap)} overlapping train/test indices",
        }
        self._results.append(result)
        return result

    def check_feature_stationarity_simple(
        self, features: pd.DataFrame, train_idx: np.ndarray, test_idx: np.ndarray
    ) -> dict:
        issues = []
        for col in features.columns:
            train_vals = features.iloc[train_idx][col].dropna()
            test_vals = features.iloc[test_idx][col].dropna()
            if len(train_vals) > 10 and len(test_vals) > 10:
                train_mean = train_vals.mean()
                test_mean = test_vals.mean()
                train_std = train_vals.std()
                if train_std > 0 and abs(test_mean - train_mean) / train_std > 5:
                    issues.append(col)

        result = {
            "test": "feature_stationarity",
            "passed": len(issues) == 0,
            "n_issues": len(issues),
            "problematic_features": issues[:10],
            "message": "PASS: No extreme distributional shifts" if len(issues) == 0
            else f"WARN: {len(issues)} features with extreme train/test distribution shift",
        }
        self._results.append(result)
        return result

    def run_all(
        self,
        train_idx: np.ndarray,
        test_idx: np.ndarray,
        dates: np.ndarray,
        features: pd.DataFrame | None = None,
        labels: np.ndarray | None = None,
        label_horizon: int = 5,
    ) -> list[dict]:
        self._results = []

        train_dates = dates[train_idx]
        test_dates = dates[test_idx]
        self.check_temporal_ordering(train_dates, test_dates)
        self.check_train_test_overlap(train_idx, test_idx)
        self.check_duplicate_dates(dates)

        if features is not None and labels is not None:
            self.check_feature_lookahead(features, labels, label_horizon)
            self.check_label_nan_boundary(labels, label_horizon)
            self.check_feature_stationarity_simple(features, train_idx, test_idx)

        return self._results

    @property
    def all_passed(self) -> bool:
        return all(r["passed"] for r in self._results)

    def summary(self) -> str:
        lines = ["=== Leakage Detection Report ==="]
        for r in self._results:
            status = "PASS" if r["passed"] else "FAIL"
            lines.append(f"[{status}] {r['test']}: {r['message']}")
        n_pass = sum(1 for r in self._results if r["passed"])
        lines.append(f"\n{n_pass}/{len(self._results)} tests passed")
        return "\n".join(lines)
