"""
Maybank Home Loan rate scraper.

Source URL:
    https://www.maybank2u.com.my/maybank2u/malaysia/en/personal/rates/
    home_loan_rates.page

Page structure:
    Maybank renders rate tables via JavaScript. The page contains a
    tabbed layout — one tab per loan product (e.g. MaxHome, FlexiMortgage).
    Each tab holds an HTML table with columns:
        Loan Amount | BR / SBR (%) | Spread (%) | Effective Lending Rate (%)

    NOTE: If Maybank redesigns their page, update `url` and re-test.
    The column-detection logic is intentionally flexible to survive minor
    header text changes.

Strategy:
    1. Load page, wait for JS tabs to render.
    2. Iterate all tabs — click each to expose its table.
    3. Extract tables via JS evaluate.
    4. Parse every rate table found.
    5. Text fallback if no structured tables are detected.
"""

import logging
from datetime import datetime, timezone

from playwright.sync_api import sync_playwright

from app.scrapers.base_scraper import BaseBankScraper, LoanRateTier

logger = logging.getLogger(__name__)

_RATE_KEYWORDS = {"SBR", "BR", "RATE", "INTEREST", "SPREAD", "EFFECTIVE", "LOAN", "AMOUNT"}


class MaybankScraper(BaseBankScraper):
    bank_name = "Maybank"
    url = (
        "https://www.maybank2u.com.my/maybank2u/malaysia/en/personal/rates/home_loan_rates.page"
        "rates/home_loan_rates.page"
    )

    def scrape(self) -> list[LoanRateTier]:
        logger.info("[Maybank] Starting scrape → %s", self.url)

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
                page.wait_for_timeout(4_000)  # Maybank's JS is heavier than CIMB's

                # ── Attempt to click through all tab panels ───────────────────
                # Maybank groups products into tabs; inactive tabs have hidden
                # tables. Clicking each tab forces their content into the DOM.
                tab_selectors = [
                    "[role='tab']",
                    ".tab-item",
                    ".nav-tab",
                    "li[class*='tab']",
                ]
                for selector in tab_selectors:
                    tabs = page.locator(selector).all()
                    if tabs:
                        for tab in tabs:
                            try:
                                tab.click(timeout=2_000)
                                page.wait_for_timeout(500)
                            except Exception:
                                pass  # non-clickable element — skip
                        break

                # ── Extract all tables ────────────────────────────────────────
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
                    logger.info("[Maybank] Parsed %d tiers via table strategy.", len(tiers))
                    return tiers

                logger.warning("[Maybank] Table strategy returned 0 tiers — trying text fallback.")
                body_text = page.inner_text("body")
                tiers = self._parse_text_fallback(body_text)
                logger.info("[Maybank] Text fallback produced %d tiers.", len(tiers))
                return tiers

            except Exception as exc:
                logger.error("[Maybank] Scrape failed: %s", exc, exc_info=True)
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
            logger.debug("[Maybank] Matched table — column map: %s", col)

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
            if any(kw in h for kw in ["LOAN", "AMOUNT", "FINANCING", "RANGE"]):
                col.setdefault("tier", i)
            elif "EFFECTIVE" in h or "ELR" in h or "EIR" in h:
                col["effective"] = i
            elif "SPREAD" in h or "MARGIN" in h:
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
