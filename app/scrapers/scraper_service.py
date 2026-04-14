"""
Scraper orchestrator.

Runs every registered bank scraper in sequence. A single bank failing
does NOT stop the others — the error is logged and an empty result is
returned for that bank so downstream code always gets a consistent list.
"""

import logging

from app.scrapers.banks.cimb import CIMBScraper
from app.scrapers.banks.maybank import MaybankScraper
from app.scrapers.banks.public_bank import PublicBankScraper
from app.scrapers.base_scraper import BaseBankScraper, LoanRateTier

logger = logging.getLogger(__name__)

# ── Registry — add new bank scrapers here only ───────────────────────────────
REGISTERED_SCRAPERS: list[type[BaseBankScraper]] = [
    CIMBScraper,
    MaybankScraper,
    PublicBankScraper,
]


class ScraperService:
    """
    Iterates all registered scrapers and aggregates their results.

    Usage:
        results, errors = ScraperService().run_all()
    """

    def run_all(self) -> tuple[list[LoanRateTier], dict[str, str]]:
        """
        Execute every registered scraper.

        Returns:
            tiers:  All successfully scraped LoanRateTier objects.
            errors: Mapping of bank_name → error message for any failures.
        """
        all_tiers: list[LoanRateTier] = []
        errors: dict[str, str] = {}

        for scraper_cls in REGISTERED_SCRAPERS:
            scraper = scraper_cls()
            try:
                tiers = scraper.scrape()
                logger.info(
                    "Scraper [%s] completed — %d tiers collected.",
                    scraper.bank_name,
                    len(tiers),
                )
                all_tiers.extend(tiers)
            except Exception as exc:
                logger.error(
                    "Scraper [%s] failed: %s",
                    scraper.bank_name,
                    exc,
                    exc_info=True,
                )
                errors[scraper.bank_name] = str(exc)

        logger.info(
            "Scrape run complete — %d total tiers, %d bank(s) failed.",
            len(all_tiers),
            len(errors),
        )
        return all_tiers, errors
