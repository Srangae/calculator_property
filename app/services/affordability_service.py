"""
Affordability Service — orchestration layer.

Responsibility:
    - Coordinate all affordability calculation modules in the correct order.
    - Build and return the AffordabilityResponse.
    - Delegate audit log persistence to LogRepository.

This layer knows nothing about HTTP (no Request/Response objects, no
status codes). That concern stays in routes.py.
"""

import logging

from sqlalchemy.orm import Session

from app.affordability.calculator import (
    calculate_loan_amount,
    calculate_max_affordable_price,
    calculate_monthly_payment,
)
from app.affordability.dsr import calculate_dsr, get_dsr_status
from app.affordability.eligibility import get_approval_probability, get_risk_level
from app.affordability.stress_test import run_stress_test
from app.repositories.log_repository import LogRepository
from app.schemas.affordability import AffordabilityRequest, AffordabilityResponse, StressTestResult

logger = logging.getLogger(__name__)


class AffordabilityService:
    """
    Orchestrates the full affordability analysis for a given borrower profile.

    Usage:
        service = AffordabilityService(db)
        response = service.calculate(payload)
    """

    def __init__(self, db: Session) -> None:
        self._db = db
        self._log_repo = LogRepository(db)

    def calculate(self, payload: AffordabilityRequest) -> AffordabilityResponse:
        """
        Run the full affordability pipeline and persist an audit log.

        Steps:
            1. Derive loan principal from property price and downpayment.
            2. Calculate base monthly instalment (reducing balance formula).
            3. Compute DSR and classify its risk band.
            4. Determine approval probability and consumer-facing risk level.
            5. Run interest-rate stress test at +1% and +2%.
            6. Reverse-calculate the maximum affordable property price.
            7. Assemble the response object.
            8. Persist the request/response pair as an audit log entry.

        Args:
            payload: Validated AffordabilityRequest from the API layer.

        Returns:
            AffordabilityResponse with all computed fields.

        Raises:
            ValueError: Propagated from calculation modules for invalid inputs.
                        The API layer (routes.py) maps this to HTTP 422.
        """
        logger.info(
            "Affordability calculation started: price=%.2f income=%.2f rate=%.4f tenure=%d",
            payload.property_price,
            payload.monthly_income,
            payload.interest_rate,
            payload.tenure_years,
        )

        # ── Step 1: Principal ────────────────────────────────────────────────
        principal = calculate_loan_amount(
            property_price=payload.property_price,
            downpayment_rate=payload.downpayment_rate,
        )

        # ── Step 2: Monthly payment ──────────────────────────────────────────
        monthly_payment = calculate_monthly_payment(
            principal=principal,
            annual_interest_rate=payload.interest_rate,
            tenure_years=payload.tenure_years,
        )

        # ── Step 3: DSR ──────────────────────────────────────────────────────
        dsr = calculate_dsr(
            monthly_income=payload.monthly_income,
            existing_commitments=payload.existing_commitments,
            monthly_payment=monthly_payment,
        )
        dsr_status = get_dsr_status(dsr)

        # ── Step 4: Eligibility ──────────────────────────────────────────────
        approval_probability = get_approval_probability(dsr)
        risk_level = get_risk_level(dsr)

        # ── Step 5: Stress test ──────────────────────────────────────────────
        stress = run_stress_test(
            principal=principal,
            annual_interest_rate=payload.interest_rate,
            tenure_years=payload.tenure_years,
        )

        # ── Step 6: Max affordable price ─────────────────────────────────────
        max_affordable_price = calculate_max_affordable_price(
            monthly_income=payload.monthly_income,
            existing_commitments=payload.existing_commitments,
            annual_interest_rate=payload.interest_rate,
            tenure_years=payload.tenure_years,
            downpayment_rate=payload.downpayment_rate,
        )

        # ── Step 7: Build response ───────────────────────────────────────────
        response = AffordabilityResponse(
            monthly_payment=monthly_payment,
            dsr=dsr,
            dsr_status=dsr_status.value,
            approval_probability=approval_probability.value,
            risk_level=risk_level.value,
            max_affordable_price=max_affordable_price,
            stress_test=StressTestResult(
                plus_1_percent=stress["plus_1_percent"],
                plus_2_percent=stress["plus_2_percent"],
            ),
        )

        # ── Step 8: Audit log ────────────────────────────────────────────────
        self._log_repo.create(
            request_payload=payload.model_dump(),
            response_payload=response.model_dump(),
        )

        logger.info(
            "Affordability calculation complete: monthly_payment=%.2f dsr=%.4f "
            "status=%s probability=%s",
            monthly_payment, dsr, dsr_status.value, approval_probability.value,
        )

        return response
