from abc import ABC, abstractmethod
from typing import Any

import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


class BaseModel(ABC):
    def __init__(self, name: str, params: dict[str, Any] | None = None) -> None:
        self.name = name
        self.params = params or {}
        self._model: Any = None
        self._is_fitted = False
        self._feature_names: list[str] = []

    @abstractmethod
    def _build_model(self) -> Any: ...

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> "BaseModel":
        valid = ~(np.isnan(y) | np.any(np.isnan(X.values), axis=1))
        X_clean = X[valid]
        y_clean = y[valid]

        if len(y_clean) < 10:
            raise ValueError(f"Insufficient training samples: {len(y_clean)}")

        self._feature_names = list(X.columns)
        self._model = self._build_model()
        self._model.fit(X_clean.values, y_clean)
        self._is_fitted = True
        logger.info("model_fitted", model=self.name, n_samples=len(y_clean), n_features=len(self._feature_names))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if not self._is_fitted:
            raise RuntimeError(f"Model {self.name} not fitted")
        return self._model.predict(X[self._feature_names].values)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        if not self._is_fitted:
            raise RuntimeError(f"Model {self.name} not fitted")
        if hasattr(self._model, "predict_proba"):
            return self._model.predict_proba(X[self._feature_names].values)
        preds = self.predict(X)
        return np.column_stack([1 - preds, preds])

    def get_feature_importance(self) -> dict[str, float]:
        if not self._is_fitted:
            return {}
        inner = self._model
        if hasattr(inner, "named_steps"):
            inner = inner.named_steps.get("clf", inner)
        if hasattr(inner, "feature_importances_"):
            imp = inner.feature_importances_
        elif hasattr(inner, "coef_"):
            imp = np.abs(inner.coef_).flatten()
        else:
            return {}
        return dict(zip(self._feature_names, imp))

    @property
    def is_fitted(self) -> bool:
        return self._is_fitted

    @property
    def feature_names(self) -> list[str]:
        return list(self._feature_names)


class ModelRegistry:
    _models: dict[str, type[BaseModel]] = {}

    @classmethod
    def register(cls, name: str, model_class: type[BaseModel]) -> None:
        cls._models[name] = model_class

    @classmethod
    def get(cls, name: str, **kwargs) -> BaseModel:
        if name not in cls._models:
            raise KeyError(f"Unknown model: {name}. Available: {list(cls._models.keys())}")
        return cls._models[name](**kwargs)

    @classmethod
    def available(cls) -> list[str]:
        return list(cls._models.keys())
