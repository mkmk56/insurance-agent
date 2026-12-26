from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.core.config import APP_ROOT
from app.infra.database import get_session
from app.modules.auth.dependencies import CurrentUser
from app.modules.claim.schemas import (
    ClaimGuideResponse,
    ClaimListResponse,
    ClaimResponse,
)
from app.modules.claim.service import ClaimService

claims_router = APIRouter(prefix="/api/v1/claims", tags=["理赔接口"])
claim_guides_router = APIRouter(
    prefix="/api/v1/claim-guides",
    tags=["理赔接口"],
)

APPLICATION_FORM_PATH = Path(APP_ROOT) / "app" / "static" / "claim-application-form.pdf"


def get_claim_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ClaimService:
    return ClaimService(session)


@claims_router.get("", response_model=ClaimListResponse, summary="查询理赔记录列表")
async def list_claims(
    current_user: CurrentUser,
    service: Annotated[ClaimService, Depends(get_claim_service)],
    policy_id: Annotated[UUID | None, Query(description="按保单 ID 过滤")] = None,
    status: Annotated[str | None, Query(description="按理赔状态过滤")] = None,
) -> ClaimListResponse:
    return await service.list_claims(
        current_user,
        policy_id=policy_id,
        status=status,
    )


@claims_router.get(
    "/{claim_id}",
    response_model=ClaimResponse,
    summary="查询理赔详情",
)
async def get_claim(
    claim_id: UUID,
    current_user: CurrentUser,
    service: Annotated[ClaimService, Depends(get_claim_service)],
) -> ClaimResponse:
    return await service.get_claim(claim_id, current_user)


@claim_guides_router.get(
    "/application-form",
    summary="下载理赔申请表",
    response_class=FileResponse,
)
async def download_application_form() -> FileResponse:
    if not APPLICATION_FORM_PATH.is_file():
        raise AppError(
            "Application form not found",
            code="APPLICATION_FORM_NOT_FOUND",
            status_code=404,
        )
    return FileResponse(
        path=str(APPLICATION_FORM_PATH),
        media_type="application/pdf",
        filename="claim-application-form.pdf",
    )


@claim_guides_router.get(
    "/{policy_id}",
    response_model=ClaimGuideResponse,
    summary="查询理赔指引",
)
async def get_claim_guide(
    policy_id: UUID,
    current_user: CurrentUser,
    service: Annotated[ClaimService, Depends(get_claim_service)],
) -> ClaimGuideResponse:
    return await service.get_claim_guide(policy_id, current_user)
