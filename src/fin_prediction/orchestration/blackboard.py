"""PredictionBlackboard: shared graph state for prediction cycles.

Defines the Pydantic models that serve as both the LangGraph state
schema and the shared communication bus (hub-and-spoke, D-10).

Sub-models follow D-07 (typed Pydantic sub-models) and D-08
(AgentReport signal structure) from CONTEXT.md.
"""

from datetime import date
from typing import Annotated, Literal, operator

from pydantic import BaseModel, Field


class AgentReport(BaseModel):
    """Report from a single analyst agent (D-08).

    Frozen model — agent reports are immutable once created.
    String fields have max_length constraints per V5 input validation.
    """

    model_config = {"frozen": True}

    agent_id: str = Field(max_length=64, description="Unique agent identifier")
    direction: Literal["bullish", "bearish", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(max_length=10000, description="Free-text reasoning supporting the signal")
    disabled: bool = Field(
        default=False,
        description="True when the agent produced no usable signal (e.g. missing API key).",
    )


class EnsembleResult(BaseModel):
    """Result from the ensemble engine — weighted vote with correlation penalty and audit trail."""

    recommendation: Literal["strong_sell", "sell", "neutral", "buy", "strong_buy"] = "neutral"
    direction: Literal["bullish", "bearish", "neutral"] = Field(
        default="neutral",
        description="Winning directional signal from the ensemble",
    )
    confidence_score: float = Field(ge=0.0, le=100.0, default=0.0)
    weights: dict[str, float] = Field(
        default_factory=dict,
        description="Agent weights used for this ensemble run",
    )
    weight_source: Literal["static", "static_with_penalty", "optimized"] = Field(
        default="static",
        description="Source of weight values — static (1/N), static_with_penalty (correlation-adjusted), or optimized via triple hold-out",
    )
    audit_trail: str = Field(default="", max_length=50000)


class RiskAssessment(BaseModel):
    """Risk metrics for the prediction (Phase 6, stub for now)."""

    volatility: float = 0.0
    value_at_risk: float = 0.0
    position_size_pct: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Fraction of portfolio allocated"
    )
    position_size: str = Field(default="", max_length=500)


class PredictionBlackboard(BaseModel):
    """Graph state for prediction cycles.

    Serves as both the LangGraph state schema and the shared
    communication bus between nodes (hub-and-spoke, D-10).

    Fields that are written by parallel branches use Annotated with
    operator.add as the reducer to prevent overwrite (Pitfall 2 from
    RESEARCH.md).
    """

    ticker: str = Field(min_length=1, max_length=10)
    cycle_id: str = Field(default="", max_length=64)
    as_of_date: date | None = None
    market_data_loaded: bool = False
    predicted_direction: Literal["bullish", "bearish", "neutral"] | None = None

    # Agent reports collected via fan-out (parallel writes need reducer)
    agent_reports: Annotated[list[AgentReport], operator.add] = Field(
        default_factory=list,
        description="Reports from all analyst agents in this cycle",
    )

    # Debate history (V1: simple list, D-09)
    debate_history: Annotated[list[str], operator.add] = Field(
        default_factory=list,
    )

    # Downstream results — these are written by single nodes, no reducer needed
    ensemble_result: EnsembleResult = Field(default_factory=EnsembleResult)
    risk_assessment: RiskAssessment = Field(default_factory=RiskAssessment)

    # Error handling
    error: str | None = None
