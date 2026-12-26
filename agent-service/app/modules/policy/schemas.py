from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class PolicyProductBrief(BaseModel):
    id: int
    name: str
    category: str


class PolicyResponse(BaseModel):
    id: str
    user_id: int
    product_id: int
    policy_number: str
    application_no: str
    status: str
    effective_at: str
    expires_at: str | None = None
    holder_name: str
    insured_name: str
    insured_id_no_masked: str
    insured_phone: str
    coverage_amount: Decimal | None = None
    premium_amount: Decimal | None = None
    payment_frequency: str
    beneficiary: dict[str, Any]
    policy_snapshot: dict[str, Any]
    coverage_snapshot: dict[str, Any]
    product: PolicyProductBrief


class PolicyListResponse(BaseModel):
    items: list[PolicyResponse]
