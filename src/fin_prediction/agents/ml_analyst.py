"""ML Analyst Agent — uses trained machine learning models for signal generation.

Loads the latest serialized model binary for the ticker from research/experiments/,
computes current features using FeatureStore, calls model.predict_proba(),
and returns a structured AgentReport.
"""

import asyncio
import os
import pickle
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import structlog
from sqlalchemy import select

from fin_prediction.config.settings import Settings
from fin_prediction.data.models.ohlcv import OhlcvRow, GapStatus
from fin_prediction.data.storage.engine import get_session, get_sync_session
from fin_prediction.features.store import FeatureStore
from fin_prediction.orchestration.blackboard import AgentReport
from fin_prediction.orchestration.registry import register_agent

logger = structlog.get_logger("fin_prediction")


def _find_latest_model(ticker: str, base_dir: str = "research/experiments") -> Path | None:
    """Scan the experiments directory for the latest pickle file matching the ticker."""
    path = Path(base_dir)
    if not path.exists():
        return None
    pkl_files = list(path.glob("*.pkl"))
    if not pkl_files:
        return None
    
    # Filter files containing the ticker in their filename
    matching_files = [f for f in pkl_files if f"_{ticker}_" in f.name]
    if not matching_files:
        return None
        
    # Sort by modification time descending to get the latest
    matching_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return matching_files[0]


async def _analyze(ticker: str, as_of_date: date | None = None) -> AgentReport:
    """Async core of ML analyst: load model, fetch data, compute features, predict."""
    log = logger.bind(agent_id="ml_analyst", ticker=ticker, as_of_date=as_of_date)
    log.info("ml_analysis_start")

    # 1. Locate the latest trained model
    model_path = _find_latest_model(ticker)
    if not model_path:
        return AgentReport(
            agent_id="ml_analyst",
            direction="neutral",
            confidence=0.0,
            reasoning=f"No trained model found for {ticker} in research/experiments/.",
            disabled=True,
        )

    log.info("ml_model_found", path=str(model_path))

    try:
        # 2. Load model
        with open(model_path, "rb") as f:
            model = pickle.load(f)
    except Exception as exc:
        log.error("ml_model_load_failed", error=str(exc))
        return AgentReport(
            agent_id="ml_analyst",
            direction="neutral",
            confidence=0.0,
            reasoning=f"Failed to load model from {model_path}: {exc}",
            disabled=True,
        )

    # 3. Load historical OHLCV data to compute features
    # FeatureStore uses rolling window indicators, so we need enough history up to as_of_date
    try:
        async with get_session() as session:
            query = (
                select(OhlcvRow)
                .where(
                    OhlcvRow.ticker == ticker,
                    OhlcvRow.status == GapStatus.PRESENT,
                )
                .order_by(OhlcvRow.date)
            )
            if as_of_date is not None:
                query = query.where(OhlcvRow.date <= as_of_date)
                
            result = await session.execute(query)
            rows = result.scalars().all()
            
        if not rows:
            return AgentReport(
                agent_id="ml_analyst",
                direction="neutral",
                confidence=0.0,
                reasoning=f"No OHLCV price data available for {ticker}.",
                disabled=True,
            )

        data = [r.__dict__ for r in rows]
        for d in data:
            d.pop("_sa_instance_state", None)
        ohlcv_df = pd.DataFrame(data)
        ohlcv_df["date"] = pd.to_datetime(ohlcv_df["date"])

        # We need at least enough history (e.g. 50-200 days) to compute rolling features
        if len(ohlcv_df) < 50:
            return AgentReport(
                agent_id="ml_analyst",
                direction="neutral",
                confidence=0.0,
                reasoning=f"Insufficient history ({len(ohlcv_df)} days) to compute features.",
                disabled=True,
            )

        # 4. Build features
        store = FeatureStore()
        features_df = store.build_features(ticker, ohlcv_df)
        
        # Take the last row (corresponding to current or as_of_date)
        last_features = features_df.tail(1)
        
        # 5. Model prediction
        # Get features required by the model
        model_features = model.feature_names
        # Check if all required features exist
        missing = [col for col in model_features if col not in last_features.columns]
        if missing:
            # Reconstruct missing features as NaN or raise
            for col in missing:
                last_features[col] = np.nan
                
        X = last_features[model_features]
        
        # Call predict/predict_proba
        task_type = model.params.get("task", "classification")
        
        if task_type == "regression":
            pred_val = float(model.predict(X)[0])
            # For regression, confidence is the strength of return, direction is sign
            direction = "bullish" if pred_val > 0 else "bearish" if pred_val < 0 else "neutral"
            # Map regression output to a confidence metric between 0 and 1
            # Using 100 * tanh(pred_val / normalizer) is common, but let's use a standard mapping:
            confidence = float(np.minimum(1.0, np.abs(pred_val) / 0.05))
            reasoning = f"ML regression model ({model.name}) predicts return: {pred_val:.4%}"
        else:
            # Classification
            probs = model.predict_proba(X)[0]
            # Classes are likely {0, 1} or {-1, 0, 1}
            # For binary: prob[0] is class 0, prob[1] is class 1.
            # Let's map class 1 to bullish, class 0 to bearish.
            if len(probs) == 2:
                prob_bull = float(probs[1])
                prob_bear = float(probs[0])
                if prob_bull > 0.55:
                    direction = "bullish"
                    confidence = prob_bull
                elif prob_bear > 0.55:
                    direction = "bearish"
                    confidence = prob_bear
                else:
                    direction = "neutral"
                    confidence = max(prob_bull, prob_bear)
                reasoning = (
                    f"ML classifier ({model.name}) probabilities: "
                    f"Bullish={prob_bull:.2%}, Bearish={prob_bear:.2%}"
                )
            else:
                # Multiclass (e.g. tertiary {-1, 0, 1})
                # Typically index 0 is -1, index 1 is 0, index 2 is 1
                prob_bear = float(probs[0])
                prob_neut = float(probs[1])
                prob_bull = float(probs[2])
                
                if prob_bull > prob_bear and prob_bull > prob_neut:
                    direction = "bullish"
                    confidence = prob_bull
                elif prob_bear > prob_bull and prob_bear > prob_neut:
                    direction = "bearish"
                    confidence = prob_bear
                else:
                    direction = "neutral"
                    confidence = prob_neut
                    
                reasoning = (
                    f"ML classifier ({model.name}) probabilities: "
                    f"Bullish={prob_bull:.2%}, Bearish={prob_bear:.2%}, Neutral={prob_neut:.2%}"
                )

        report = AgentReport(
            agent_id="ml_analyst",
            direction=direction,
            confidence=confidence,
            reasoning=reasoning,
        )
        log.info("ml_analysis_complete", direction=direction, confidence=confidence)
        return report

    except Exception as exc:
        log.exception("ml_analysis_failed", error=str(exc))
        return AgentReport(
            agent_id="ml_analyst",
            direction="neutral",
            confidence=0.0,
            reasoning=f"Error executing ML analyst agent: {exc}",
            disabled=True,
        )


def ml_analyst(ticker: str, as_of_date: date | None = None) -> AgentReport:
    """Synchronous entry point used by the orchestration graph."""
    coro = _analyze(ticker, as_of_date=as_of_date)
    try:
        return asyncio.run(coro)
    except RuntimeError:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()


# Register the agent under the name "ml_analyst"
register_agent("ml_analyst", ml_analyst)
