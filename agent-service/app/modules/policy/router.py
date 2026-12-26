from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.auth.dependencies import CurrentUser
from app.modules.policy.schemas import PolicyListResponse, PolicyResponse
from app.modules.policy.service import PolicyService

router = APIRouter(prefix="/api/v1/policies", tags=["保单接口"])


def get_policy_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PolicyService:
    return PolicyService(session)


@router.get("", response_model=PolicyListResponse, summary="查询保单列表")
async def list_policies(
    current_user: CurrentUser,
    service: Annotated[PolicyService, Depends(get_policy_service)],
    status: Annotated[str, Query(description="保单状态，传 all 查询全部")] = "active",
) -> PolicyListResponse:
    return await service.list_policies(current_user, status)


@router.get("/{policy_id}", response_model=PolicyResponse, summary="查询保单详情")
async def get_policy(
    policy_id: UUID,
    current_user: CurrentUser,
    service: Annotated[PolicyService, Depends(get_policy_service)],
) -> PolicyResponse:
    return await service.get_policy(policy_id, current_user)
