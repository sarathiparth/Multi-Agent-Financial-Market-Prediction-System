from typing import Any

from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

from fin_prediction.models.base import BaseModel, ModelRegistry


class RandomForestModel(BaseModel):
    def __init__(self, params: dict[str, Any] | None = None, **kwargs) -> None:
        defaults = {
            "n_estimators": 500,
            "max_depth": 8,
            "min_samples_leaf": 20,
            "min_samples_split": 40,
            "max_features": "sqrt",
            "n_jobs": -1,
            "random_state": 42,
            "task": "classification",
        }
        if params:
            defaults.update(params)
        super().__init__(name="random_forest", params=defaults)

    def _build_model(self) -> Any:
        common = {
            "n_estimators": self.params["n_estimators"],
            "max_depth": self.params["max_depth"],
            "min_samples_leaf": self.params["min_samples_leaf"],
            "min_samples_split": self.params["min_samples_split"],
            "max_features": self.params["max_features"],
            "n_jobs": self.params["n_jobs"],
            "random_state": self.params["random_state"],
        }
        if self.params.get("task") == "regression":
            return RandomForestRegressor(**common)
        return RandomForestClassifier(**common)


ModelRegistry.register("random_forest", RandomForestModel)
