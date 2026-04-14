"""
SQLAlchemy ORM model for scraped bank housing loan rates.
"""

from datetime import datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class BankRate(Base):
    """
    Stores every scraped loan rate tier from every bank.

    Each scrape run inserts new rows — history is preserved so you can
    track how rates change over time. Use the `scraped_at` column to
    query the latest snapshot per bank.
    """

    __tablename__ = "bank_rates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # ── Bank & tier identity ──────────────────────────────────────────────────
    bank_name: Mapped[str] = mapped_column(String(100), nullable=False)
    tier_label: Mapped[str] = mapped_column(String(300), nullable=False)

    # ── Loan amount bounds (MYR) ──────────────────────────────────────────────
    min_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_amount: Mapped[float | None] = mapped_column(Float, nullable=True)

    # ── Rate components ───────────────────────────────────────────────────────
    sbr: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="Standard Base Rate (%)"
    )
    spread: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="Bank margin above SBR (%)"
    )
    effective_rate: Mapped[float] = mapped_column(
        Float, nullable=False, comment="All-in rate shown to borrower (%)"
    )

    # ── Metadata ──────────────────────────────────────────────────────────────
    rate_type: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="variable"
    )
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    scraped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Composite index — speeds up "latest rates per bank" queries
    __table_args__ = (
        Index("ix_bank_rates_bank_scraped", "bank_name", "scraped_at"),
    )

    def __repr__(self) -> str:
        return (
            f"<BankRate bank={self.bank_name!r} tier={self.tier_label!r} "
            f"effective={self.effective_rate}%>"
        )
