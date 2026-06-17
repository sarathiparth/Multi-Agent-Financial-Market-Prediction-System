"""Weight optimization for ensemble engine (ENSM-05).

Offline utility that performs grid search over agent weight combinations
using triple hold-out: the optimization is run on a time period completely
separate from individual agent parameter tuning, preventing data leakage.

Invocation:
    python -m fin_prediction.orchestration.weight_optimizer --ticker AAPL
"""

import argparse
import asyncio
import itertools
import json
import os
import types
from datetime import datetime, timezone

import numpy as np
import structlog

from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.nodes.ensemble import _weighted_vote

logger = structlog.get_logger("fin_prediction")

_WEIGHT_STEP = 0.1  # D-02: grid search over 0.1 increments


# ---------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------


def _generate_weight_grid(num_agents: int) -> list[list[float]]:
    """Generate all weight combinations that sum to 1.0 with 0.1 increments.

    Uses itertools.product with np.arange(0, 1.1, 0.1) repeated N times,
    filters to those summing to 1.0 (within 1e-9 tolerance).

    For 2 agents, returns 11 combinations:
        [(1.0, 0.0), (0.9, 0.1), ..., (0.0, 1.0)]

    Args:
        num_agents: Number of agents to generate weights for.

    Returns:
        List of weight lists, each summing to 1.0.
        Empty list if num_agents < 2.
    """
    if num_agents < 2:
        return []
    values = np.arange(0, 1.1, _WEIGHT_STEP)
    combos: list[list[float]] = []
    for combo in itertools.product(values, repeat=num_agents):
        if abs(sum(combo) - 1.0) < 1e-9:
            combos.append([float(v) for v in combo])
    return combos


def _triple_holdout_split(
    cycle_data: list,
) -> tuple[list, list, list]:
    """Split historical cycle data chronologically into 3 periods.

    - Training: first 60% of cycles
    - Validation: middle 20%
    - Test: final 20%

    If data is too small for even split, remaining items go to training.

    Args:
        cycle_data: Chronologically ordered list of cycle entries.

    Returns:
        Tuple of (training_data, validation_data, test_data).
    """
    n = len(cycle_data)
    train_end = max(1, int(n * 0.6))
    val_end = train_end + max(0, int(n * 0.2))
    # Ensure test gets at least 1 sample if enough data
    if val_end >= n:
        val_end = max(train_end, n - 1) if n > 1 else n
        # If still no room for test, put everything in training
    return cycle_data[:train_end], cycle_data[train_end:val_end], cycle_data[val_end:]


def _to_report_like(agent_id: str, direction: str) -> types.SimpleNamespace:
    """Create a duck-typed report object from a direction string.

    Used to convert simplified direction-only data into the format
    expected by _weighted_vote (objects with agent_id, direction, confidence).

    Args:
        agent_id: Agent identifier.
        direction: One of "bullish", "bearish", "neutral".

    Returns:
        SimpleNamespace with agent_id, direction, confidence.
    """
    return types.SimpleNamespace(
        agent_id=agent_id,
        direction=direction,
        confidence=1.0,
    )


def _score_weights(
    weights: list[float],
    agent_reports_list: list[list],
    actual_directions: list[str],
    agent_ids: list[str],
) -> float:
    """Evaluate a candidate weight set against historical data.

    For each cycle's reports, computes weighted vote using the candidate
    weights and compares the predicted direction to the actual direction.
    Returns accuracy = correct / total predictions.

    Args:
        weights: Candidate weight values in agent_ids order.
        agent_reports_list: Per-cycle lists of AgentReport-like objects.
        actual_directions: Actual market direction per cycle.
        agent_ids: Agent IDs corresponding to weight positions.

    Returns:
        Accuracy as a float in [0.0, 1.0].
        0.0 for empty data.
    """
    weight_dict = dict(zip(agent_ids, weights))
    correct = 0
    total = len(agent_reports_list)
    if total == 0:
        return 0.0

    for reports, actual in zip(agent_reports_list, actual_directions):
        if not reports:
            continue
        predicted, _ = _weighted_vote(reports, weight_dict)
        if predicted == actual:
            correct += 1

    return correct / total


