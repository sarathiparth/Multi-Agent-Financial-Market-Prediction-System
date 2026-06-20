import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


class RollingRetrain:
    def __init__(
        self,
        train_window: int = 504,
        retrain_every: int = 21,
        test_horizon: int = 21,
        purge: int = 5,
        min_train: int = 252,
    ) -> None:
        self.train_window = train_window
        self.retrain_every = retrain_every
        self.test_horizon = test_horizon
        self.purge = purge
        self.min_train = min_train

    def split(self, n_samples: int) -> list[tuple[np.ndarray, np.ndarray, int]]:
        folds = []
        current = self.min_train

        while current + self.purge + self.test_horizon <= n_samples:
            train_start = max(0, current - self.train_window)
            train_idx = np.arange(train_start, current)

            test_start = current + self.purge
            test_end = min(test_start + self.test_horizon, n_samples)
            test_idx = np.arange(test_start, test_end)

            if len(train_idx) >= self.min_train and len(test_idx) > 0:
                folds.append((train_idx, test_idx, current))

            current += self.retrain_every

        logger.info(
            "rolling_retrain_generated",
            n_folds=len(folds),
            train_window=self.train_window,
            retrain_every=self.retrain_every,
        )
        return folds
