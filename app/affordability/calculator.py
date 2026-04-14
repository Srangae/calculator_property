"""
Core loan calculation logic using the reducing balance (standard mortgage) formula.

Formula:  M = P * r * (1 + r)^n / ((1 + r)^n - 1)

Where:
    M = monthly payment
    P = principal loan amount
    r = monthly interest rate (annual_rate / 12)
    n = total number of payments (tenure_years * 12)
"""

import logging
import math

logger = logging.getLogger(__name__)

DEFAULT_DOWNPAYMENT_RATE = 0.10  # 10%
MAX_TENURE_YEARS = 35
MAX_DSR_RATIO = 0.60  # 60% — Malaysian bank standard ceiling
SAFER_DSR_BUFFER = 0.55


def calculate_loan_amount(property_price: float, downpayment_rate: float = DEFAULT_DOWNPAYMENT_RATE) -> float:
    """
    Derive the loan principal after deducting the downpayment.

    Args:
        property_price:    Full property purchase price in MYR.
        downpayment_rate:  Fraction of price paid upfront (default 10%).

    Returns:
        Loan principal (P).
    """
    return property_price * (1 - downpayment_rate)


def calculate_monthly_payment(
    principal: float,
    annual_interest_rate: float,
    tenure_years: int,
) -> float:
    """
    Compute the fixed monthly instalment using the reducing balance formula.

    Args:
        principal:             Loan amount after downpayment.
        annual_interest_rate:  Annual interest rate as a decimal (e.g. 0.04 for 4%).
        tenure_years:          Loan tenure in years.

    Returns:
        Monthly instalment amount (M).

    Raises:
        ValueError: If any input is non-positive or tenure exceeds the legal maximum.
    """

    r = annual_interest_rate / 12  # monthly rate
    n = tenure_years * 12  # total payments


    if principal <= 0:
        raise ValueError(f"Principal must be positive, got {principal}")
    if annual_interest_rate < 0:
        raise ValueError(f"Interest rate must be positive, got {annual_interest_rate}")
    if annual_interest_rate == 0:
        return round(principal / n, 2)
    if not (1 <= tenure_years <= MAX_TENURE_YEARS):
        raise ValueError(f"Tenure must be between 1 and {MAX_TENURE_YEARS} years, got {tenure_years}")

    # M = P * r * (1 + r)^n / ((1 + r)^n - 1)
    factor = math.pow(1 + r, n)
    monthly_payment = principal * r * factor / (factor - 1)

    logger.debug(
        "Monthly payment: principal=%.2f r=%.6f n=%d M=%.2f",
        principal, r, n, monthly_payment,
    )
    return round(monthly_payment, 2)


def calculate_max_affordable_price(
    monthly_income: float,
    existing_commitments: float,
    annual_interest_rate: float,
    tenure_years: int,
    downpayment_rate: float = DEFAULT_DOWNPAYMENT_RATE,
    max_dsr: float = MAX_DSR_RATIO,
    safe_dsr_buffer: float = SAFER_DSR_BUFFER
) -> float:
    """
    Reverse-calculate the maximum property price a borrower can afford.

    The bank caps the borrower's Debt Service Ratio at `max_dsr` (default 60%).
    We solve for the maximum monthly instalment budget, derive the max loan
    principal, then add back the downpayment to get the max property price.

    Steps:
        1. max_monthly_payment = max_dsr * monthly_income - existing_commitments
        2. max_loan = max_monthly_payment / (r * (1+r)^n / ((1+r)^n - 1))
        3. max_price = max_loan / (1 - downpayment_rate)

    Args:
        monthly_income:        Gross monthly income in MYR.
        existing_commitments:  Total existing monthly debt obligations in MYR.
        annual_interest_rate:  Annual interest rate as a decimal.
        tenure_years:          Loan tenure in years.
        downpayment_rate:      Upfront payment fraction (default 10%).
        max_dsr:               Maximum allowed DSR ceiling (default 60%).

    Returns:
        Maximum affordable property price, or 0.0 if no headroom exists.
    """
    if existing_commitments < 0 :
        raise ValueError('Existing commitments cannot be negative')

    max_monthly_payment = safe_dsr_buffer * monthly_income - existing_commitments

    if max_monthly_payment <= 0:
        logger.warning("No DSR headroom — existing commitments exhaust the budget.")
        return 0.0

    r = annual_interest_rate / 12
    n = tenure_years * 12

    # Invert the mortgage formula: P = M * ((1+r)^n - 1) / (r * (1+r)^n)
    factor = (1 + r) ** n
    max_loan = max_monthly_payment * (factor - 1) / (r * factor)
    max_price = max_loan / (1 - downpayment_rate)

    logger.debug(
        "Max affordable: budget_M=%.2f max_loan=%.2f max_price=%.2f",
        max_monthly_payment, max_loan, max_price,
    )
    return round(max_price, 2)
