"""Create market_data and indicators hypertables

Revision ID: 0001
Revises: None
Create Date: 2026-06-13

Creates:
- market_data hypertable with OHLCV data (7 data columns + available_at + status)
- indicators hypertable with technical indicators (wide schema, 31 columns)

Both tables use composite primary key (date, ticker) per TimescaleDB
requirement that the partition column is part of any unique/PK constraint.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create both hypertables and convert them to TimescaleDB hypertables."""

    # --- market_data hypertable ---
    op.create_table(
        "market_data",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("open", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False),
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "status",
            sa.Enum(
                "present",
                "weekend",
                "holiday",
                "source_unavailable",
                "data_gap",
                name="gap_status",
            ),
            nullable=False,
            server_default="present",
        ),
        sa.PrimaryKeyConstraint("date", "ticker"),
        comment="OHLCV market data with point-in-time integrity",
    )

    # Convert to TimescaleDB hypertable
    op.execute(
        "SELECT create_hypertable('market_data', by_range('date', INTERVAL '7 days'), "
        "if_not_exists => TRUE)"
    )

    # --- indicators hypertable ---
    op.create_table(
        "indicators",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("ticker", sa.String(10), nullable=False),
        sa.Column("rsi", sa.Float(), nullable=True),
        sa.Column("macd", sa.Float(), nullable=True),
        sa.Column("macd_signal", sa.Float(), nullable=True),
        sa.Column("macd_hist", sa.Float(), nullable=True),
        sa.Column("roc", sa.Float(), nullable=True),
        sa.Column("cci", sa.Float(), nullable=True),
        sa.Column("williams_r", sa.Float(), nullable=True),
        sa.Column("sma_20", sa.Float(), nullable=True),
        sa.Column("ema_20", sa.Float(), nullable=True),
        sa.Column("adx", sa.Float(), nullable=True),
        sa.Column("bb_upper", sa.Float(), nullable=True),
        sa.Column("bb_middle", sa.Float(), nullable=True),
        sa.Column("bb_lower", sa.Float(), nullable=True),
        sa.Column("atr", sa.Float(), nullable=True),
        sa.Column("keltner_upper", sa.Float(), nullable=True),
        sa.Column("keltner_lower", sa.Float(), nullable=True),
        sa.Column("obv", sa.Float(), nullable=True),
        sa.Column("vwap", sa.Float(), nullable=True),
        sa.Column("stoch_k", sa.Float(), nullable=True),
        sa.Column("stoch_d", sa.Float(), nullable=True),
        sa.Column("ichimoku_tenkan", sa.Float(), nullable=True),
        sa.Column("ichimoku_kijun", sa.Float(), nullable=True),
        sa.Column("ichimoku_senkou_a", sa.Float(), nullable=True),
        sa.Column("ichimoku_senkou_b", sa.Float(), nullable=True),
        sa.Column("ichimoku_chikou", sa.Float(), nullable=True),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("date", "ticker"),
        comment="Technical indicators — wide schema, one row per ticker per day",
    )

    # Convert to TimescaleDB hypertable
    op.execute(
        "SELECT create_hypertable('indicators', by_range('date', INTERVAL '7 days'), "
        "if_not_exists => TRUE)"
    )


def downgrade() -> None:
    """Drop both hypertables."""
    op.drop_table("indicators")
    op.drop_table("market_data")

    # Drop the enum type created during upgrade
    op.execute("DROP TYPE IF EXISTS gap_status")
