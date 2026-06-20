import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


class SHAPAnalyzer:
    def __init__(self, model, feature_names: list[str]) -> None:
        self.model = model
        self.feature_names = feature_names
        self._explainer = None

    def _build_explainer(self, X: pd.DataFrame) -> None:
        import shap

        inner = self.model._model if hasattr(self.model, "_model") else self.model
        if hasattr(inner, "predict_proba"):
            try:
                self._explainer = shap.TreeExplainer(inner)
            except Exception:
                self._explainer = shap.Explainer(inner, X.values[:100])
        else:
            self._explainer = shap.Explainer(inner, X.values[:100])

    def compute(self, X: pd.DataFrame, max_samples: int = 500) -> dict:
        if self._explainer is None:
            self._build_explainer(X)

        sample = X.iloc[:max_samples] if len(X) > max_samples else X
        shap_values = self._explainer.shap_values(sample.values)

        if isinstance(shap_values, list):
            shap_values = shap_values[1]

        mean_abs = np.mean(np.abs(shap_values), axis=0)
        importance = dict(zip(self.feature_names, mean_abs))

        sorted_imp = sorted(importance.items(), key=lambda x: x[1], reverse=True)

        return {
            "feature_importance": {k: round(float(v), 6) for k, v in sorted_imp},
            "top_10": [(k, round(float(v), 6)) for k, v in sorted_imp[:10]],
            "shap_values": shap_values,
            "mean_abs_shap": mean_abs,
        }

    def summary(self, X: pd.DataFrame, max_samples: int = 500) -> str:
        result = self.compute(X, max_samples)
        lines = ["=== SHAP Feature Importance ==="]
        for i, (name, value) in enumerate(result["top_10"], 1):
            lines.append(f"{i:2d}. {name:<40s} {value:.6f}")
        return "\n".join(lines)
