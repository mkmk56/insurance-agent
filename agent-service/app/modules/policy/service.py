from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.common.utils import format_datetime
from app.modules.auth.models import User
from app.modules.policy.models import Policy
from app.modules.policy.repository import PolicyRepository
from app.modules.policy.schemas import (
    PolicyListResponse,
    PolicyProductBrief,
    PolicyResponse,
)


def _document_status(status: str) -> str:
    # 数据字典使用 cancelled，历史数据库约束使用 terminated，对接口统一映射。
    if status == "terminated":
        return "cancelled"
    return status


def _policy_response(policy: Policy, user: User) -> PolicyResponse:
    product = policy.product
    holder_name = policy.holder_name or user.display_name or user.username
    return PolicyResponse(
        id=str(policy.id),
        user_id=policy.user_id,
        product_id=policy.product_id,
        policy_number=policy.policy_number,
        application_no=policy.application_no
        or f"APP-{policy.policy_number.removeprefix('POL-')}",
        status=_document_status(policy.status),
        effective_at=format_datetime(policy.effective_at) or "",
        expires_at=format_datetime(policy.expires_at),
        holder_name=holder_name,
        insured_name=policy.insured_name or holder_name,
        insured_id_no_masked=policy.insured_id_no_masked or "未提供",
        insured_phone=policy.insured_phone or "未提供",
        coverage_amount=policy.coverage_amount,
        premium_amount=policy.premium_amount,
        payment_frequency=policy.payment_frequency or "annual",
        beneficiary=policy.beneficiary or {},
        policy_snapshot=policy.policy_snapshot or {},
        coverage_snapshot=policy.coverage_snapshot or {},
        product=PolicyProductBrief(
            id=product.id,
            name=product.name,
            category=product.category,
        ),
    )


class PolicyService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = PolicyRepository(session)

    async def list_policies(
        self,
        user: User,
        status: str = "active",
    ) -> PolicyListResponse:
        normalized = (status or "active").strip().lower()
        db_status: str | None
        if normalized == "all":
            db_status = None
        elif normalized == "cancelled":
            db_status = "terminated"
        else:
            db_status = normalized

        policies = await self.repository.list_by_user(user.id, db_status)
        return PolicyListResponse(
            items=[_policy_response(policy, user) for policy in policies]
        )

    async def get_policy(self, policy_id: UUID, user: User) -> PolicyResponse:
        policy = await self.repository.find_owned(policy_id, user.id)
        if policy is None:
            raise AppError(
                "Policy not found",
                code="POLICY_NOT_FOUND",
                status_code=404,
            )
        return _policy_response(policy, user)
