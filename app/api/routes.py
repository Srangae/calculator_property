"""
Affordability API routes — HTTP layer only.

Responsibility:
    - Declare endpoints, HTTP methods, status codes, and response models.
    - Inject dependencies (DB session).
    - Translate domain exceptions into HTTP responses.
    - Delegate all business logic to AffordabilityService.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.affordability import AffordabilityRequest, AffordabilityResponse
from app.services.affordability_service import AffordabilityService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/affordability", tags=["Affordability"])


@router.post(
    "/calculate",
    response_model=AffordabilityResponse,
    status_code=status.HTTP_200_OK,
    summary="Calculate mortgage affordability",
    description=(
        "Accepts borrower income, existing debt, and property details. "
        "Returns monthly payment, DSR analysis, approval probability, "
        "stress-test results, and the maximum affordable property price."
    ),
)
def calculate_affordability(
    payload: AffordabilityRequest,
    db: Session = Depends(get_db),
) -> AffordabilityResponse:
    """
    POST /affordability/calculate

    Delegates the full calculation pipeline to AffordabilityService and
    maps any domain-level ValueError to HTTP 422.
    """
    try:
        service = AffordabilityService(db)
        return service.calculate(payload)
    except ValueError as exc:
        logger.warning("Domain validation error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
