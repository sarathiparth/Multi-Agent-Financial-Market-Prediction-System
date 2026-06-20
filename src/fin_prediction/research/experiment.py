import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import structlog

logger = structlog.get_logger("fin_prediction")


@dataclass
class Experiment:
    name: str
    model_name: str
    model_version: str = "1.0"
    feature_version: str = "1.0"
    dataset_version: str = "1.0"
    label_scheme: str = "fwd_ret_5d"
    validation_method: str = "walk_forward"
    hyperparameters: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    feature_importance: dict[str, float] = field(default_factory=dict)
    tags: dict[str, str] = field(default_factory=dict)
    notes: str = ""
    experiment_id: str = ""
    created_at: str = ""

    def __post_init__(self) -> None:
        if not self.experiment_id:
            self.experiment_id = str(uuid.uuid4())[:8]
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return asdict(self)

    def save(self, directory: str | Path) -> Path:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        filepath = directory / f"{self.experiment_id}_{self.name}.json"
        with open(filepath, "w") as f:
            json.dump(self.to_dict(), f, indent=2, default=str)
        logger.info("experiment_saved", experiment_id=self.experiment_id, path=str(filepath))
        return filepath

    @classmethod
    def load(cls, filepath: str | Path) -> "Experiment":
        with open(filepath) as f:
            data = json.load(f)
        return cls(**data)
