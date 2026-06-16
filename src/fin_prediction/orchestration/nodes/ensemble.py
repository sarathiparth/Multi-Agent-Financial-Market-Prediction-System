"""Ensemble Engine — weighted voting, correlation-penalized weights,
recommendation mapping, and audit trail generation."""

import asyncio
from datetime import datetime, timezone

import numpy as np
import structlog

from fin_prediction.orchestration.blackboard import EnsembleResult, PredictionBlackboard

logger = structlog.get_logger("fin_prediction")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

AUDIT_TRAIL_SCHEMA = "audit-trail/v1"
MAX_AUDIT_LENGTH = 50_000
_MAX_REASONING_CHARS = 200


# ---------------------------------------------------------------------------
# Pure functions — voting, recommendation, weights, correlation
# ---------------------------------------------------------------------------


def _compute_initial_weights(agent_ids: list[str]) -> dict[str, float]:
    """Return equal weight 1/N for N agent_ids (D-01).

    Args:
        agent_ids: List of agent identifiers.

    Returns:
        dict[str, float]: Agent_id → equal weight. Empty list → {}.
    """
    if not agent_ids:
        return {}
    weight = 1.0 / len(agent_ids)
    return {aid: weight for aid in agent_ids}


def _weighted_vote(
    reports: list,
    weights: dict[str, float],
) -> tuple[str, float]:
    """Accumulate direction weights, return (winner, avg_confidence) (D-03).

    Each agent's report.direction gets weights.get(agent.agent_id, 1/N) added.
    Sorted by weight descending. Tie rule (top 2 equal within 1e-9) → neutral.
    Empty reports → ("neutral", 0.0).

    Args:
        reports: List of AgentReport-like objects with agent_id, direction, confidence.
        weights: {agent_id: weight} mapping.

    Returns:
        Tuple of (winning_direction, average_confidence_of_winning_agents).
    """
    if not reports:
        return "neutral", 0.0

    # Accumulate weighted votes per direction
    direction_weights: dict[str, float] = {}
    for report in reports:
        w = weights.get(report.agent_id, 1.0 / max(len(reports), 1))
        direction_weights[report.direction] = (
            direction_weights.get(report.direction, 0.0) + w
        )

    # Sort by weight descending
    sorted_dirs = sorted(direction_weights.items(), key=lambda x: x[1], reverse=True)
    if not sorted_dirs:
        return "neutral", 0.0

    winner = sorted_dirs[0][0]
    winner_weight = sorted_dirs[0][1]

    # Tie check: second-place weight equals winner within 1e-9
    if len(sorted_dirs) > 1 and abs(sorted_dirs[1][1] - winner_weight) < 1e-9:
        return "neutral", 0.0

    # Average confidence of winning agents
    winning_reports = [r for r in reports if r.direction == winner]
    avg_conf = (
        sum(r.confidence for r in winning_reports) / len(winning_reports)
        if winning_reports
        else 0.0
    )

    return winner, avg_conf


def _map_recommendation(direction: str, avg_confidence: float) -> str:
    """Map direction + confidence to ordinal recommendation per D-12.

    Args:
        direction: One of "bullish", "bearish", "neutral".
        avg_confidence: Average confidence of winning agents (0.0–1.0).

    Returns:
        str: One of "strong_buy", "buy", "neutral", "sell", "strong_sell".
    """
    if direction == "bullish":
        if avg_confidence >= 0.8:
            return "strong_buy"
        elif avg_confidence >= 0.6:
            return "buy"
        else:
            return "neutral"
    elif direction == "bearish":
        if avg_confidence >= 0.8:
            return "strong_sell"
        elif avg_confidence >= 0.6:
            return "sell"
        else:
            return "neutral"
    else:  # neutral
        return "neutral"


def _confidence_score(avg_confidence: float) -> float:
    """Convert 0–1 average confidence to 0–100 score per D-13.

    Args:
        avg_confidence: Average confidence of winning agents (0.0–1.0).

    Returns:
        float: Score 0–100, rounded to 1 decimal place.
    """
    return round(avg_confidence * 100.0, 1)


