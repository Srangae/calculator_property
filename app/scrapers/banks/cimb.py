"""
CIMB Property Loan rate scraper.

Source URL:
    https://www.cimb.com.my/en/personal/help-support/rates-charges/
    interest-rates-charges/interest-rates/property-loan.html

Page structure (as of 2025):
    A static HTML table with columns:
        Loan Amount | SBR (%) | Spread (%) | Effective Rate (%)

Strategy:
    1. Load page with Playwright (needed for cookie banners / lazy load).
    2. Dump all tables via JS evaluate — clean and fast.
    3. Find the table whose headers mention SBR / Rate / Loan.
    4. Parse each data row into a LoanRateTier.
    5. If no table matches, fall back to full-text regex scan.
"""

import logging
from datetime import datetime, timezone

from playwright.sync_api import sync_playwright

from app.scrapers.base_scraper import BaseBankScraper, LoanRateTier

logger = logging.getLogger(__name__)

# Keywords that identify rate-related table headers
_RATE_KEYWORDS = {"SBR", "RATE", "INTEREST", "SPREAD", "EFFECTIVE", "LOAN", "AMOUNT", "FINANCING"}


class CIMBScraper(BaseBankScraper):
    bank_name = "CIMB"
    url = (
        "https://www.cimb.com.my/en/personal/help-support/rates-charges/interest-rates-charges/interest-rates/property-loan.html"
        "interest-rates-charges/interest-rates/property-loan.html"
    )

    def scrape(self) -> list[LoanRateTier]:
        logger.info("[CIMB] Starting scrape → %s", self.url)

        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
            )
            ctx = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                locale="en-MY",
            )
            page = ctx.new_page()

            try:
                page.goto(self.url, wait_until="domcontentloaded", timeout=30_000)
                # Extra wait — CIMB's page has a cookie consent overlay that
                # shifts DOM nodes after initial load
                page.wait_for_timeout(3_000)

                # ── Strategy 1: structured table extraction via JS ────────────
                raw_tables: list[dict] = page.evaluate(
                    """() => Array.from(document.querySelectorAll('table')).map(t => ({
                        headers: Array.from(t.querySelectorAll('th'))
                                      .map(h => h.innerText.trim()),
                        rows:    Array.from(t.querySelectorAll('tr')).map(tr =>
                                     Array.from(tr.querySelectorAll('td, th'))
                                          .map(c => c.innerText.trim())
                                 )
                    }))"""
                )

                tiers = self._parse_rate_tables(raw_tables)
                if tiers:
                    logger.info("[CIMB] Parsed %d tiers via table strategy.", len(tiers))
                    return tiers

                # ── Strategy 2: regex on visible body text ────────────────────
                logger.warning("[CIMB] Table strategy returned 0 tiers — trying text fallback.")
                body_text = page.inner_text("body")
                tiers = self._parse_text_fallback(body_text)
                logger.info("[CIMB] Text fallback produced %d tiers.", len(tiers))
                return tiers

            except Exception as exc:
                logger.error("[CIMB] Scrape failed: %s", exc, exc_info=True)
                raise
            finally:
                browser.close()

    # ── Private helpers ───────────────────────────────────────────────────────

    def _parse_rate_tables(self, raw_tables: list[dict]) -> list[LoanRateTier]:
        scraped_at = datetime.now(timezone.utc)
        tiers: list[LoanRateTier] = []

        for table in raw_tables:
            headers: list[str] = [h.upper() for h in table.get("headers", [])]

            # If <th> tags are absent, treat the first row as headers
            rows: list[list[str]] = table.get("rows", [])
            if not headers and rows:
                headers = [c.upper() for c in rows[0]]
                rows = rows[1:]

            # Skip tables unrelated to loan rates
            if not any(kw in " ".join(headers) for kw in _RATE_KEYWORDS):
                continue

            col = self._detect_columns(headers)
            logger.debug("[CIMB] Matched table — column map: %s", col)

            for row in rows:
                if not row or len(row) < 2:
                    continue
                tier = self._row_to_tier(row, col, scraped_at)
                if tier:
                    tiers.append(tier)

        return tiers

    @staticmethod
    def _detect_columns(headers: list[str]) -> dict[str, int]:
        """
        Map semantic column names to their index positions.
        Handles variations in CIMB's column naming across page updates.
        """
        col: dict[str, int] = {}
        for i, h in enumerate(headers):
            if any(kw in h for kw in ["LOAN", "AMOUNT", "FINANCING", "RANGE"]):
                col.setdefault("tier", i)
            elif "EFFECTIVE" in h:
                col["effective"] = i
            elif "SPREAD" in h or "MARGIN" in h:
                col.setdefault("spread", i)
            elif "SBR" in h or ("BASE" in h and "RATE" in h) or h.strip() == "BR":
                col.setdefault("sbr", i)
        return col

    def _row_to_tier(
        self,
        cells: list[str],
        col: dict[str, int],
        scraped_at: datetime,
    ) -> LoanRateTier | None:
        tier_idx = col.get("tier", 0)
        eff_idx = col.get("effective")

        if eff_idx is None or eff_idx >= len(cells):
            return None

        effective_rate = self._clean_rate(cells[eff_idx])
        if effective_rate is None:
            return None

        tier_label = cells[tier_idx] if tier_idx < len(cells) else "—"
        sbr_idx = col.get("sbr")
        spread_idx = col.get("spread")

        sbr = self._clean_rate(cells[sbr_idx]) if sbr_idx is not None and sbr_idx < len(cells) else None
        spread = self._clean_rate(cells[spread_idx]) if spread_idx is not None and spread_idx < len(cells) else None

        # Back-calculate the missing component when only two of three are present
        if sbr and effective_rate and spread is None:
            spread = round(effective_rate - sbr, 4)
        elif spread and effective_rate and sbr is None:
            sbr = round(effective_rate - spread, 4)

        min_amt, max_amt = self._parse_tier_amounts(tier_label)

        return LoanRateTier(
            bank_name=self.bank_name,
            tier_label=tier_label,
            min_amount=min_amt,
            max_amount=max_amt,
            sbr=sbr,
            spread=spread,
            effective_rate=effective_rate,
            rate_type="variable",
            source_url=self.url,
            scraped_at=scraped_at,
        )

    def _parse_text_fallback(self, text: str) -> list[LoanRateTier]:
        """
        Last-resort: scan visible page text for lines that look like
        rate rows (contain an RM amount and at least one percentage).

        This is intentionally loose — better to return noisy data that
        the user can review than to silently return nothing.
        """
        import re

        scraped_at = datetime.now(timezone.utc)
        tiers: list[LoanRateTier] = []

        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

        for line in lines:
            has_amount = bool(re.search(r"RM\s*[\d,]+", line, re.IGNORECASE))
            percentages = re.findall(r"\d+\.\d+\s*%?", line)
            if not has_amount or len(percentages) < 1:
                continue

            effective_rate = self._clean_rate(percentages[-1])
            if effective_rate is None:
                continue

            sbr = self._clean_rate(percentages[0]) if len(percentages) >= 2 else None
            spread = self._clean_rate(percentages[1]) if len(percentages) >= 3 else None

            min_amt, max_amt = self._parse_tier_amounts(line)

            tiers.append(
                LoanRateTier(
                    bank_name=self.bank_name,
                    tier_label=line[:120],
                    min_amount=min_amt,
                    max_amount=max_amt,
                    sbr=sbr,
                    spread=spread,
                    effective_rate=effective_rate,
                    rate_type="variable",
                    source_url=self.url,
                    scraped_at=scraped_at,
                )
            )

        return tiers
