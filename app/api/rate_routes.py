"""
Bank rate API routes — HTTP layer only.

Endpoints:
    POST /rates/scrape
        Triggers a live scrape of all registered bank websites and persists
        the collected rates to the database. Returns a run summary.
        ⚠ This is a slow endpoint (~30–90 s) — call it on-demand only.

    GET /rates/housing-loans
        Returns the latest scraped rates from the DB.
        Optional query param: ?bank=cimb

    GET /rates/housing-loans/history
        Returns all historical rate rows, newest first.
        Optional query params: ?bank=cimb&limit=100
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.bank_rate import BankRateResponse, ScrapeResultResponse
from app.services.rate_scraper_service import RateScraperService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rates", tags=["Bank Rates"])


@router.post(
    "/scrape",
    response_model=ScrapeResultResponse,
    status_code=status.HTTP_200_OK,
    summary="Trigger a live bank rate scrape",
    description=(
        "Navigates to each registered bank's rate page, extracts loan tier "
        "data, and persists every row to the database. "
        "**Slow endpoint — expect 30–90 seconds.** "
        "Call from an admin panel or scheduled job, not from user-facing flows."
    ),
)
def trigger_scrape(db: Session = Depends(get_db)) -> ScrapeResultResponse:
    try:
        return RateScraperService(db).scrape_and_store()
    except Exception as exc:
        logger.error("Scrape endpoint error: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scrape failed: {exc}",
        )


@router.get(
    "/housing-loans",
    response_model=list[BankRateResponse],
    status_code=status.HTTP_200_OK,
    summary="Get latest housing loan rates",
    description=(
        "Returns the most recent scraped rate tier for each bank. "
        "Filter by bank name with ?bank=cimb (case-insensitive)."
    ),
)
def get_latest_rates(
    bank: str | None = Query(
        default=None,
        description="Filter by bank name, e.g. 'cimb', 'maybank', 'public bank'",
    ),
    db: Session = Depends(get_db),
) -> list[BankRateResponse]:
    rates = RateScraperService(db).get_latest_rates(bank_name=bank)
    if not rates:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No rate data found. Run POST /rates/scrape first.",
        )
    return rates


@router.get(
    "/housing-loans/history",
    response_model=list[BankRateResponse],
    status_code=status.HTTP_200_OK,
    summary="Get historical housing loan rates",
    description="Returns all stored rate rows, newest first. Useful for tracking rate changes.",
)
def get_rate_history(
    bank: str | None = Query(default=None, description="Optional bank name filter"),
    limit: int = Query(default=200, ge=1, le=1000, description="Max rows to return"),
    db: Session = Depends(get_db),
) -> list[BankRateResponse]:
    return RateScraperService(db).get_rate_history(bank_name=bank, limit=limit)
