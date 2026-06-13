"""SQLAlchemy declarative Base for all database models.

Provides the Base class that all ORM models inherit from.
No metadata naming convention — keep defaults for migration clarity.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all fin_prediction database models.

    All ORM models (OhlcvRow, IndicatorRow, etc.) inherit from this class.
    No naming convention is applied — column and constraint names use
    explicit definitions for migration clarity.
    """

    pass
