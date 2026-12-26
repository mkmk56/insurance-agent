from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import PageResponse
from app.infra.database import get_session
from app.modules.pricing.schemas import PricingSchemaResponse
from app.modules.pricing.service import PricingService
from app.modules.product.schemas import ProductResponse
from app.modules.product.service import ProductService

router = APIRouter(prefix="/api/v1/products", tags=["产品管理相关接口"])


def get_product_service(session: AsyncSession = Depends(get_session)) -> ProductService:
    return ProductService(session)


@router.get("", response_model=list[ProductResponse])
async def get_all_products(
    category: str | None = None,
    service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await service.list_products(category)


# 注意：像 /page、/candidates 这类静态路径必须写在后续 /{product_id} 动态路径之前，
# 否则 FastAPI 会把 "page" 当成 product_id 解析导致 422 报错
@router.get("/page", response_model=PageResponse[ProductResponse], summary="分页查询产品列表")
async def get_products_page(
    page: Annotated[int, Query(ge=1, description="当前页码，从 1 开始")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="每页数量，范围 1~100")] = 20,
    category: Annotated[str | None, Query(description="产品分类（精确筛选）")] = None,
    keyword: Annotated[str | None, Query(max_length=100, description="产品名称关键字（模糊搜索）")] = None,
    service: ProductService = Depends(get_product_service),
) -> PageResponse[ProductResponse]:
    items, total = await service.list_products_page(
        page=page,
        page_size=page_size,
        category=category,
        keyword=keyword,
    )
    # 这里直接把 ORM 对象列表 items 塞进 PageResponse：
    # FastAPI 会根据 response_model=PageResponse[ProductResponse] 和 ProductResponse 的
    # from_attributes=True，自动把每个 Product 对象校验并序列化为 JSON
    return PageResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/candidates", response_model=list[ProductResponse])
async def list_candidates(
    categories: Annotated[list[str], Query(min_length=1)],
    premium_min: Annotated[Decimal | None, Query(gt=0)] = None,
    limit_per_category: Annotated[int, Query(ge=1, le=10)] = 5,
    service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await service.list_candidates(
        categories=categories,
        premium_min=premium_min,
        limit_per_category=limit_per_category,
    )


@router.get(
    "/{product_id}/pricing-schema",
    response_model=PricingSchemaResponse,
    summary="查询产品保费试算模板",
)
async def get_product_pricing_schema(
    product_id: int,
    session: AsyncSession = Depends(get_session),
) -> PricingSchemaResponse:
    return await PricingService(session).get_schema(product_id)


@router.get(
    "/{product_id}",
    response_model=ProductResponse,
    summary="查询产品详情",
)
async def get_product_detail(
    product_id: int,
    service: ProductService = Depends(get_product_service),
) -> ProductResponse:
    return await service.get_product(product_id)
