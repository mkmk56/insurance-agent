from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PricingSchemaResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    product_id: int
    scenario: str
    schema_version: str
    schema_payload: dict[str, Any] = Field(serialization_alias="schema")


class PremiumCalculateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    product_id: int | None = None
    scenario: str | None = "premium_by_coverage"
    answers: dict[str, Any] | None = None


class PremiumBreakdownSource(BaseModel):
    adapter: str
    mode: str


class PremiumBreakdownItem(BaseModel):
    item: str
    name: str
    premium: str
    source: PremiumBreakdownSource


class PremiumCalculateResponse(BaseModel):
    quote_id: str
    product_id: int
    plan_code: str
    pricing_mode: str
    annual_premium: str
    payment_frequency: str
    breakdown: list[PremiumBreakdownItem]
    warnings: list[str]
    expires_at: str
