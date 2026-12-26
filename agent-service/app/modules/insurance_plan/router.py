from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.auth.dependencies import CurrentUser
from app.modules.insurance_plan.schemas import (
    InsurancePlanListResponse,
    InsurancePlanResponse,
    InsurancePlanSaveRequest,
)
from app.modules.insurance_plan.service import InsurancePlanService

router = APIRouter(prefix="/api/v1/insurance-plans", tags=["保险方案接口"])


def get_plan_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InsurancePlanService:
    return InsurancePlanService(session)


@router.get(
    "",
    response_model=InsurancePlanListResponse,
    summary="查询保险方案列表",
)
async def list_insurance_plans(
    current_user: CurrentUser,
    service: Annotated[InsurancePlanService, Depends(get_plan_service)],
) -> InsurancePlanListResponse:
    items = await service.list_plans(current_user.id)
    return InsurancePlanListResponse(items=items)


@router.get(
    "/current",
    response_model=InsurancePlanResponse,
    summary="查询当前保险方案",
)
async def get_current_plan(
    current_user: CurrentUser,
    service: Annotated[InsurancePlanService, Depends(get_plan_service)],
) -> InsurancePlanResponse:
    return await service.get_current_plan(current_user.id)


@router.put(
    "/current",
    response_model=InsurancePlanResponse,
    summary="保存当前保险方案",
)
async def save_current_plan(
    payload: InsurancePlanSaveRequest,
    current_user: CurrentUser,
    service: Annotated[InsurancePlanService, Depends(get_plan_service)],
) -> InsurancePlanResponse:
    return await service.save_current_plan(current_user.id, payload)


@router.patch(
    "/{plan_id}/items/{item_id}/insured",
    response_model=InsurancePlanResponse,
    summary="标记方案项已投保",
)
async def mark_plan_item_insured(
    plan_id: UUID,
    item_id: UUID,
    current_user: CurrentUser,
    service: Annotated[InsurancePlanService, Depends(get_plan_service)],
) -> InsurancePlanResponse:
    return await service.mark_item_insured(plan_id, item_id, current_user)


@router.get(
    "/{plan_id}",
    response_model=InsurancePlanResponse,
    summary="按 ID 查询保险方案",
)
async def get_insurance_plan(
    plan_id: UUID,
    current_user: CurrentUser,
    service: Annotated[InsurancePlanService, Depends(get_plan_service)],
) -> InsurancePlanResponse:
    return await service.get_plan(plan_id, current_user.id)
