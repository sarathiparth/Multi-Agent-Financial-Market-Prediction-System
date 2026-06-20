"""Pydantic settings loaded from YAML configuration files.

Uses pydantic-settings with a custom YAML loading pattern via PyYAML.
"""

from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

from fin_prediction.exceptions import ConfigurationError


def _load_yaml(filepath: str | Path) -> dict:
    """Load a YAML file and return its contents as a dictionary."""
    path = Path(filepath)
    if not path.is_file():
        raise ConfigurationError(f"Configuration file not found: {path}")
    try:
        with path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except yaml.YAMLError as e:
        raise ConfigurationError(f"Failed to parse YAML file {path}: {e}") from e


class DatabaseSettings(BaseModel):
    """TimescaleDB connection settings."""

    host: str = "localhost"
    port: int = 5432
    user: str = "finpred"
    password: str = Field(default="finpred_dev", exclude=True)
    dbname: str = "fin_prediction"

    @property
    def url(self) -> str:
        """Construct the asyncpg connection URL.

        The password is excluded from serialization but included in the URL
        for runtime use. URL is never logged.
        """
        return f"postgresql+asyncpg://{self.user}:{self.password}@{self.host}:{self.port}/{self.dbname}"


class IngestionSettings(BaseModel):
    """Settings for the data ingestion pipeline."""

    rate_limit_delay: int = 4
    max_retries: int = 3
    backoff_base: int = 1
    backoff_max: int = 4
    default_backfill_years: int = 2
    min_lookback_days: int = 250
    user_agent: str = "fin-prediction/0.1.0 (research project)"


class IndicatorSettings(BaseModel):
    """Settings for technical indicator computation."""

    min_lookback_days: int = 250


class LoggingSettings(BaseModel):
    """Settings for structured logging."""

    level: str = "INFO"
    json_output: bool = True


class ModelRoutingSettings(BaseModel):
    """Settings for model routing (ORCH-05).

    Defines which LLM models to use for fast/deterministic tasks
    vs. reasoning/complex tasks. Configured via YAML under
    the model_routing key.
    """

    fast_model: str = "ollama:llama3"
    reasoning_model: str = "ollama:phi3"
    enabled: bool = True


class FeatureSettings(BaseModel):
    momentum_windows: list[int] = Field(default_factory=lambda: [5, 10, 20, 60, 120])
    volatility_windows: list[int] = Field(default_factory=lambda: [10, 20, 60])
    volume_windows: list[int] = Field(default_factory=lambda: [5, 10, 20])
    regime_windows: list[int] = Field(default_factory=lambda: [20, 60, 120])


class ModelSettings(BaseModel):
    default: str = "lightgbm"
    task: str = "classification"
    available: list[str] = Field(
        default_factory=lambda: ["logistic", "ridge", "random_forest", "xgboost", "lightgbm"]
    )


class LabelSettings(BaseModel):
    default_scheme: str = "fwd_ret_5d"
    horizons: list[int] = Field(default_factory=lambda: [5, 10, 20])


class ValidationSettings(BaseModel):
    method: str = "walk_forward"
    min_train_size: int = 504
    test_size: int = 63
    step_size: int = 21
    purge: int = 5
    embargo: int = 5
    expanding: bool = True


class PortfolioSettings(BaseModel):
    method: str = "vol_target"
    vol_target: float = 0.10
    max_weight: float = 0.25
    min_weight: float = 0.0
    rebalance_frequency: int = 21


class CalibrationSettings(BaseModel):
    method: str = "isotonic"
    target_ece: float = 0.05


class Settings(BaseSettings):
    """Application settings loaded from YAML configuration files.

    Loads config/default.yaml for application settings and
    config/tickers.yaml for the ticker universe.
    """

    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    ingestion: IngestionSettings = Field(default_factory=IngestionSettings)
    indicators: IndicatorSettings = Field(default_factory=IndicatorSettings)
    features: FeatureSettings = Field(default_factory=FeatureSettings)
    models: ModelSettings = Field(default_factory=ModelSettings)
    labels: LabelSettings = Field(default_factory=LabelSettings)
    validation: ValidationSettings = Field(default_factory=ValidationSettings)
    portfolio: PortfolioSettings = Field(default_factory=PortfolioSettings)
    calibration: CalibrationSettings = Field(default_factory=CalibrationSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    model_routing: ModelRoutingSettings = Field(default_factory=ModelRoutingSettings)
    tickers: list[str] = Field(default_factory=lambda: ["AAPL", "MSFT", "NVDA", "META", "AMZN", "GOOG", "TSLA"])
    exchange: str = "XNYS"
    timezone: str = "America/New_York"

    @classmethod
    def load(cls, config_dir: str | Path | None = None) -> Self:
        """Load settings from YAML configuration files.

        Reads config/default.yaml and config/tickers.yaml, merges them,
        and returns a validated Settings instance.

        Args:
            config_dir: Path to the config directory. Defaults to 'config/'
                        relative to the current working directory.

        Returns:
            A fully validated Settings instance.

        Raises:
            ConfigurationError: If config files are missing or malformed.
        """
        if config_dir is None:
            config_dir = Path.cwd() / "config"
            if not (config_dir / "default.yaml").is_file():
                config_dir = Path(__file__).resolve().parent
        else:
            config_dir = Path(config_dir)

        default_path = config_dir / "default.yaml"
        tickers_path = config_dir / "tickers.yaml"

        data = _load_yaml(default_path)
        ticker_data = _load_yaml(tickers_path)

        data.update(ticker_data)

        return cls(**data)
