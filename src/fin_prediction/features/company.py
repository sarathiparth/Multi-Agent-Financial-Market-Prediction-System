import numpy as np
import pandas as pd
import structlog

logger = structlog.get_logger("fin_prediction")


class CompanyFeatures:
    def __init__(self) -> None:
        pass

    def compute(self, ticker: str, df: pd.DataFrame, **kwargs) -> pd.DataFrame:
        company_data = kwargs.get("company_data")
        features: dict[str, np.ndarray] = {}
        n = len(df)
        dates = pd.to_datetime(df["date"]) if "date" in df.columns else df.index

        if company_data is None or ticker not in company_data:
            features["earnings_surprise"] = np.full(n, np.nan)
            features["earnings_surprise_ma"] = np.full(n, np.nan)
            features["revenue_growth_yoy"] = np.full(n, np.nan)
            features["eps_growth_yoy"] = np.full(n, np.nan)
            features["analyst_revision"] = np.full(n, np.nan)
            features["analyst_revision_direction"] = np.full(n, np.nan)
            features["earnings_momentum"] = np.full(n, np.nan)
            features["days_since_earnings"] = np.full(n, np.nan)
            return pd.DataFrame(features, index=df.index)

        cd = company_data[ticker]

        earnings_dates = pd.to_datetime(cd.get("earnings_dates", []))
        earnings_surprises = cd.get("earnings_surprises", [])
        if len(earnings_dates) > 0 and len(earnings_surprises) == len(earnings_dates):
            surprise_series = pd.Series(
                earnings_surprises, index=earnings_dates
            ).sort_index()
            mapped = surprise_series.reindex(dates, method="ffill")
            features["earnings_surprise"] = mapped.values

            ma = surprise_series.rolling(4, min_periods=1).mean()
            mapped_ma = ma.reindex(dates, method="ffill")
            features["earnings_surprise_ma"] = mapped_ma.values
        else:
            features["earnings_surprise"] = np.full(n, np.nan)
            features["earnings_surprise_ma"] = np.full(n, np.nan)

        revenue_dates = pd.to_datetime(cd.get("revenue_dates", []))
        revenue_growth = cd.get("revenue_growth", [])
        if len(revenue_dates) > 0 and len(revenue_growth) == len(revenue_dates):
            rev_series = pd.Series(revenue_growth, index=revenue_dates).sort_index()
            mapped = rev_series.reindex(dates, method="ffill")
            features["revenue_growth_yoy"] = mapped.values
        else:
            features["revenue_growth_yoy"] = np.full(n, np.nan)

        eps_dates = pd.to_datetime(cd.get("eps_dates", []))
        eps_growth = cd.get("eps_growth", [])
        if len(eps_dates) > 0 and len(eps_growth) == len(eps_dates):
            eps_series = pd.Series(eps_growth, index=eps_dates).sort_index()
            mapped = eps_series.reindex(dates, method="ffill")
            features["eps_growth_yoy"] = mapped.values
        else:
            features["eps_growth_yoy"] = np.full(n, np.nan)

        revision_dates = pd.to_datetime(cd.get("revision_dates", []))
        revisions = cd.get("estimate_revisions", [])
        if len(revision_dates) > 0 and len(revisions) == len(revision_dates):
            rev_series = pd.Series(revisions, index=revision_dates).sort_index()
            mapped = rev_series.reindex(dates, method="ffill")
            features["analyst_revision"] = mapped.values
            features["analyst_revision_direction"] = np.where(
                np.isnan(mapped.values), np.nan,
                np.where(mapped.values > 0, 1.0, np.where(mapped.values < 0, -1.0, 0.0)),
            )
        else:
            features["analyst_revision"] = np.full(n, np.nan)
            features["analyst_revision_direction"] = np.full(n, np.nan)

        surprise_vals = features["earnings_surprise"]
        revision_vals = features["analyst_revision"]
        with np.errstate(invalid="ignore"):
            momentum = np.where(
                ~np.isnan(surprise_vals) & ~np.isnan(revision_vals),
                0.6 * np.sign(surprise_vals) + 0.4 * np.sign(revision_vals),
                np.nan,
            )
        features["earnings_momentum"] = momentum

        if len(earnings_dates) > 0:
            last_earnings = pd.Series(earnings_dates).sort_values()
            days_since = np.full(n, np.nan)
            for i, d in enumerate(dates):
                past = last_earnings[last_earnings <= d]
                if len(past) > 0:
                    days_since[i] = (d - past.iloc[-1]).days
            features["days_since_earnings"] = days_since
        else:
            features["days_since_earnings"] = np.full(n, np.nan)

        return pd.DataFrame(features, index=df.index)
