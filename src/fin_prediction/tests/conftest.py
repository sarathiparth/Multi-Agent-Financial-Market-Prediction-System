import sys
from datetime import date
from pathlib import Path

import pytest

from fin_prediction.backtest.config import BacktestConfig
from fin_prediction.config.settings import Settings

# Ensure logs don't crash on Windows cp1252
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings.load()


@pytest.fixture(scope="session")
def ticker() -> str:
    return "AAPL"


@pytest.fixture(scope="session")
def backtest_config() -> BacktestConfig:
    return BacktestConfig(quick=True, n_groups=2, purge=1, embargo=1, save=False)


@pytest.fixture(scope="session")
def start_date() -> date:
    return date(2020, 9, 1)


@pytest.fixture(scope="session")
def end_date() -> date:
    return date(2020, 9, 15)
