import numpy as np
import pandas as pd
import pytest

from fin_prediction.models.base import BaseModel, ModelRegistry
from fin_prediction.models.logistic import LogisticModel, RidgeModel
from fin_prediction.models.random_forest import RandomForestModel


def _make_data(n: int = 200, seed: int = 42) -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(seed)
    X = pd.DataFrame({
        "f1": rng.normal(0, 1, n),
        "f2": rng.normal(0, 1, n),
        "f3": rng.normal(0, 1, n),
        "f4": rng.normal(0, 1, n),
    })
    y = (X["f1"] + 0.5 * X["f2"] > 0).astype(float).values
    return X, y


class TestLogisticModel:
    def test_fit_predict(self):
        X, y = _make_data()
        model = LogisticModel()
        model.fit(X, y)
        preds = model.predict(X)
        assert len(preds) == len(y)

    def test_predict_proba(self):
        X, y = _make_data()
        model = LogisticModel()
        model.fit(X, y)
        proba = model.predict_proba(X)
        assert proba.shape[0] == len(y)
        assert proba.shape[1] == 2

    def test_feature_importance(self):
        X, y = _make_data()
        model = LogisticModel()
        model.fit(X, y)
        imp = model.get_feature_importance()
        assert len(imp) == 4
        assert all(v >= 0 for v in imp.values())

    def test_not_fitted_raises(self):
        model = LogisticModel()
        X, _ = _make_data()
        with pytest.raises(RuntimeError):
            model.predict(X)

    def test_insufficient_data_raises(self):
        X = pd.DataFrame({"f1": [1.0, 2.0]})
        y = np.array([0.0, 1.0])
        model = LogisticModel()
        with pytest.raises(ValueError):
            model.fit(X, y)


class TestRidgeModel:
    def test_fit_predict(self):
        X, y = _make_data()
        model = RidgeModel()
        model.fit(X, y)
        preds = model.predict(X)
        assert len(preds) == len(y)

    def test_predict_proba(self):
        X, y = _make_data()
        model = RidgeModel()
        model.fit(X, y)
        proba = model.predict_proba(X)
        assert proba.shape[0] == len(y)
        assert np.all(proba >= 0) and np.all(proba <= 1)


class TestRandomForestModel:
    def test_fit_predict(self):
        X, y = _make_data()
        model = RandomForestModel(params={"n_estimators": 10, "max_depth": 3})
        model.fit(X, y)
        preds = model.predict(X)
        assert len(preds) == len(y)

    def test_feature_importance(self):
        X, y = _make_data()
        model = RandomForestModel(params={"n_estimators": 10, "max_depth": 3})
        model.fit(X, y)
        imp = model.get_feature_importance()
        assert len(imp) == 4
        assert sum(imp.values()) > 0

    def test_regression_mode(self):
        rng = np.random.default_rng(42)
        X = pd.DataFrame({"f1": rng.normal(0, 1, 100), "f2": rng.normal(0, 1, 100)})
        y = X["f1"].values + rng.normal(0, 0.1, 100)
        model = RandomForestModel(params={"n_estimators": 10, "task": "regression"})
        model.fit(X, y)
        preds = model.predict(X)
        assert len(preds) == 100


class TestModelRegistry:
    def test_register_and_get(self):
        assert "logistic" in ModelRegistry.available()
        assert "random_forest" in ModelRegistry.available()

    def test_get_unknown_raises(self):
        with pytest.raises(KeyError):
            ModelRegistry.get("nonexistent_model")

    def test_available(self):
        models = ModelRegistry.available()
        assert isinstance(models, list)
        assert len(models) >= 2


class TestNaNHandling:
    def test_nan_in_labels_filtered(self):
        X, y = _make_data()
        y = y.copy()
        y[:10] = np.nan
        model = LogisticModel()
        model.fit(X, y)
        assert model.is_fitted

    def test_nan_in_features_filtered(self):
        X, y = _make_data()
        X = X.copy()
        X.iloc[:5, 0] = np.nan
        model = LogisticModel()
        model.fit(X, y)
        assert model.is_fitted
