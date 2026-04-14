"""
Pydantic request and response schemas for the affordability endpoint.
"""

from pydantic import BaseModel, Field, field_validator, model_validator


class AffordabilityRequest(BaseModel):
    monthly_income: float = Field(..., gt=0, description="Gross monthly income in MYR")
    existing_commitments: float = Field(
        default=0.0,
        ge=0,
        description="Total existing monthly debt repayments in MYR",
    )
    property_price: float = Field(..., gt=0, description="Full property purchase price in MYR")
    interest_rate: float = Field(
        ...,
        gt=0,
        lt=1,
        description="Annual interest rate as a decimal, e.g. 0.04 for 4%",
    )
    tenure_years: int = Field(
        ...,
        ge=1,
        le=35,
        description="Loan tenure in years (1–35)",
    )
    downpayment_rate: float = Field(
        default=0.10,
        gt=0,
        lt=1,
        description="Downpayment as a fraction of property price (default 0.10 = 10%)",
    )

    @field_validator("existing_commitments")
    @classmethod
    def commitments_not_exceed_income(cls, v: float) -> float:
        # Basic sanity — full cross-field check done at model level
        if v < 0:
            raise ValueError("existing_commitments cannot be negative")
        return v

    @model_validator(mode="after")
    def commitments_below_income(self) -> "AffordabilityRequest":
        if self.existing_commitments >= self.monthly_income:
            raise ValueError(
                "existing_commitments must be less than monthly_income — "
                "zero DSR headroom makes the calculation meaningless"
            )
        return self


class StressTestResult(BaseModel):
    plus_1_percent: float = Field(..., description="Monthly payment at base rate + 1%")
    plus_2_percent: float = Field(..., description="Monthly payment at base rate + 2%")


class AffordabilityResponse(BaseModel):
    monthly_payment: float = Field(..., description="Base monthly mortgage instalment in MYR")
    dsr: float = Field(..., description="Debt Service Ratio (0.0–1.0+)")
    dsr_status: str = Field(..., description="safe | risky | high_risk")
    approval_probability: str = Field(..., description="high | medium | low")
    risk_level: str = Field(..., description="low | medium | high")
    max_affordable_price: float = Field(
        ..., description="Maximum property price the borrower can afford (MYR)"
    )
    stress_test: StressTestResult
