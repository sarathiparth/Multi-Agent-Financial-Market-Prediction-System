import itertools
from datetime import date

import numpy as np


def _partition_dates(
    dates: list[date], n_groups: int
) -> list[tuple[int, int]]:
    total = len(dates)
    size = total // n_groups
    bounds = []
    for i in range(n_groups):
        start = i * size
        end = total if i == n_groups - 1 else (i + 1) * size
        bounds.append((start, end))
    return bounds


def generate_cpcv_folds(
    dates: list[date],
    n_groups: int = 10,
    n_test_groups: int = 3,
    purge_gap: int = 20,
    embargo: int = 20,
    max_combinations: int | None = None,
) -> list[tuple[np.ndarray, np.ndarray]]:
    n = len(dates)
    if n < n_groups:
        return []

    bounds = _partition_dates(dates, n_groups)
    combos = list(itertools.combinations(range(n_groups), n_test_groups))

    if max_combinations and len(combos) > max_combinations:
        rng = np.random.default_rng(42)
        idx = rng.choice(len(combos), size=max_combinations, replace=False)
        combos = [combos[i] for i in idx]

    folds = []
    for test_groups in combos:
        train_groups = [g for g in range(n_groups) if g not in test_groups]

        train_idx = np.concatenate([
            np.arange(bounds[g][0], bounds[g][1]) for g in train_groups
        ])
        test_idx = np.concatenate([
            np.arange(bounds[g][0], bounds[g][1]) for g in test_groups
        ])

        test_start = int(test_idx[0])
        test_end = int(test_idx[-1])

        purge_mask = (train_idx < test_start - purge_gap) | (train_idx >= test_start)
        train_idx = train_idx[purge_mask]

        embargo_mask = (train_idx <= test_end) | (train_idx > test_end + embargo)
        train_idx = train_idx[embargo_mask]

        if len(train_idx) > max(1, n * 0.05):
            folds.append((train_idx, test_idx))

    return folds


def generate_quick_folds(
    dates: list[date],
    n_test_groups: int = 1,
    purge_gap: int = 20,
    embargo: int = 20,
) -> list[tuple[np.ndarray, np.ndarray]]:
    n = len(dates)
    if n < 2:
        return []

    group_count = max(2, n // 20)
    bounds = _partition_dates(dates, group_count)

    folds = []
    for i in range(group_count):
        train_groups = list(range(i))
        if not train_groups:
            continue
        test_idx = np.arange(bounds[i][0], bounds[i][1])
        train_idx = np.concatenate([
            np.arange(bounds[j][0], bounds[j][1]) for j in train_groups
        ])

        test_start = int(test_idx[0])
        test_end = int(test_idx[-1])

        purge_mask = (train_idx < test_start - purge_gap) | (train_idx >= test_start)
        train_idx = train_idx[purge_mask]

        embargo_mask = (train_idx <= test_end) | (train_idx > test_end + embargo)
        train_idx = train_idx[embargo_mask]

        if len(train_idx) > 0:
            folds.append((train_idx, test_idx))

    return folds


def generate_folds(
    dates: list[date], config
) -> list[tuple[np.ndarray, np.ndarray]]:
    if config.quick:
        return generate_quick_folds(
            dates,
            n_test_groups=1,
            purge_gap=config.purge,
            embargo=config.embargo,
        )
    return generate_cpcv_folds(
        dates,
        n_groups=config.n_groups,
        n_test_groups=config.n_test_groups,
        purge_gap=config.purge,
        embargo=config.embargo,
    )
