import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


class WalkForwardValidator:
    def __init__(
        self,
        min_train_size: int = 252,
        test_size: int = 63,
        step_size: int = 21,
        expanding: bool = True,
        purge: int = 5,
        embargo: int = 5,
    ) -> None:
        self.min_train_size = min_train_size
        self.test_size = test_size
        self.step_size = step_size
        self.expanding = expanding
        self.purge = purge
        self.embargo = embargo

    def split(self, n_samples: int) -> list[tuple[np.ndarray, np.ndarray]]:
        folds = []
        train_end = self.min_train_size

        while train_end + self.purge + self.test_size <= n_samples:
            test_start = train_end + self.purge
            test_end = min(test_start + self.test_size, n_samples)

            test_idx = np.arange(test_start, test_end)

            if self.expanding:
                train_idx = np.arange(0, train_end)
            else:
                window_start = max(0, train_end - self.min_train_size)
                train_idx = np.arange(window_start, train_end)

            if len(train_idx) > 0 and len(test_idx) > 0:
                folds.append((train_idx, test_idx))

            train_end += self.step_size

        logger.info(
            "walk_forward_generated",
            n_folds=len(folds),
            expanding=self.expanding,
            min_train=self.min_train_size,
            test_size=self.test_size,
        )
        return folds
