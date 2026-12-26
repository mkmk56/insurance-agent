from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.common.utils import (
    format_datetime,
    format_money,
    mask_id_number,
    to_decimal,
    utc_now,
)
from app.modules.auth.models import User
from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from app.modules.insurance_plan.repository import InsurancePlanRepository
from app.modules.insurance_plan.schemas import (
    InsurancePlanItemResponse,
    InsurancePlanResponse,
    InsurancePlanSaveRequest,
    PlanProductBrief,
)
from app.modules.policy.models import Policy


def _plan_not_found() -> AppError:
    return AppError(
        "Insurance plan not found",
        code="INSURANCE_PLAN_NOT_FOUND",
        status_code=404,
    )


def _plan_item_not_found() -> AppError:
    return AppError(
        "Plan item not found",
        code="PLAN_ITEM_NOT_FOUND",
        status_code=404,
    )


def _to_plan_response(plan: InsurancePlan) -> InsurancePlanResponse:
    items = sorted(
        plan.items,
        key=lambda item: (item.priority, item.product_id, str(item.id)),
    )
    item_responses: list[InsurancePlanItemResponse] = []
    for item in items:
        product = item.product
        item_responses.append(
            InsurancePlanItemResponse(
                id=item.id,
                plan_id=item.plan_id,
                product_id=item.product_id,
                category=product.category if product is not None else "",
                priority=item.priority,
                recommendation_reason=item.recommendation_reason,
                annual_premium_budget=item.annual_premium_budget,
                status=item.status,
                product=PlanProductBrief(
                    id=product.id if product is not None else item.product_id,
                    name=product.name if product is not None else "",
                    category=product.category if product is not None else "",
                ),
            )
        )

    return InsurancePlanResponse(
        id=plan.id,
        user_id=plan.user_id,
        plan_name=plan.plan_name,
        summary=plan.summary,
        budget_note=plan.budget_note,
        insured_profile=plan.insured_profile or {},
        status=plan.status,
        annual_premium_budget=plan.annual_premium_budget,
        version=plan.version,
        created_at=format_datetime(plan.created_at) or "",
        updated_at=format_datetime(plan.updated_at) or "",
        items=item_responses,
    )


