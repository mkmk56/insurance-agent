from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.pricing.schemas import (
    PremiumCalculateRequest,
    PremiumCalculateResponse,
)
from app.modules.pricing.service import PricingService

router = APIRouter(prefix="/api/v1/premium", tags=["保费试算接口"])


def get_pricing_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PricingService:
    return PricingService(session)


@router.post(
    "/calculate", response_model=PremiumCalculateResponse, summary="mock 保费试算"
)
async def calculate_premium(
    payload: PremiumCalculateRequest,
    service: Annotated[PricingService, Depends(get_pricing_service)],
) -> PremiumCalculateResponse:
    return await service.calculate(payload)
