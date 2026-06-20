from typing import Any

from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

from fin_prediction.models.base import BaseModel, ModelRegistry


class LogisticModel(BaseModel):
    def __init__(self, params: dict[str, Any] | None = None, **kwargs) -> None:
        defaults = {
            "C": 1.0,
            "max_iter": 1000,
            "solver": "lbfgs",
            "penalty": "l2",
        }
        if params:
            defaults.update(params)
        super().__init__(name="logistic", params=defaults)

    def _build_model(self) -> Any:
        return Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(
                C=self.params["C"],
                max_iter=self.params["max_iter"],
                solver=self.params["solver"],
                penalty=self.params["penalty"],
            )),
        ])


class RidgeModel(BaseModel):
    def __init__(self, params: dict[str, Any] | None = None, **kwargs) -> None:
        defaults = {"alpha": 1.0}
        if params:
            defaults.update(params)
        super().__init__(name="ridge", params=defaults)

    def _build_model(self) -> Any:
        return Pipeline([
            ("scaler", StandardScaler()),
            ("clf", Ridge(alpha=self.params["alpha"])),
        ])

    def predict_proba(self, X):
        import numpy as np
        preds = self.predict(X)
        sigmoid = 1 / (1 + np.exp(-preds))
        return np.column_stack([1 - sigmoid, sigmoid])


ModelRegistry.register("logistic", LogisticModel)
ModelRegistry.register("ridge", RidgeModel)
