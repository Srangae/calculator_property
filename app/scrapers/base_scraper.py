"""
Abstract base scraper and shared data model.

Every bank scraper inherits BaseBankScraper and implements scrape().
All utility methods for parsing percentages and loan amount ranges live
here so bank-specific scrapers stay focused on their own page structure.
"""

import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class LoanRateTier:
    """
    Normalised representation of a single loan tier from any bank.

    sbr and spread are nullable because some banks only publish the
    all-in effective rate without splitting out the base rate and margin.
    """

    bank_name: str
    tier_label: str                     # Raw label, e.g. "Up to RM 200,000"
    min_amount: float | None            # Lower bound of the loan tier
    max_amount: float | None            # Upper bound (None = no ceiling)
    sbr: float | None                   # Standard Base Rate (%)
    spread: float | None                # Bank's margin over SBR (%)
    effective_rate: float               # SBR + spread — the headline rate (%)
    rate_type: str                      # "variable" or "fixed"
    source_url: str
    scraped_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class BaseBankScraper(ABC):
    """
    Contract every bank scraper must satisfy.

    Subclasses set bank_name and url as class attributes, then implement
    scrape() with page-specific parsing logic. All shared parsing
    utilities are provided here.
    """

    bank_name: str
    url: str

    @abstractmethod
    def scrape(self) -> list[LoanRateTier]:
        """
        Navigate to the bank's rate page and return normalised tiers.
        Raises an exception on hard failure; returns [] if no data found.
        """

    # ── Shared parsing utilities ─────────────────────────────────────────────

    @staticmethod
    def _clean_rate(text: str) -> float | None:
        """
        Extract a float percentage from strings like '2.75%', '2.75 %',
        or a bare '2.75'.  Returns None if no numeric match is found.
        """
        match = re.search(r"(\d{1,2}\.\d{1,4})", text.strip())
        return float(match.group(1)) if match else None

    @staticmethod
    def _parse_tier_amounts(text: str) -> tuple[float | None, float | None]:
        """
        Infer min/max loan amounts from a tier label string.

        Handles patterns common across Malaysian bank websites:
            "Up to RM 200,000"          → (None, 200_000)
            "RM 200,001 – RM 350,000"   → (200_001, 350_000)
            "Above RM 500,000"          → (500_000, None)
            "< RM200k"                  → (None, 200_000)
            "> RM500k"                  → (500_000, None)
        """
        # Normalise shorthand: "200k" → "200000"
        normalised = re.sub(
            r"([\d,]+(?:\.\d+)?)\s*[kK]",
            lambda m: str(int(float(m.group(1).replace(",", "")) * 1_000)),
            text,
        )

        amounts = [
            float(m.replace(",", ""))
            for m in re.findall(r"RM\s*([\d,]+)", normalised, re.IGNORECASE)
        ]

        text_upper = text.upper()

        if any(kw in text_upper for kw in ["UP TO", "BELOW", "NOT EXCEEDING", "LESS THAN", "<"]):
            return (None, amounts[0]) if amounts else (None, None)

        if any(kw in text_upper for kw in ["ABOVE", "OVER", "EXCEEDING", "MORE THAN", ">"]):
            return (amounts[0], None) if amounts else (None, None)

        if len(amounts) >= 2:
            return (min(amounts), max(amounts))

        if len(amounts) == 1:
            return (None, amounts[0])

        return (None, None)

    @staticmethod
    def _extract_all_tables(page_content: str) -> list[list[list[str]]]:
        """
        Pull every <table> from raw HTML and return as a 3-level list:
            tables → rows → cells  (all strings, whitespace-stripped)

        Used as a lightweight fallback when Playwright locators are slow.
        """
        table_pattern = re.compile(r"<table[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
        row_pattern = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
        cell_pattern = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
        tag_pattern = re.compile(r"<[^>]+>")

        result = []
        for table_m in table_pattern.finditer(page_content):
            rows = []
            for row_m in row_pattern.finditer(table_m.group(1)):
                cells = [
                    tag_pattern.sub("", c.group(1)).strip()
                    for c in cell_pattern.finditer(row_m.group(1))
                ]
                if any(cells):
                    rows.append(cells)
            if rows:
                result.append(rows)
        return result
