from decimal import Decimal

from pydantic import BaseModel


class ClaimPolicyBrief(BaseModel):
    id: str
    policy_number: str


class ClaimResponse(BaseModel):
    id: str
    user_id: int
    policy_id: str | None = None
    claim_number: str
    claim_type: str
    amount: Decimal | None = None
    description: str | None = None
    status: str
    status_message: str
    policy: ClaimPolicyBrief | None = None
    submitted_at: str
    updated_at: str


class ClaimListResponse(BaseModel):
    items: list[ClaimResponse]


class ClaimStepResponse(BaseModel):
    title: str
    description: str


class ClaimMaterialResponse(BaseModel):
    name: str
    required: bool
    remark: str


class ClaimGuideResponse(BaseModel):
    policy_id: str
    product_id: int
    product_name: str
    download_uri: str
    steps: list[ClaimStepResponse]
    materials: list[ClaimMaterialResponse]
    notes: list[str]
