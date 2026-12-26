from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class PlanItemInput(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    product_id: int
    category: str
    priority: int | None = Field(default=1, ge=1)
    recommendation_reason: str | None = None
    annual_premium_budget: Decimal | None = Field(
        default=None,
        ge=0,
        validation_alias=AliasChoices(
            "annual_premium_budget",
            "annualPremiumBudget",
        ),
    )


class InsurancePlanSaveRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    plan_name: str = Field(min_length=1, max_length=120)
    summary: str | None = None
    budget_note: str | None = Field(
        default=None,
        validation_alias=AliasChoices("budget_note", "budgetNote"),
    )
    insured_profile: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices("insured_profile", "insuredProfile"),
    )
    items: list[PlanItemInput]
    # 文档未在保存请求中列出，但响应会返回；兼容客户端在保存时一并传入。
    annual_premium_budget: Decimal | None = Field(
        default=None,
        ge=0,
        validation_alias=AliasChoices(
            "annual_premium_budget",
            "annualPremiumBudget",
        ),
    )


class PlanProductBrief(BaseModel):
    id: int
    name: str
    category: str


class InsurancePlanItemResponse(BaseModel):
    id: UUID
    plan_id: UUID
    product_id: int
    category: str
    priority: int
    recommendation_reason: str | None = None
    annual_premium_budget: Decimal | None = None
    status: str
    product: PlanProductBrief


class InsurancePlanResponse(BaseModel):
    id: UUID
    user_id: int
    plan_name: str
    summary: str | None = None
    budget_note: str | None = None
    insured_profile: dict[str, Any] | None = None
    status: str
    annual_premium_budget: Decimal | None = None
    version: int
    created_at: str
    updated_at: str
    items: list[InsurancePlanItemResponse]


class InsurancePlanListResponse(BaseModel):
    items: list[InsurancePlanResponse]
