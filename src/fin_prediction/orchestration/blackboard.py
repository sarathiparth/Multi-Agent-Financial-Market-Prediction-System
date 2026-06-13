"""PredictionBlackboard: shared graph state for prediction cycles.

Defines the Pydantic models that serve as both the LangGraph state
schema and the shared communication bus (hub-and-spoke, D-10).

Sub-models follow D-07 (typed Pydantic sub-models) and D-08
(AgentReport signal structure) from CONTEXT.md.
"""

from typing import Annotated, Literal, operator

from pydantic import BaseModel, Field


class AgentReport(BaseModel):
    """Report from a single analyst agent (D-08).

    Frozen model — agent reports are immutable once created.
    """

    model_config = {"frozen": True}

    agent_id: str
    direction: Literal["bullish", "bearish", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


class EnsembleResult(BaseModel):
    """Result from the ensemble engine (Phase 5, stub for now)."""

    recommendation: Literal["strong_sell", "sell", "neutral", "buy", "strong_buy"] = "neutral"
    confidence_score: float = Field(ge=0.0, le=100.0, default=0.0)
    audit_trail: str = ""


class RiskAssessment(BaseModel):
    """Risk metrics for the prediction (Phase 6, stub for now)."""

    volatility: float = 0.0
    value_at_risk: float = 0.0
    position_size: str = ""


class PredictionBlackboard(BaseModel):
    """Graph state for prediction cycles.

    Serves as both the LangGraph state schema and the shared
    communication bus between nodes (hub-and-spoke, D-10).

    Fields that are written by parallel branches use Annotated with
    operator.add as the reducer to prevent overwrite (Pitfall 2 from
    RESEARCH.md).
    """

    ticker: str
    cycle_id: str = ""
    market_data_loaded: bool = False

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
