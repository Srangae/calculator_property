"""
Public Bank (PBB) Home Loan rate scraper.

Source URL:
    https://www.pbebank.com/Personal-Banking/Loans-Financing/
    Residential-Property-Financing/HomeSmart.aspx

Page structure:
    Public Bank's property financing page typically shows rates in an
    HTML table or definition list. The page may use ASP.NET WebForms
    (.aspx) with minimal JavaScript — making it relatively straightforward
    to parse once the DOM is loaded.

    NOTE: If the page URL or structure changes, update `url` here and
    adjust `_detect_columns()` to match the new header labels.

Strategy:
    1. Load page with Playwright.
    2. Extract all tables via JS evaluate.
    3. Identify rate table by header keywords.
    4. Parse each row into LoanRateTier.
    5. Text fallback if no table structure is found.
"""

import logging
from datetime import datetime, timezone

from playwright.sync_api import sync_playwright

from app.scrapers.base_scraper import BaseBankScraper, LoanRateTier

logger = logging.getLogger(__name__)

_RATE_KEYWORDS = {"SBR", "BR", "RATE", "INTEREST", "SPREAD", "EFFECTIVE", "LOAN", "AMOUNT", "FINANCING"}


class PublicBankScraper(BaseBankScraper):
    bank_name = "Public Bank"
    url = (
        "https://www.pbebank.com/Personal-Banking/Loans-Financing/"
        "Residential-Property-Financing/HomeSmart.aspx"
    )

    def scrape(self) -> list[LoanRateTier]:
        logger.info("[PublicBank] Starting scrape → %s", self.url)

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
                page.wait_for_timeout(2_500)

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
                    logger.info("[PublicBank] Parsed %d tiers via table strategy.", len(tiers))
                    return tiers

                # Public Bank may also present rates in definition lists (<dl>)
                # or styled <div> blocks — try those too before full text scan
                tiers = self._parse_definition_lists(page)
                if tiers:
                    logger.info("[PublicBank] Parsed %d tiers via definition-list strategy.", len(tiers))
                    return tiers

                logger.warning("[PublicBank] Structured strategies failed — trying text fallback.")
                body_text = page.inner_text("body")
                tiers = self._parse_text_fallback(body_text)
                logger.info("[PublicBank] Text fallback produced %d tiers.", len(tiers))
                return tiers

            except Exception as exc:
                logger.error("[PublicBank] Scrape failed: %s", exc, exc_info=True)
                raise
            finally:
                browser.close()

    # ── Private helpers ───────────────────────────────────────────────────────

    def _parse_rate_tables(self, raw_tables: list[dict]) -> list[LoanRateTier]:
        scraped_at = datetime.now(timezone.utc)
        tiers: list[LoanRateTier] = []

        for table in raw_tables:
            headers: list[str] = [h.upper() for h in table.get("headers", [])]
            rows: list[list[str]] = table.get("rows", [])

            if not headers and rows:
                headers = [c.upper() for c in rows[0]]
                rows = rows[1:]

            if not any(kw in " ".join(headers) for kw in _RATE_KEYWORDS):
                continue

            col = self._detect_columns(headers)
            logger.debug("[PublicBank] Matched table — column map: %s", col)

            for row in rows:
                if not row or len(row) < 2:
                    continue
                tier = self._row_to_tier(row, col, scraped_at)
                if tier:
                    tiers.append(tier)

        return tiers

    @staticmethod
    def _detect_columns(headers: list[str]) -> dict[str, int]:
        col: dict[str, int] = {}
        for i, h in enumerate(headers):
            if any(kw in h for kw in ["LOAN", "AMOUNT", "FINANCING", "RANGE", "FACILITY"]):
                col.setdefault("tier", i)
            elif "EFFECTIVE" in h or "ALL-IN" in h or "ELR" in h:
                col["effective"] = i
            elif "SPREAD" in h or "MARGIN" in h or "ABOVE" in h:
                col.setdefault("spread", i)
            elif "SBR" in h or "BR" in h or ("BASE" in h and "RATE" in h):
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

    def _parse_definition_lists(self, page) -> list[LoanRateTier]:
        """
        Some PBB pages use <dl>/<dt>/<dd> or labelled <div> pairs instead
        of <table>. This strategy extracts text from those patterns.
        """
        import re

        scraped_at = datetime.now(timezone.utc)
        tiers: list[LoanRateTier] = []

        try:
            items: list[dict] = page.evaluate(
                """() => Array.from(document.querySelectorAll('dl')).map(dl => ({
                    terms: Array.from(dl.querySelectorAll('dt')).map(d => d.innerText.trim()),
                    defs:  Array.from(dl.querySelectorAll('dd')).map(d => d.innerText.trim())
                }))"""
            )
        except Exception:
            return []

        for item in items:
            terms = item.get("terms", [])
            defs = item.get("defs", [])
            combined = " ".join(terms + defs)

            has_amount = bool(re.search(r"RM\s*[\d,]+", combined, re.IGNORECASE))
            percentages = re.findall(r"\d+\.\d+\s*%?", combined)

            if not has_amount or not percentages:
                continue

            effective_rate = self._clean_rate(percentages[-1])
            if effective_rate is None:
                continue

            tiers.append(
                LoanRateTier(
                    bank_name=self.bank_name,
                    tier_label=combined[:120],
                    min_amount=None,
                    max_amount=None,
                    sbr=None,
                    spread=None,
                    effective_rate=effective_rate,
                    rate_type="variable",
                    source_url=self.url,
                    scraped_at=scraped_at,
                )
            )

        return tiers

    def _parse_text_fallback(self, text: str) -> list[LoanRateTier]:
        import re

        scraped_at = datetime.now(timezone.utc)
        tiers: list[LoanRateTier] = []
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

        for line in lines:
            has_amount = bool(re.search(r"RM\s*[\d,]+", line, re.IGNORECASE))
            percentages = re.findall(r"\d+\.\d+\s*%?", line)
            if not has_amount or not percentages:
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
