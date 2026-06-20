import numpy as np
import structlog

logger = structlog.get_logger("fin_prediction")


class PurgedKFold:
    def __init__(
        self,
        n_splits: int = 5,
        purge_pct: float = 0.02,
        embargo_pct: float = 0.02,
    ) -> None:
        self.n_splits = n_splits
        self.purge_pct = purge_pct
        self.embargo_pct = embargo_pct

    def split(self, n_samples: int) -> list[tuple[np.ndarray, np.ndarray]]:
        indices = np.arange(n_samples)
        fold_size = n_samples // self.n_splits
        purge_size = int(n_samples * self.purge_pct)
        embargo_size = int(n_samples * self.embargo_pct)

        folds = []
        for i in range(self.n_splits):
            test_start = i * fold_size
            test_end = n_samples if i == self.n_splits - 1 else (i + 1) * fold_size

            test_idx = indices[test_start:test_end]

            purge_start = max(0, test_start - purge_size)
            embargo_end = min(n_samples, test_end + embargo_size)

            train_mask = np.ones(n_samples, dtype=bool)
            train_mask[purge_start:embargo_end] = False
            train_idx = indices[train_mask]

            if len(train_idx) > 0 and len(test_idx) > 0:
                folds.append((train_idx, test_idx))

        logger.info(
            "purged_kfold_generated",
            n_splits=len(folds),
            purge_size=purge_size,
            embargo_size=embargo_size,
        )
        return folds

    def split_with_dates(
        self, dates: np.ndarray
    ) -> list[tuple[np.ndarray, np.ndarray, dict]]:
        folds = self.split(len(dates))
        result = []
        for train_idx, test_idx in folds:
            info = {
                "train_start": dates[train_idx[0]],
                "train_end": dates[train_idx[-1]],
                "test_start": dates[test_idx[0]],
                "test_end": dates[test_idx[-1]],
                "n_train": len(train_idx),
                "n_test": len(test_idx),
            }
            result.append((train_idx, test_idx, info))
        return result