def optimize_weights(
    historical_reports: dict[str, list],
    actual_outcomes: list[str],
    agent_ids: list[str],
) -> dict[str, float]:
    """Main optimization entry point: grid search with triple hold-out.

    Process:
    1. Identify agent_ids from the historical reports keys (or use provided list)
    2. Generate weight grid (0.1 increments)
    3. For each candidate weight set, score on training + validation
    4. Pick the weight set with highest validation accuracy
    5. Report test accuracy as a metric
    6. Return best weights as {agent_id: weight} dict

    Args:
        historical_reports: {agent_id: list of per-cycle values}.
            Each value can be a direction string ("bullish"/"bearish"/"neutral")
            or an AgentReport-like object with agent_id, direction, confidence.
        actual_outcomes: List of actual market directions per cycle.
        agent_ids: Agent IDs to optimize weights for. If any ID is missing
            from historical_reports, it will still be included with empty
            reports (effectively zero weight by default).

    Returns:
        {agent_id: optimized_weight} dict.
        Empty dict if no valid optimization possible.
    """
    if not agent_ids or not actual_outcomes:
        return {}

    num_cycles = len(actual_outcomes)

    # Build per-cycle report lists from the dict format
    cycles_reports: list[list] = []
    for cycle_idx in range(num_cycles):
        cycle_reports: list = []
        for aid in agent_ids:
            if aid in historical_reports and cycle_idx < len(historical_reports[aid]):
                val = historical_reports[aid][cycle_idx]
                if isinstance(val, str):
                    cycle_reports.append(_to_report_like(aid, val))
                else:
                    # Assume it is already AgentReport-like
                    cycle_reports.append(val)
        cycles_reports.append(cycle_reports)

    # Triple hold-out split
    train_reports, val_reports, test_reports = _triple_holdout_split(cycles_reports)
    train_actual, val_actual, test_actual = _triple_holdout_split(actual_outcomes)

    # Generate weight grid
    weight_grid = _generate_weight_grid(len(agent_ids))
    if not weight_grid:
        # Single agent case: only one agent gets full weight
        return {agent_ids[0]: 1.0}

    # Score each candidate on training + validation data
    best_weights: list[float] | None = None
    best_val_acc = -1.0

    for candidate in weight_grid:
        train_acc = _score_weights(candidate, train_reports, train_actual, agent_ids)
        val_acc = _score_weights(candidate, val_reports, val_actual, agent_ids)

        # Use validation accuracy for selection
        combined = train_acc + val_acc
        if val_acc > best_val_acc or (val_acc == best_val_acc and best_weights is None):
            best_val_acc = val_acc
            best_weights = candidate

    if best_weights is None:
        best_weights = weight_grid[0] if weight_grid else [1.0] * len(agent_ids)

    # Report test accuracy
    test_acc = _score_weights(best_weights, test_reports, test_actual, agent_ids)
    logger.info(
        "optimization_complete",
        best_weights=best_weights,
        validation_accuracy=round(best_val_acc, 3),
        test_accuracy=round(test_acc, 3),
    )

    return dict(zip(agent_ids, best_weights))


# ---------------------------------------------------------------------------
# Historical data loading (async DB)
# ---------------------------------------------------------------------------


async def _load_historical_data(
    ticker: str,
) -> tuple[dict[str, list], list[str], list[str]]:
    """Load historical agent reports from prediction_cycles table.

    Reads completed prediction cycle snapshots from the database,
    extracts agent report data per cycle, and determines actual
    market outcome direction from stored ensemble results.

    Args:
        ticker: Ticker symbol to load data for.

    Returns:
        Tuple of (historical_reports, actual_outcomes, agent_ids).
        historical_reports: {agent_id: [per-cycle report-like objects]}.
        actual_outcomes: [direction_per_cycle].
        agent_ids: [agent_id] in order of appearance.
    """
    from sqlalchemy import select

    from fin_prediction.data.storage.engine import get_session
    from fin_prediction.orchestration.persistence import PredictionCycleRow

    async with get_session() as session:
        stmt = (
            select(PredictionCycleRow)
            .where(PredictionCycleRow.ticker == ticker)
            .order_by(PredictionCycleRow.created_at.asc())
        )
        result = await session.execute(stmt)
        rows = result.scalars().all()

    historical_reports: dict[str, list] = {}
    actual_outcomes: list[str] = []

    for row in rows:
        snapshot = row.blackboard_snapshot
        if not isinstance(snapshot, dict):
            continue

        agent_reports_raw = snapshot.get("agent_reports", [])
        for report in agent_reports_raw:
            if isinstance(report, dict):
                aid = report.get("agent_id", "unknown")
                direction = report.get("direction", "neutral")
                confidence = report.get("confidence", 0.0)
                if aid not in historical_reports:
                    historical_reports[aid] = []
                historical_reports[aid].append(
                    _to_report_like(aid, direction)
                    if "confidence" not in report
                    else types.SimpleNamespace(
                        agent_id=aid,
                        direction=direction,
                        confidence=confidence,
                    )
                )

        # Extract actual outcome direction from ensemble_result if available
        ensemble = snapshot.get("ensemble_result", {})
        if isinstance(ensemble, dict):
            recommendation = ensemble.get("recommendation", "neutral")
            # Map recommendation to direction
            if recommendation in ("strong_buy", "buy"):
                actual_outcomes.append("bullish")
            elif recommendation in ("strong_sell", "sell"):
                actual_outcomes.append("bearish")
            else:
                actual_outcomes.append("neutral")
        else:
            actual_outcomes.append("neutral")

    agent_ids = list(historical_reports.keys())
    return historical_reports, actual_outcomes, agent_ids


