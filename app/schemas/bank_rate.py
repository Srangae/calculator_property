"""
Pydantic schemas for bank rate API responses.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class BankRateResponse(BaseModel):
    """Single scraped loan rate tier — safe to serialise directly to the API."""

    id: int
    bank_name: str
    tier_label: str
    min_amount: float | None = Field(None, description="Lower loan bound in MYR (null = no floor)")
    max_amount: float | None = Field(None, description="Upper loan bound in MYR (null = no ceiling)")
    sbr: float | None = Field(None, description="Standard Base Rate (%)")
    spread: float | None = Field(None, description="Bank margin over SBR (%)")
    effective_rate: float = Field(..., description="All-in borrower rate (%)")
    rate_type: str
    source_url: str
    scraped_at: datetime

    model_config = {"from_attributes": True}


class ScrapeResultResponse(BaseModel):
    """Summary returned by POST /rates/scrape."""

    total_tiers_saved: int = Field(..., description="Number of rate tiers persisted to DB")
    banks_scraped: list[str] = Field(..., description="Banks that returned data")
    banks_failed: dict[str, str] = Field(
        default_factory=dict,
        description="Banks that errored — key: bank name, value: error message",
    )
    scraped_at: datetime
