import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import structlog

from fin_prediction.research.experiment import Experiment

logger = structlog.get_logger("fin_prediction")


class ExperimentTracker:
    def __init__(self, base_dir: str | Path = "research/experiments") -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._experiments: list[Experiment] = []

    def log(self, experiment: Experiment) -> Path:
        path = experiment.save(self.base_dir)
        self._experiments.append(experiment)
        return path

    def load_all(self) -> list[Experiment]:
        experiments = []
        for f in sorted(self.base_dir.glob("*.json")):
            try:
                experiments.append(Experiment.load(f))
            except Exception:
                logger.warning("experiment_load_failed", path=str(f))
        self._experiments = experiments
        return experiments

    def compare(self, metric: str = "sharpe_ratio") -> pd.DataFrame:
        if not self._experiments:
            self.load_all()

        rows = []
        for exp in self._experiments:
            row = {
                "id": exp.experiment_id,
                "name": exp.name,
                "model": exp.model_name,
                "label": exp.label_scheme,
                "validation": exp.validation_method,
                "created": exp.created_at,
            }
            row.update(exp.metrics)
            row.update({f"hp_{k}": v for k, v in exp.hyperparameters.items()})
            rows.append(row)

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        if metric in df.columns:
            df = df.sort_values(metric, ascending=False)
        return df

    def best(self, metric: str = "sharpe_ratio") -> Experiment | None:
        if not self._experiments:
            self.load_all()

        best_exp = None
        best_val = float("-inf")
        for exp in self._experiments:
            val = exp.metrics.get(metric, float("-inf"))
            if val > best_val:
                best_val = val
                best_exp = exp
        return best_exp

    def summary(self) -> str:
        if not self._experiments:
            self.load_all()

        lines = [f"=== Experiment Tracker ({len(self._experiments)} experiments) ==="]
        for exp in self._experiments[-10:]:
            sharpe = exp.metrics.get("sharpe_ratio", "N/A")
            lines.append(
                f"  [{exp.experiment_id}] {exp.name} | {exp.model_name} | "
                f"Sharpe={sharpe} | {exp.created_at[:10]}"
            )
        return "\n".join(lines)
