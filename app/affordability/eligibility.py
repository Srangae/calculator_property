"""
Loan approval probability and risk classification.

Approval probability is derived from DSR:
    DSR < 0.50  → "high"   (likely approved)
    0.50–0.70   → "medium" (borderline)
    > 0.70      → "low"    (likely declined)

Risk level mirrors DSR status for consumer-facing language.
"""

import logging
from enum import Enum

logger = logging.getLogger(__name__)


class ApprovalProbability(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


def get_approval_probability(dsr: float) -> ApprovalProbability:
    """
    Estimate loan approval likelihood based on DSR.

    Args:
        dsr: Debt Service Ratio as a decimal.

    Returns:
        ApprovalProbability enum member.
    """
    if dsr < 0.50:
        return ApprovalProbability.HIGH
    if dsr <= 0.70:
        return ApprovalProbability.MEDIUM
    return ApprovalProbability.LOW


def get_risk_level(dsr: float) -> RiskLevel:
    """
    Translate DSR into a consumer-facing risk label.

    Args:
        dsr: Debt Service Ratio as a decimal.

    Returns:
        RiskLevel enum member.
    """
    if dsr < 0.50:
        return RiskLevel.LOW
    if dsr <= 0.70:
        return RiskLevel.MEDIUM
    return RiskLevel.HIGH
