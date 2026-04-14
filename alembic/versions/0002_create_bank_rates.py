"""create bank_rates table

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-12 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bank_rates",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("bank_name", sa.String(100), nullable=False),
        sa.Column("tier_label", sa.String(300), nullable=False),
        sa.Column("min_amount", sa.Float(), nullable=True),
        sa.Column("max_amount", sa.Float(), nullable=True),
        sa.Column("sbr", sa.Float(), nullable=True, comment="Standard Base Rate (%)"),
        sa.Column("spread", sa.Float(), nullable=True, comment="Bank margin above SBR (%)"),
        sa.Column("effective_rate", sa.Float(), nullable=False, comment="All-in borrower rate (%)"),
        sa.Column("rate_type", sa.String(50), nullable=False, server_default="variable"),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("scraped_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    # Individual index for fast per-bank queries
    op.create_index("ix_bank_rates_id", "bank_rates", ["id"])
    # Composite index for "latest rates per bank" pattern
    op.create_index("ix_bank_rates_bank_scraped", "bank_rates", ["bank_name", "scraped_at"])


def downgrade() -> None:
    op.drop_index("ix_bank_rates_bank_scraped", table_name="bank_rates")
    op.drop_index("ix_bank_rates_id", table_name="bank_rates")
    op.drop_table("bank_rates")
