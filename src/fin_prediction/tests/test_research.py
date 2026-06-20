import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from fin_prediction.research.experiment import Experiment
from fin_prediction.research.tracker import ExperimentTracker


class TestExperiment:
    def test_create(self):
        exp = Experiment(name="test_exp", model_name="lightgbm")
        assert exp.experiment_id
        assert exp.created_at
        assert exp.name == "test_exp"

    def test_to_dict(self):
        exp = Experiment(name="test", model_name="rf", metrics={"sharpe": 1.5})
        d = exp.to_dict()
        assert d["name"] == "test"
        assert d["metrics"]["sharpe"] == 1.5

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            exp = Experiment(
                name="test_exp",
                model_name="lightgbm",
                metrics={"sharpe_ratio": 1.5, "max_drawdown": -0.1},
                hyperparameters={"n_estimators": 500},
            )
            path = exp.save(tmpdir)
            assert path.exists()

            loaded = Experiment.load(path)
            assert loaded.name == "test_exp"
            assert loaded.metrics["sharpe_ratio"] == 1.5
            assert loaded.hyperparameters["n_estimators"] == 500


class TestExperimentTracker:
    def test_log_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = ExperimentTracker(tmpdir)
            exp1 = Experiment(name="exp1", model_name="rf", metrics={"sharpe_ratio": 1.2})
            exp2 = Experiment(name="exp2", model_name="lgbm", metrics={"sharpe_ratio": 1.5})
            tracker.log(exp1)
            tracker.log(exp2)

            loaded = tracker.load_all()
            assert len(loaded) == 2

    def test_compare(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = ExperimentTracker(tmpdir)
            tracker.log(Experiment(name="exp1", model_name="rf", metrics={"sharpe_ratio": 1.2}))
            tracker.log(Experiment(name="exp2", model_name="lgbm", metrics={"sharpe_ratio": 1.5}))

            df = tracker.compare(metric="sharpe_ratio")
            assert len(df) == 2
            assert df.iloc[0]["sharpe_ratio"] == 1.5

    def test_best(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = ExperimentTracker(tmpdir)
            tracker.log(Experiment(name="exp1", model_name="rf", metrics={"sharpe_ratio": 1.2}))
            tracker.log(Experiment(name="exp2", model_name="lgbm", metrics={"sharpe_ratio": 1.5}))

            best = tracker.best(metric="sharpe_ratio")
            assert best is not None
            assert best.name == "exp2"

    def test_summary(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = ExperimentTracker(tmpdir)
            tracker.log(Experiment(name="exp1", model_name="rf"))
            summary = tracker.summary()
            assert "Experiment Tracker" in summary
