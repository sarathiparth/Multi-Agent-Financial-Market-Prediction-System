from typing import Any

from fin_prediction.models.base import BaseModel, ModelRegistry


class XGBoostModel(BaseModel):
    def __init__(self, params: dict[str, Any] | None = None, **kwargs) -> None:
        defaults = {
            "n_estimators": 500,
            "max_depth": 6,
            "learning_rate": 0.05,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "min_child_weight": 20,
            "reg_alpha": 0.1,
            "reg_lambda": 1.0,
            "task": "classification",
            "random_state": 42,
            "n_jobs": -1,
        }
        if params:
            defaults.update(params)
        super().__init__(name="xgboost", params=defaults)

    def _build_model(self) -> Any:
        from xgboost import XGBClassifier, XGBRegressor

        common = {
            "n_estimators": self.params["n_estimators"],
            "max_depth": self.params["max_depth"],
            "learning_rate": self.params["learning_rate"],
            "subsample": self.params["subsample"],
            "colsample_bytree": self.params["colsample_bytree"],
            "min_child_weight": self.params["min_child_weight"],
            "reg_alpha": self.params["reg_alpha"],
            "reg_lambda": self.params["reg_lambda"],
            "random_state": self.params["random_state"],
            "n_jobs": self.params["n_jobs"],
            "verbosity": 0,
            "use_label_encoder": False,
        }
        if self.params.get("task") == "regression":
            return XGBRegressor(**common)
        return XGBClassifier(**common)


ModelRegistry.register("xgboost", XGBoostModel)