def _profile_value(profile: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = profile.get(key)
        if value is not None and value != "":
            return value
    return None


class InsurancePlanService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = InsurancePlanRepository(session)

    async def list_plans(self, user_id: int) -> list[InsurancePlanResponse]:
        plans = await self.repository.list_by_user(user_id)
        return [_to_plan_response(plan) for plan in plans]

    async def get_current_plan(self, user_id: int) -> InsurancePlanResponse:
        plan = await self.repository.find_current(user_id)
        if plan is None:
            raise _plan_not_found()
        return _to_plan_response(plan)

    async def get_plan(self, plan_id: UUID, user_id: int) -> InsurancePlanResponse:
        plan = await self.repository.find_owned(plan_id, user_id)
        if plan is None:
            raise _plan_not_found()
        return _to_plan_response(plan)

    @staticmethod
    def _bad_plan_request(message: str) -> AppError:
        return AppError(
            message,
            code="INVALID_INSURANCE_PLAN",
            status_code=400,
        )

    async def save_current_plan(
        self,
        user_id: int,
        payload: InsurancePlanSaveRequest,
    ) -> InsurancePlanResponse:
        plan_name = payload.plan_name.strip()
        if not plan_name:
            raise self._bad_plan_request("plan_name cannot be empty")

        seen_product_ids: set[int] = set()
        for item in payload.items:
            if item.product_id in seen_product_ids:
                raise self._bad_plan_request(
                    f"Duplicate product_id in items: {item.product_id}"
                )
            seen_product_ids.add(item.product_id)

        products = await self.repository.get_products_by_ids(list(seen_product_ids))
        products_by_id = {product.id: product for product in products}
        for item in payload.items:
            product = products_by_id.get(item.product_id)
            if product is None:
                raise AppError(
                    "Product not found",
                    code="PRODUCT_NOT_FOUND",
                    status_code=404,
                )
            if item.category != product.category:
                raise self._bad_plan_request(
                    f"category {item.category!r} does not match product "
                    f"{product.id} ({product.category})"
                )

        now = utc_now()
        plan = await self.repository.find_current(user_id)
        if plan is None:
            plan = InsurancePlan(
                id=uuid4(),
                user_id=user_id,
                version=1,
                created_at=now,
                updated_at=now,
            )
            self.repository.add(plan)
        else:
            plan.version = (plan.version or 1) + 1
            plan.updated_at = now
            await self.repository.delete_items(plan.id)

        profile = payload.insured_profile or {}
        annual_premium_budget = payload.annual_premium_budget
        if annual_premium_budget is None:
            item_budgets = [
                item.annual_premium_budget
                for item in payload.items
                if item.annual_premium_budget is not None
            ]
            if item_budgets:
                annual_premium_budget = sum(item_budgets, Decimal(0))
            else:
                annual_premium_budget = to_decimal(
                    _profile_value(
                        profile,
                        "budget",
                        "annual_premium_budget",
                        "annualPremiumBudget",
                    )
                )
                if annual_premium_budget is not None and annual_premium_budget < 0:
                    annual_premium_budget = None

        plan.plan_name = plan_name
        plan.summary = payload.summary
        plan.budget_note = payload.budget_note
        plan.insured_profile = profile
        plan.annual_premium_budget = annual_premium_budget
        plan.status = "uninsured"

        await self.session.flush()
        for item in payload.items:
            self.session.add(
                InsurancePlanItem(
                    plan_id=plan.id,
                    product_id=item.product_id,
                    priority=item.priority or 1,
                    recommendation_reason=item.recommendation_reason,
                    annual_premium_budget=item.annual_premium_budget,
                    status="uninsured",
                    created_at=now,
                    updated_at=now,
                )
            )
        saved_plan_id = plan.id
        await self.session.commit()

        # 清除 identity map 中旧的 items 列表，再重新加载完整响应。
        self.session.expire_all()
        refreshed = await self.repository.find_owned(
            saved_plan_id,
            user_id,
            populate_existing=True,
        )
        if refreshed is None:  # pragma: no cover - 事务刚提交后的理论兜底
            raise _plan_not_found()
        return _to_plan_response(refreshed)

    async def _policy_exists_for_item(self, user_id: int, item_id: UUID) -> bool:
        return (
            await self.session.scalar(
                select(Policy.id)
                .where(
                    Policy.user_id == user_id,
                    Policy.policy_snapshot["plan_item_id"].as_string() == str(item_id),
                )
                .limit(1)
            )
            is not None
        )

    def _build_policy(
        self,
        user: User,
        plan: InsurancePlan,
        item: InsurancePlanItem,
        now,
    ) -> Policy:
        product = item.product
        profile = plan.insured_profile or {}
        holder_name = (
            _profile_value(profile, "holder_name", "holderName", "name")
            or user.display_name
            or user.username
        )
        insured_name = (
            _profile_value(profile, "insured_name", "insuredName", "name")
            or holder_name
        )
        raw_id_no = _profile_value(
            profile,
            "insured_id_no",
            "insuredIdNo",
            "id_no",
            "idNo",
            "id_number",
            "idNumber",
            "id_card",
            "idCard",
        )
        insured_id_no_masked = mask_id_number(str(raw_id_no)) if raw_id_no else "未提供"
        phone = _profile_value(
            profile,
            "insured_phone",
            "insuredPhone",
            "phone",
            "mobile",
            "tel",
        )
        coverage_amount = to_decimal(
            _profile_value(
                profile,
                "coverage_amount",
                "coverageAmount",
                "sum_insured",
                "sumInsured",
            )
        )
        premium_amount = (
            item.annual_premium_budget
            if item.annual_premium_budget is not None
            else product.min_premium
        )
        beneficiary = profile.get("beneficiary")
        if not isinstance(beneficiary, dict):
            beneficiary = {"type": "法定受益人"}

        stamp = now.strftime("%Y%m%d%H%M%S")
        suffix = uuid4().hex[:8].upper()
        policy_number = f"POL-{stamp}-{suffix}"
        application_no = f"APP-{stamp}-{suffix}"

        policy_snapshot = {
            "plan_id": str(plan.id),
            "plan_name": plan.plan_name,
            "plan_item_id": str(item.id),
            "product_id": product.id,
            "product_name": product.name,
            "category": product.category,
            "priority": item.priority,
            "recommendation_reason": item.recommendation_reason,
            "annual_premium_budget": format_money(item.annual_premium_budget),
            "insured_profile": profile,
        }
        coverage_snapshot: dict[str, Any] = {"category": product.category}
        if coverage_amount is not None:
            coverage_snapshot["coverage_amount"] = format_money(coverage_amount)
        deductible = _profile_value(profile, "deductible", "deductible_amount")
        if deductible is not None:
            coverage_snapshot["deductible"] = deductible
        coverage_snapshot["annual_limit"] = (
            format_money(coverage_amount) if coverage_amount is not None else None
        )

        return Policy(
            id=uuid4(),
            user_id=user.id,
            product_id=product.id,
            policy_number=policy_number,
            application_no=application_no,
            status="active",
            effective_at=now,
            expires_at=now + timedelta(days=365),
            created_at=now,
            updated_at=now,
            holder_name=str(holder_name),
            insured_name=str(insured_name),
            insured_id_no_masked=insured_id_no_masked,
            insured_phone=str(phone) if phone else "未提供",
            coverage_amount=coverage_amount,
            premium_amount=premium_amount,
            payment_frequency=str(
                _profile_value(profile, "payment_frequency", "paymentFrequency")
                or "annual"
            ),
            beneficiary=beneficiary,
            policy_snapshot=policy_snapshot,
            coverage_snapshot=coverage_snapshot,
            paid_at=now,
            issued_at=now,
        )

    async def mark_item_insured(
        self,
        plan_id: UUID,
        item_id: UUID,
        user: User,
    ) -> InsurancePlanResponse:
        user_id = user.id
        plan = await self.repository.find_owned(plan_id, user_id)
        if plan is None:
            raise _plan_item_not_found()

        item = next((entry for entry in plan.items if entry.id == item_id), None)
        if item is None:
            raise _plan_item_not_found()

        now = utc_now()
        changed = item.status != "insured"
        if changed:
            item.status = "insured"
            item.updated_at = now

        statuses = [entry.status for entry in plan.items]
        if statuses and all(status == "insured" for status in statuses):
            new_status = "insured"
        elif any(status == "insured" for status in statuses):
            new_status = "applying"
        else:
            new_status = "uninsured"

        if changed or plan.status != new_status:
            plan.status = new_status
            plan.updated_at = now
            plan.version = (plan.version or 1) + 1

        # 同步生成教学保单；同一个方案项重复标记时复用已有保单。
        if not await self._policy_exists_for_item(user_id, item.id):
            self.session.add(self._build_policy(user, plan, item, now))

        await self.session.commit()
        self.session.expire_all()
        refreshed = await self.repository.find_owned(
            plan_id,
            user_id,
            populate_existing=True,
        )
        if refreshed is None:  # pragma: no cover
            raise _plan_item_not_found()
        return _to_plan_response(refreshed)
