"""
Repository layer for bank_rates table operations.

Responsibility: all DB reads/writes for BankRate. No business logic here.
"""

import logging
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.bank_rate import BankRate
from app.scrapers.base_scraper import LoanRateTier

logger = logging.getLogger(__name__)


class BankRateRepository:

    def __init__(self, db: Session) -> None:
        self._db = db

    def bulk_create(self, tiers: list[LoanRateTier]) -> list[BankRate]:
        """
        Insert a batch of scraped rate tiers.
        Each scrape run always inserts new rows — history is preserved.
        """
        records = [
            BankRate(
                bank_name=t.bank_name,
                tier_label=t.tier_label,
                min_amount=t.min_amount,
                max_amount=t.max_amount,
                sbr=t.sbr,
                spread=t.spread,
                effective_rate=t.effective_rate,
                rate_type=t.rate_type,
                source_url=t.source_url,
                scraped_at=t.scraped_at,
            )
            for t in tiers
        ]
        self._db.add_all(records)
        logger.debug("Queued %d BankRate rows for insert.", len(records))
        return records

    def get_latest(self, bank_name: str | None = None) -> list[BankRate]:
        """
        Return the most recent scrape snapshot per bank.

        Finds the latest scraped_at per bank first, then fetches all rows
        that match that timestamp — so a full tier set is always returned,
        not just one row per bank.

        Args:
            bank_name: Optional filter (case-insensitive). None = all banks.
        """
        # Sub-query: latest scraped_at per bank_name
        latest_subq = (
            select(
                BankRate.bank_name,
                func.max(BankRate.scraped_at).label("max_scraped_at"),
            )
            .group_by(BankRate.bank_name)
            .subquery()
        )

        stmt = (
            select(BankRate)
            .join(
                latest_subq,
                (BankRate.bank_name == latest_subq.c.bank_name)
                & (BankRate.scraped_at == latest_subq.c.max_scraped_at),
            )
            .order_by(BankRate.bank_name, BankRate.effective_rate)
        )

        if bank_name:
            stmt = stmt.where(
                func.lower(BankRate.bank_name) == bank_name.lower()
            )

        return list(self._db.execute(stmt).scalars().all())

    def get_history(
        self,
        bank_name: str | None = None,
        limit: int = 200,
    ) -> list[BankRate]:
        """
        Return all historical rate rows, newest first.

        Args:
            bank_name: Optional bank filter.
            limit:     Max rows to return (default 200).
        """
        stmt = (
            select(BankRate)
            .order_by(BankRate.scraped_at.desc(), BankRate.bank_name)
            .limit(limit)
        )
        if bank_name:
            stmt = stmt.where(func.lower(BankRate.bank_name) == bank_name.lower())

        return list(self._db.execute(stmt).scalars().all())