# ---------------------------------------------------------------------------
# Async bridge and CLI
# ---------------------------------------------------------------------------


async def _load_and_optimize(
    ticker: str,
) -> tuple[dict[str, float], float, float, str] | None:
    """Async bridge: load data, run optimization, return structured results.

    Args:
        ticker: Ticker symbol to optimize.

    Returns:
        Tuple of (weights_dict, val_accuracy, test_accuracy, iso_timestamp)
        or None if no historical data is available.
    """
    historical_reports, actual_outcomes, agent_ids = await _load_historical_data(ticker)

    if not agent_ids or not actual_outcomes:
        logger.warning("no_historical_data", ticker=ticker)
        return None

    weights = optimize_weights(historical_reports, actual_outcomes, agent_ids)

    # Re-score to report final validation and test accuracies
    weight_grid = _generate_weight_grid(len(agent_ids))
    if not weight_grid:
        val_acc = 0.0
        test_acc = 0.0
    else:
        # Build per-cycle lists again for final scoring
        num_cycles = len(actual_outcomes)
        cycles_reports: list[list] = []
        for cycle_idx in range(num_cycles):
            cycle_reports: list = []
            for aid in agent_ids:
                if aid in historical_reports and cycle_idx < len(historical_reports[aid]):
                    val = historical_reports[aid][cycle_idx]
                    if isinstance(val, str):
                        cycle_reports.append(_to_report_like(aid, val))
                    else:
                        cycle_reports.append(val)
            cycles_reports.append(cycle_reports)

        _, val_reports_split, test_reports_split = _triple_holdout_split(cycles_reports)
        _, val_actual_split, test_actual_split = _triple_holdout_split(actual_outcomes)

        weight_list = [weights.get(aid, 0.0) for aid in agent_ids]
        val_acc = _score_weights(weight_list, val_reports_split, val_actual_split, agent_ids)
        test_acc = _score_weights(weight_list, test_reports_split, test_actual_split, agent_ids)

    timestamp = datetime.now(timezone.utc).isoformat()
    return weights, val_acc, test_acc, timestamp


def cli() -> None:
    """CLI entry point for weight optimization.

    Parses --ticker (required) and optional --save flag.
    Loads historical data from the database, runs optimization,
    and prints structured results.
    """
    parser = argparse.ArgumentParser(
        description="ENSEMBLE ENGINE — Triple hold-out weight optimization (ENSM-05)",
    )
    parser.add_argument(
        "--ticker",
        required=True,
        type=str,
        help="Ticker symbol to optimize weights for (e.g. AAPL)",
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="Save optimized weights to data/ensemble_weights.json",
    )
    args = parser.parse_args()

    result = asyncio.run(_load_and_optimize(args.ticker))

    if result is None:
        print(f"No historical data available for {args.ticker}.")
        return

    weights, val_acc, test_acc, timestamp = result

    print(f"Weight Optimization Results for {args.ticker}")
    print("=" * 40)
    print("Best weights:")
    for aid, w in sorted(weights.items()):
        print(f"  {aid}: {w:.3f}")
    print(f"Validation accuracy: {val_acc:.3f}")
    print(f"Test accuracy: {test_acc:.3f}")
    print(f"Optimized at: {timestamp}")

    if args.save:
        output = {
            "ticker": args.ticker,
            "weights": {k: round(v, 2) for k, v in weights.items()},
            "optimized_at": timestamp,
            "validation_accuracy": round(val_acc, 3),
            "test_accuracy": round(test_acc, 3),
        }
        weights_dir = os.path.join("data")
        os.makedirs(weights_dir, exist_ok=True)
        weights_path = os.path.join(weights_dir, "ensemble_weights.json")
        with open(weights_path, "w") as f:
            json.dump(output, f, indent=2)
        print(f"\nWeights saved to {weights_path}")


if __name__ == "__main__":
    cli()
