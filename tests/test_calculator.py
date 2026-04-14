"""
Unit tests for the core affordability calculation logic.
No database or HTTP layer — pure business logic only.
"""

import pytest

from app.affordability.calculator import (
    calculate_loan_amount,
    calculate_max_affordable_price,
    calculate_monthly_payment,
)
from app.affordability.dsr import DSRStatus, calculate_dsr, get_dsr_status
from app.affordability.eligibility import ApprovalProbability, get_approval_probability
from app.affordability.stress_test import run_stress_test


# ── Loan amount ───────────────────────────────────────────────────────────────

class TestCalculateLoanAmount:
    def test_default_10_percent_downpayment(self):
        assert calculate_loan_amount(500_000) == pytest.approx(450_000)

    def test_custom_downpayment(self):
        assert calculate_loan_amount(400_000, downpayment_rate=0.20) == pytest.approx(320_000)


# ── Monthly payment ───────────────────────────────────────────────────────────

class TestCalculateMonthlyPayment:
    def test_typical_mortgage(self):
        # 450,000 @ 4% for 30 years — well-known benchmark
        payment = calculate_monthly_payment(450_000, 0.04, 30)
        assert 2_000 < payment < 2_300

    def test_raises_on_zero_principal(self):
        with pytest.raises(ValueError, match="Principal"):
            calculate_monthly_payment(0, 0.04, 30)

    def test_raises_on_negative_rate(self):
        with pytest.raises(ValueError, match="Interest rate"):
            calculate_monthly_payment(450_000, -0.01, 30)

    def test_raises_on_tenure_too_long(self):
        with pytest.raises(ValueError, match="Tenure"):
            calculate_monthly_payment(450_000, 0.04, 36)

    def test_raises_on_tenure_zero(self):
        with pytest.raises(ValueError, match="Tenure"):
            calculate_monthly_payment(450_000, 0.04, 0)


# ── DSR ───────────────────────────────────────────────────────────────────────

class TestDSR:
    def test_dsr_calculation(self):
        dsr = calculate_dsr(monthly_income=10_000, existing_commitments=500, monthly_payment=2_000)
        assert dsr == pytest.approx(0.25)

    def test_dsr_safe(self):
        assert get_dsr_status(0.45) == DSRStatus.SAFE

    def test_dsr_risky(self):
        assert get_dsr_status(0.65) == DSRStatus.RISKY

    def test_dsr_high_risk(self):
        assert get_dsr_status(0.75) == DSRStatus.HIGH_RISK

    def test_dsr_boundary_safe_risky(self):
        # Exactly 0.60 → risky
        assert get_dsr_status(0.60) == DSRStatus.RISKY

    def test_raises_on_zero_income(self):
        with pytest.raises(ValueError, match="income"):
            calculate_dsr(0, 0, 1_000)


# ── Approval probability ──────────────────────────────────────────────────────

class TestApprovalProbability:
    def test_high(self):
        assert get_approval_probability(0.40) == ApprovalProbability.HIGH

    def test_medium(self):
        assert get_approval_probability(0.60) == ApprovalProbability.MEDIUM

    def test_low(self):
        assert get_approval_probability(0.75) == ApprovalProbability.LOW


# ── Stress test ───────────────────────────────────────────────────────────────

class TestStressTest:
    def test_stressed_payments_higher(self):
        base_payment = calculate_monthly_payment(450_000, 0.04, 30)
        stressed = run_stress_test(450_000, 0.04, 30)
        assert stressed["plus_1_percent"] > base_payment
        assert stressed["plus_2_percent"] > stressed["plus_1_percent"]

    def test_keys_present(self):
        result = run_stress_test(450_000, 0.04, 30)
        assert "plus_1_percent" in result
        assert "plus_2_percent" in result


# ── Max affordable price ──────────────────────────────────────────────────────

class TestMaxAffordablePrice:
    def test_returns_positive_price(self):
        price = calculate_max_affordable_price(10_000, 500, 0.04, 30)
        assert price > 0

    def test_returns_zero_when_no_headroom(self):
        # Existing commitments already at 60% of income
        price = calculate_max_affordable_price(10_000, 6_000, 0.04, 30)
        assert price == 0.0
