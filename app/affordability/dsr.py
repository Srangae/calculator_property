"""
Debt Service Ratio (DSR) calculation.

DSR = (existing_commitments + monthly_payment) / monthly_income

Malaysian bank thresholds:
    DSR < 0.60  → "safe"
    0.60–0.70   → "risky"
    > 0.70      → "high_risk"
"""

import logging
from enum import Enum

logger = logging.getLogger(__name__)


class DSRStatus(str, Enum):
    SAFE = "safe"
    RISKY = "risky"
    HIGH_RISK = "high_risk"


def calculate_dsr(
    monthly_income: float,
    existing_commitments: float,
    monthly_payment: float,
) -> float:
    """
    Compute the Debt Service Ratio.

    Args:
        monthly_income:        Gross monthly income in MYR.
        existing_commitments:  Sum of all existing monthly debt repayments.
        monthly_payment:       Proposed new monthly mortgage instalment.

    Returns:
        DSR as a decimal (e.g. 0.45 = 45%).

    Raises:
        ValueError: If monthly_income is zero or negative.
    """
    if monthly_income <= 0:
        raise ValueError(f"Monthly income must be positive, got {monthly_income}")

    dsr = (existing_commitments + monthly_payment) / monthly_income
    logger.debug(
        "DSR: commitments=%.2f payment=%.2f income=%.2f dsr=%.4f",
        existing_commitments, monthly_payment, monthly_income, dsr,
    )
    return round(dsr, 4)


def get_dsr_status(dsr: float) -> DSRStatus:
    """
    Map a DSR value to its risk category.

    Args:
        dsr: Debt Service Ratio as a decimal.

    Returns:
        DSRStatus enum member.
    """
    if dsr < 0.60:
        return DSRStatus.SAFE
    if dsr <= 0.70:
        return DSRStatus.RISKY
    return DSRStatus.HIGH_RISK