def _signal_value(direction: str, confidence: float) -> float:
    """Encode direction as signed value × confidence per D-08.

    bullish → +1.0 * confidence; bearish → -1.0 * confidence; neutral → 0.0.

    Args:
        direction: One of "bullish", "bearish", "neutral".
        confidence: Confidence value (0.0–1.0).

    Returns:
        float: Signed signal strength.
    """
    if direction == "bullish":
        return 1.0 * confidence
    elif direction == "bearish":
        return -1.0 * confidence
    return 0.0  # neutral


def _compute_penalty_matrix(
    historical_signals: dict[str, list[float]],
    current_weights: dict[str, float],
) -> dict[str, float]:
    """Apply correlation penalty per agent pair per D-09.

    For each agent pair (i,j): adjusted_weight_i = weight_i × (1 - corr²).
    Result is normalized to sum to 1.0.

    Edge cases:
    - Fewer than 2 agent_ids → return current_weights unchanged.
    - Agents with < 2 data points or zero variance are skipped.
    - NaN correlation (constant vectors) treated as 0 → no penalty.
    - If all agents filtered → return current_weights.
    - Normalization of zero → return current_weights.

    Args:
        historical_signals: {agent_id: [signal_strength_per_cycle]}.
        current_weights: {agent_id: base_weight}.

    Returns:
        dict[str, float]: Adjusted weights with same keys as current_weights.
    """
    agent_ids = list(current_weights.keys())
    n = len(agent_ids)
    if n < 2:
        return dict(current_weights)

    # Build signal matrix, filtering agents with insufficient data
    signal_matrix: list[list[float]] = []
    valid_ids: list[str] = []
    for aid in agent_ids:
        signals = historical_signals.get(aid, [])
        if len(signals) >= 2 and np.nanstd(signals) > 1e-9:
            signal_matrix.append(signals)
            valid_ids.append(aid)

    if len(valid_ids) < 2:
        return dict(current_weights)

    # Trim all vectors to same minimum length
    min_len = min(len(s) for s in signal_matrix)
    signal_matrix = [s[:min_len] for s in signal_matrix]

    # Compute correlation matrix
    corr_matrix = np.corrcoef(signal_matrix)

    # Apply quadratic penalty per agent pair
    adjusted = dict(current_weights)
    for i, aid_i in enumerate(valid_ids):
        penalty_product = 1.0
        for j, aid_j in enumerate(valid_ids):
            if i != j:
                corr = corr_matrix[i, j]
                if not np.isnan(corr):
                    penalty_product *= 1.0 - corr**2
        adjusted[aid_i] = adjusted.get(aid_i, 0.0) * penalty_product

    # Normalize to sum to 1.0
    total = sum(adjusted.values())
    if total > 0:
        for aid in adjusted:
            adjusted[aid] /= total
    else:
        return dict(current_weights)

    return adjusted


# ---------------------------------------------------------------------------
# Historical signal fetch (async DB read)
# ---------------------------------------------------------------------------


async def _fetch_historical_signals(
    ticker: str, min_cycles: int = 20
) -> dict[str, list[float]]:
    """Fetch historical agent signal vectors from prediction_cycles table.

    Reads completed prediction cycle snapshots, extracts agent_reports,
    and builds signal strength vectors per agent.

    Args:
        ticker: Ticker symbol to query.
        min_cycles: Minimum completed cycles required (D-07).

    Returns:
        dict[str, list[float]] — {agent_id: [signal_per_cycle]}
        Empty dict if insufficient history (< min_cycles).
    """
    from fin_prediction.data.storage.engine import get_session
    from fin_prediction.orchestration.persistence import PredictionCycleRow
    from sqlalchemy import select

    async with get_session() as session:
        stmt = (
            select(PredictionCycleRow)
            .where(PredictionCycleRow.ticker == ticker)
            .order_by(PredictionCycleRow.created_at.asc())
        )
        result = await session.execute(stmt)
        rows = result.scalars().all()

    if len(rows) < min_cycles:
        logger.info(
            "insufficient_history",
            ticker=ticker,
            count=len(rows),
            required=min_cycles,
        )
        return {}

    signals: dict[str, list[float]] = {}
    for row in rows:
        snapshot = row.blackboard_snapshot
        reports = (
            snapshot.get("agent_reports", [])
            if isinstance(snapshot, dict)
            else []
        )
        for report in reports:
            aid = (
                report.get("agent_id", "unknown")
                if isinstance(report, dict)
                else "unknown"
            )
            direction = report.get("direction", "neutral")
            confidence = report.get("confidence", 0.0)
            signal = _signal_value(direction, confidence)
            if aid not in signals:
                signals[aid] = []
            signals[aid].append(signal)

    return signals


