import numpy as np
import structlog
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

logger = structlog.get_logger("fin_prediction")


def compute_ece(confidences: np.ndarray, actual: np.ndarray, n_bins: int = 10) -> float:
    bin_edges = np.linspace(0, 1, n_bins + 1)
    bin_idx = np.digitize(confidences, bin_edges) - 1
    bin_idx = np.clip(bin_idx, 0, n_bins - 1)

    ece = 0.0
    n = len(confidences)
    for b in range(n_bins):
        mask = bin_idx == b
        n_b = np.sum(mask)
        if n_b == 0:
            continue
        avg_conf = np.mean(confidences[mask])
        avg_acc = np.mean(actual[mask])
        ece += (n_b / n) * abs(avg_acc - avg_conf)
    return float(ece)


class PlattScaler:
    def __init__(self) -> None:
        self._model = LogisticRegression(C=1e10, solver="lbfgs", max_iter=1000)
        self._fitted = False

    def fit(self, scores: np.ndarray, labels: np.ndarray) -> "PlattScaler":
        valid = ~np.isnan(scores) & ~np.isnan(labels)
        X = scores[valid].reshape(-1, 1)
        y = labels[valid].astype(int)
        if len(y) < 10:
            raise ValueError("Insufficient data for Platt scaling")
        self._model.fit(X, y)
        self._fitted = True
        return self

    def calibrate(self, scores: np.ndarray) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("PlattScaler not fitted")
        X = scores.reshape(-1, 1)
        proba = self._model.predict_proba(X)
        return proba[:, 1] if proba.shape[1] > 1 else proba[:, 0]


class IsotonicCalibrator:
    def __init__(self) -> None:
        self._model = IsotonicRegression(out_of_bounds="clip")
        self._fitted = False

    def fit(self, scores: np.ndarray, labels: np.ndarray) -> "IsotonicCalibrator":
        valid = ~np.isnan(scores) & ~np.isnan(labels)
        X = scores[valid]
        y = labels[valid]
        if len(y) < 10:
            raise ValueError("Insufficient data for isotonic calibration")
        self._model.fit(X, y)
        self._fitted = True
        return self

    def calibrate(self, scores: np.ndarray) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("IsotonicCalibrator not fitted")
        return self._model.predict(scores)


class ReliabilityDiagram:
    def __init__(self, n_bins: int = 10) -> None:
        self.n_bins = n_bins

    def compute(
        self, confidences: np.ndarray, actual: np.ndarray
    ) -> dict:
        bin_edges = np.linspace(0, 1, self.n_bins + 1)
        bin_idx = np.digitize(confidences, bin_edges) - 1
        bin_idx = np.clip(bin_idx, 0, self.n_bins - 1)

        bins = []
        ece = 0.0
        mce = 0.0
        n = len(confidences)

        for b in range(self.n_bins):
            mask = bin_idx == b
            n_b = int(np.sum(mask))
            if n_b == 0:
                bins.append({
                    "bin": f"{bin_edges[b]:.2f}-{bin_edges[b+1]:.2f}",
                    "count": 0,
                    "avg_confidence": 0.0,
                    "accuracy": 0.0,
                    "gap": 0.0,
                })
                continue

            avg_conf = float(np.mean(confidences[mask]))
            accuracy = float(np.mean(actual[mask]))
            gap = abs(accuracy - avg_conf)
            ece += (n_b / n) * gap
            mce = max(mce, gap)

            bins.append({
                "bin": f"{bin_edges[b]:.2f}-{bin_edges[b+1]:.2f}",
                "count": n_b,
                "avg_confidence": round(avg_conf, 4),
                "accuracy": round(accuracy, 4),
                "gap": round(gap, 4),
            })

        return {
            "bins": bins,
            "ece": round(ece, 4),
            "mce": round(mce, 4),
            "n_samples": n,
        }
