"""
Stress-test the monthly instalment against interest rate shocks.

Recalculates the monthly payment at:
    - original rate + 1%
    - original rate + 2%

This mirrors Bank Negara Malaysia's guidance on interest rate sensitivity
for mortgage affordability assessments.
"""

import logging

from app.affordability.calculator import calculate_monthly_payment

logger = logging.getLogger(__name__)


def run_stress_test(
    principal: float,
    annual_interest_rate: float,
    tenure_years: int,
) -> dict[str, float]:
    """
    Compute stressed monthly payments for +1% and +2% rate shocks.

    Args:
        principal:             Loan amount after downpayment.
        annual_interest_rate:  Base annual interest rate as a decimal.
        tenure_years:          Loan tenure in years.

    Returns:
        Dictionary with keys "plus_1_percent" and "plus_2_percent",
        each holding the stressed monthly payment.
    """
    stressed_1pct = calculate_monthly_payment(
        principal=principal,
        annual_interest_rate=annual_interest_rate + 0.01,
        tenure_years=tenure_years,
    )
    stressed_2pct = calculate_monthly_payment(
        principal=principal,
        annual_interest_rate=annual_interest_rate + 0.02,
        tenure_years=tenure_years,
    )

    logger.debug(
        "Stress test: base_rate=%.4f +1%%=%.2f +2%%=%.2f",
        annual_interest_rate, stressed_1pct, stressed_2pct,
    )

    return {
        "plus_1_percent": stressed_1pct,
        "plus_2_percent": stressed_2pct,
    }
