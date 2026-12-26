from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.modules.product.models import Product
from app.modules.product.repository import ProductRepository


class ProductService:
    """保险产品服务类"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)

    async def get_product(self, product_id: int) -> Product:
        """按 ID 查询在售产品，不存在时返回文档约定的业务错误。"""
        product = await self.repository.find_product_by_id(product_id)
        if product is None:
            raise AppError(
                "Product not found",
                code="PRODUCT_NOT_FOUND",
                status_code=404,
            )
        return product

    async def list_products(self, category: str | None = None) -> list[Product]:
        """根据分类查询产品"""
        return await self.repository.find_by_id(category)

    async def list_candidates(
        self,
        categories: list[str],
        premium_min: Decimal | None,
        limit_per_category: int,
    ) -> list[Product]:
        """按险种和保费条件查询候选产品"""
        candidate_products: list[Product] = []

        for category in dict.fromkeys(categories):
            products = await self.repository.find_limited_by_category(
                category=category,
                premium_min=premium_min,
                limit=limit_per_category,
            )
            candidate_products.extend(products)

        return candidate_products

    async def list_products_page(
        self,
        page: int,
        page_size: int,
        category: str | None = None,
        keyword: str | None = None,
    ) -> tuple[list[Product], int]:
        """分页查询在售产品，返回 (当前页产品列表, 总记录数)"""
        # 清洗搜索词：去掉首尾空格；如果用户只传了纯空格（如 "   "），视为未传关键字
        normalized_keyword = keyword.strip() if keyword else None
        if normalized_keyword == "":
            normalized_keyword = None

        return await self.repository.find_page(
            page=page,
            page_size=page_size,
            category=category,
            keyword=normalized_keyword,
        )
