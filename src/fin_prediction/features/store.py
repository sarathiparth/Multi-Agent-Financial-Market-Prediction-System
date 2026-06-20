from datetime import date
from typing import Protocol

import numpy as np
import pandas as pd
import structlog

from fin_prediction.features.technical import TechnicalFeatures
from fin_prediction.features.market import MarketFeatures
from fin_prediction.features.macro import MacroFeatures
from fin_prediction.features.cross_asset import CrossAssetFeatures
from fin_prediction.features.company import CompanyFeatures

logger = structlog.get_logger("fin_prediction")


class FeatureProvider(Protocol):
    def compute(self, ticker: str, df: pd.DataFrame, **kwargs) -> pd.DataFrame: ...


class FeatureStore:
    def __init__(self) -> None:
        self._providers: list[tuple[str, FeatureProvider]] = [
            ("technical", TechnicalFeatures()),
            ("market", MarketFeatures()),
            ("macro", MacroFeatures()),
            ("cross_asset", CrossAssetFeatures()),
            ("company", CompanyFeatures()),
        ]

    def register(self, name: str, provider: FeatureProvider) -> None:
        self._providers.append((name, provider))

    def build_features(
        self,
        ticker: str,
        ohlcv: pd.DataFrame,
        market_data: pd.DataFrame | None = None,
        macro_data: pd.DataFrame | None = None,
        company_data: pd.DataFrame | None = None,
        universe: list[str] | None = None,
    ) -> pd.DataFrame:
        result = ohlcv[["date"]].copy()
        result = result.set_index("date")

        kwargs = {
            "market_data": market_data,
            "macro_data": macro_data,
            "company_data": company_data,
            "universe": universe,
        }

        for name, provider in self._providers:
            try:
                features = provider.compute(ticker, ohlcv, **kwargs)
                if features is not None and not features.empty:
                    for col in features.columns:
                        result[f"{name}__{col}"] = features[col]
            except Exception:
                logger.exception("feature_provider_failed", provider=name, ticker=ticker)

        result = result.replace([np.inf, -np.inf], np.nan)
        logger.info("features_built", ticker=ticker, n_features=len(result.columns), n_rows=len(result))
        return result

    def get_feature_names(self, ticker: str, ohlcv: pd.DataFrame, **kwargs) -> list[str]:
        df = self.build_features(ticker, ohlcv, **kwargs)
        return list(df.columns)
