import math
from pydantic import BaseModel, Field


class BacktestConfig(BaseModel):
    quick: bool = False
    n_groups: int = Field(default=10, ge=2)
    n_test_groups: int = Field(default=3, ge=1, le=5)
    purge: int = Field(default=20, ge=0)
    embargo: int = Field(default=20, ge=0)
    save: bool = False

    @property
    def n_folds(self) -> int:
        return math.comb(self.n_groups, self.n_test_groups)