# ---------------------------------------------------------------------------
# Audit trail builder
# ---------------------------------------------------------------------------


def _build_audit_trail(
    ticker: str,
    cycle_id: str,
    agent_reports: list,
    weights: dict[str, float],
    weight_source: str,
    winning_direction: str,
    confidence_score: float,
    recommendation: str,
    warmup_info: str | None,
    warnings: list[str],
) -> str:
    """Build structured 7-section audit trail per D-15 through D-20.

    Sections: Header → Inputs → Agent Outputs → Aggregation →
    Conflict Resolution → Final Result → Warnings.

    Truncation order per D-20:
    1. Shorten agent reasoning from 200→100 chars
    2. Trim Warnings section (drop individual warnings)
    3. Truncate Agent Outputs section (with WARNING in Final Result)
    Aggregation math is NEVER truncated.

    Args:
        ticker: Stock ticker symbol.
        cycle_id: Unique prediction cycle identifier.
        agent_reports: List of AgentReport-like objects.
        weights: {agent_id: weight} mapping.
        weight_source: "static" or "optimized".
        winning_direction: Winning direction from weighted vote.
        confidence_score: 0–100 confidence score.
        recommendation: Ordinal recommendation label.
        warmup_info: Warm-up status string or None.
        warnings: List of warning strings.

    Returns:
        str: Complete audit trail, truncated to MAX_AUDIT_LENGTH if needed.
    """
    sections: list[str] = []

    # --- Header ---
    sections.append(f"=== {AUDIT_TRAIL_SCHEMA} ===")
    sections.append(f"Cycle: {cycle_id}")
    sections.append(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    sections.append("")

    # --- Inputs (D-18: ticker included) ---
    sections.append("--- Inputs ---")
    sections.append(f"Ticker: {ticker}")
    sections.append(f"Agents: {len(agent_reports)}")
    sections.append("")

    # --- Agent Outputs (D-17: per-agent detail, alphabetical by agent_id) ---
    sections.append("--- Agent Outputs ---")
    sorted_reports = sorted(agent_reports, key=lambda r: r.agent_id)
    for report in sorted_reports:
        summary = report.reasoning[:_MAX_REASONING_CHARS]
        sections.append(
            f"  Agent: {report.agent_id} | "
            f"Direction: {report.direction} | "
            f"Confidence: {report.confidence:.2f} | "
            f"Latency: {getattr(report, 'latency_ms', 'N/A')}ms | "
            f"Reasoning: {summary}..."
        )
    sections.append("")

    # --- Aggregation ---
    sections.append("--- Aggregation ---")
    sections.append(f"Weight source: {weight_source}")
    for aid, w in sorted(weights.items()):
        sections.append(f"  {aid}: {w:.3f}")
    if warmup_info:
        sections.append(f"  {warmup_info}")
    sections.append("")

    # --- Conflict Resolution ---
    sections.append("--- Conflict Resolution ---")
    all_directions = set(r.direction for r in agent_reports)
    if len(all_directions) > 1:
        sections.append(
            f"  Conflicting directions detected: {', '.join(sorted(all_directions))}"
        )
        sections.append(f"  Resolved by weighted vote: {winning_direction} prevails")
    else:
        sections.append("  No conflict — all agents agree on direction")
    sections.append("")

    # --- Final Result ---
    sections.append("--- Final Result ---")
    sections.append(f"Direction: {winning_direction}")
    sections.append(f"Confidence: {confidence_score:.1f}/100")
    sections.append(f"Recommendation: {recommendation}")
    sections.append("")

    # --- Warnings ---
    sections.append("--- Warnings ---")
    if warnings:
        for w in warnings:
            sections.append(f"  [WARN] {w}")
    else:
        sections.append("  None")

    result = "\n".join(sections)

    # Truncation per D-20
    if len(result) > MAX_AUDIT_LENGTH:
        truncated = _truncate_audit(
            result,
            MAX_AUDIT_LENGTH,
            agent_reports,
            ticker,
            cycle_id,
            weights,
            weight_source,
            winning_direction,
            confidence_score,
            recommendation,
            warmup_info,
            warnings,
        )
        return truncated

    return result


def _truncate_audit(
    full_result: str,
    max_len: int,
    agent_reports: list,
    ticker: str,
    cycle_id: str,
    weights: dict,
    weight_source: str,
    winning_direction: str,
    confidence_score: float,
    recommendation: str,
    warmup_info: str | None,
    warnings: list[str],
) -> str:
    """Progressive truncation: reasoning→100, then drop warnings, then truncate agent outputs."""
    _CHARS = 100

    # Pass 1: rebuild with reasoning shortened to 100 chars
    sections: list[str] = []
    sections.append(f"=== {AUDIT_TRAIL_SCHEMA} ===")
    sections.append(f"Cycle: {cycle_id}")
    sections.append(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    sections.append("")
    sections.append("--- Inputs ---")
    sections.append(f"Ticker: {ticker}")
    sections.append(f"Agents: {len(agent_reports)}")
    sections.append("")
    sections.append("--- Agent Outputs ---")
    for report in sorted(agent_reports, key=lambda r: r.agent_id):
        summary = report.reasoning[:_CHARS]
        sections.append(
            f"  Agent: {report.agent_id} | "
            f"Direction: {report.direction} | "
            f"Confidence: {report.confidence:.2f} | "
            f"Reasoning: {summary}..."
        )
    sections.append("")
    sections.append("--- Aggregation ---")
    sections.append(f"Weight source: {weight_source}")
    for aid, w in sorted(weights.items()):
        sections.append(f"  {aid}: {w:.3f}")
    if warmup_info:
        sections.append(f"  {warmup_info}")
    sections.append("")
    sections.append("--- Conflict Resolution ---")
    all_directions = set(r.direction for r in agent_reports)
    if len(all_directions) > 1:
        sections.append("  Conflicting directions detected")
        sections.append(f"  Resolved: {winning_direction} prevails")
    else:
        sections.append("  No conflict")
    sections.append("")
    sections.append("--- Final Result ---")
    sections.append(f"Direction: {winning_direction}")
    sections.append(f"Confidence: {confidence_score:.1f}/100")
    sections.append(f"Recommendation: {recommendation}")
    sections.append("")

    result = "\n".join(sections)
    if len(result) <= max_len:
        return result

    # Pass 2: drop warnings section entirely
    sections_list = [s for s in result.split("\n") if not s.startswith("  [WARN]")]
    result = "\n".join(sections_list)
    if len(result) <= max_len:
        return result

    # Pass 3: truncate from agent outputs onward
    cutoff = result.index("--- Agent Outputs ---")
    preserved = result[:cutoff]
    trimmed = result[cutoff:]
    available = max_len - len(preserved) - 200  # 200 buffer for markers
    if available > 0:
        preserved += "\n[TRUNCATED — remaining sections shown partially]\n"
        preserved += trimmed[:available]
    return preserved[:max_len]


# ---------------------------------------------------------------------------
# Stub — ensemble_node rewritten in Plan 03
# ---------------------------------------------------------------------------


def ensemble_node(state: PredictionBlackboard) -> dict:
    """Stub: combine agent reports into ensemble result.

    Phase 5 (Ensemble Engine) replaces this with real logic.

    Args:
        state: Current PredictionBlackboard state.

    Returns:
        Dict with ensemble_result set to a neutral default.
    """
    logger.info("ensemble_node_stub", agent_count=len(state.agent_reports))
    return {
        "ensemble_result": EnsembleResult(
            recommendation="neutral",
            confidence_score=0.0,
            audit_trail="Stub: Phase 5 implements ensemble logic",
        ),
    }


# ensemble_node rewritten in Plan 03 — the pure functions above are wired there.
