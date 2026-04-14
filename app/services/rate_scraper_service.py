"""
Rate Scraper Service — orchestration layer.

Responsibility:
    - Call ScraperService to collect live rates from bank websites.
    - Persist results via BankRateRepository.
    - Return a structured summary for the API layer.

This class knows nothing about HTTP.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.repositories.bank_rate_repository import BankRateRepository
from app.schemas.bank_rate import BankRateResponse, ScrapeResultResponse
from app.scrapers.scraper_service import ScraperService

logger = logging.getLogger(__name__)


class RateScraperService:

    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = BankRateRepository(db)

    def scrape_and_store(self) -> ScrapeResultResponse:
        """
        Trigger a full scrape run across all registered banks and persist
        every collected tier to the database.

        Returns:
            ScrapeResultResponse with counts, bank names, and any errors.
        """
        logger.info("Rate scrape run initiated.")
        run_started_at = datetime.now(timezone.utc)

        tiers, errors = ScraperService().run_all()

        saved_records = []
        if tiers:
            saved_records = self._repo.bulk_create(tiers)
            # Session commits via get_db() after the request completes

        banks_scraped = sorted({t.bank_name for t in tiers})

        logger.info(
            "Rate scrape run finished — %d tiers saved, %d banks scraped, %d errors.",
            len(saved_records),
            len(banks_scraped),
            len(errors),
        )

        return ScrapeResultResponse(
            total_tiers_saved=len(saved_records),
            banks_scraped=banks_scraped,
            banks_failed=errors,
            scraped_at=run_started_at,
        )

    def get_latest_rates(self, bank_name: str | None = None) -> list[BankRateResponse]:
        """
        Fetch the most recent scraped rates from the DB.

        Args:
            bank_name: Optional filter. Pass None to get all banks.
        """
        records = self._repo.get_latest(bank_name=bank_name)
        return [BankRateResponse.model_validate(r) for r in records]

    def get_rate_history(
        self,
        bank_name: str | None = None,
        limit: int = 200,
    ) -> list[BankRateResponse]:
        """
        Fetch historical rate records (newest first).
        """
        records = self._repo.get_history(bank_name=bank_name, limit=limit)
        return [BankRateResponse.model_validate(r) for r in records]
