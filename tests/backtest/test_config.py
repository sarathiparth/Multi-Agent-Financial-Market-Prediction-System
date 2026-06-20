import pytest
from pydantic import ValidationError
from fin_prediction.backtest.config import BacktestConfig


class TestBacktestConfig:
    def test_default_values(self):
        cfg = BacktestConfig()
        assert cfg.quick is False
        assert cfg.n_groups == 10
        assert cfg.n_test_groups == 3
        assert cfg.purge == 20
        assert cfg.embargo == 20
        assert cfg.save is False

    def test_n_folds_property(self):
        cfg = BacktestConfig(n_groups=10, n_test_groups=3)
        assert cfg.n_folds == 120

    def test_validation_negative_purge(self):
        with pytest.raises(ValidationError):
            BacktestConfig(purge=-1)

    def test_validation_zero_n_groups(self):
        with pytest.raises(ValidationError):
            BacktestConfig(n_groups=0)

    def test_custom_values(self):
        cfg = BacktestConfig(quick=True, purge=30, embargo=15)
        assert cfg.quick is True
        assert cfg.purge == 30
        assert cfg.embargo == 15
