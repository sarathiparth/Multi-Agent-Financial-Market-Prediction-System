import numpy as np


def apply_embargo(
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    embargo_periods: int = 20,
) -> np.ndarray:
    if len(test_idx) == 0:
        return train_idx

    test_start = int(test_idx[0])
    test_end = int(test_idx[-1])

    mask = (train_idx < test_start - embargo_periods) | (train_idx > test_end + embargo_periods)
    return train_idx[mask]


def apply_purge(
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    purge_periods: int = 20,
) -> np.ndarray:
    if len(test_idx) == 0:
        return train_idx

    test_start = int(test_idx[0])
    mask = train_idx < (test_start - purge_periods)
    return train_idx[mask]


def apply_purge_and_embargo(
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    purge_periods: int = 20,
    embargo_periods: int = 20,
) -> np.ndarray:
    result = apply_purge(train_idx, test_idx, purge_periods)
    result = apply_embargo(result, test_idx, embargo_periods)
    return result
