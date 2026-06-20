import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


class PermutationImportance:
    def __init__(self, n_repeats: int = 10, random_state: int = 42) -> None:
        self.n_repeats = n_repeats
        self.random_state = random_state

    def compute(
        self,
        model,
        X: pd.DataFrame,
        y: np.ndarray,
        scoring: str = "accuracy",
    ) -> dict:
        rng = np.random.default_rng(self.random_state)
        feature_names = list(X.columns)

        base_score = self._score(model, X, y, scoring)

        importances: dict[str, dict] = {}
        for feat in feature_names:
            scores = []
            for _ in range(self.n_repeats):
                X_perm = X.copy()
                X_perm[feat] = rng.permutation(X_perm[feat].values)
                perm_score = self._score(model, X_perm, y, scoring)
                scores.append(base_score - perm_score)

            importances[feat] = {
                "importance": float(np.mean(scores)),
                "std": float(np.std(scores)),
            }

        sorted_imp = sorted(
            importances.items(),
            key=lambda x: x[1]["importance"],
            reverse=True,
        )

        return {
            "feature_importance": {
                k: {"importance": round(v["importance"], 6), "std": round(v["std"], 6)}
                for k, v in sorted_imp
            },
            "top_10": [
                (k, round(v["importance"], 6))
                for k, v in sorted_imp[:10]
            ],
            "base_score": round(base_score, 6),
        }

    def _score(self, model, X: pd.DataFrame, y: np.ndarray, scoring: str) -> float:
        valid = ~(np.isnan(y) | np.any(np.isnan(X.values), axis=1))
        X_v = X[valid]
        y_v = y[valid]

        if scoring == "accuracy":
            preds = model.predict(X_v)
            if hasattr(preds, "shape") and len(preds.shape) > 1:
                preds = preds[:, 0]
            if np.issubdtype(preds.dtype, np.floating):
                preds = (preds > 0.5).astype(float)
            return float(np.mean(preds == y_v))
        elif scoring == "ic":
            preds = model.predict(X_v)
            if hasattr(preds, "shape") and len(preds.shape) > 1:
                preds = preds[:, 0]
            if np.std(preds) > 0 and np.std(y_v) > 0:
                return float(np.corrcoef(preds, y_v)[0, 1])
            return 0.0
        return 0.0

    def summary(
        self, model, X: pd.DataFrame, y: np.ndarray, scoring: str = "accuracy"
    ) -> str:
        result = self.compute(model, X, y, scoring)
        lines = [f"=== Permutation Importance (base {result['base_score']:.4f}) ==="]
        for i, (name, value) in enumerate(result["top_10"], 1):
            lines.append(f"{i:2d}. {name:<40s} {value:.6f}")
        return "\n".join(lines)
