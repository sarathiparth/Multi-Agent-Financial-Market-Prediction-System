"""Domain exception hierarchy for the fin_prediction application."""


class FinPredictionError(Exception):
    """Base exception for all fin_prediction domain errors."""


class DataSourceError(FinPredictionError):
    """Raised when a data source fetch fails (e.g., yfinance API error)."""


class DatabaseError(FinPredictionError):
    """Raised when a database operation fails."""


class ConfigurationError(FinPredictionError):
    """Raised when configuration loading or validation fails."""


class IngestionError(FinPredictionError):
    """Raised when the ingestion pipeline encounters a failure."""
