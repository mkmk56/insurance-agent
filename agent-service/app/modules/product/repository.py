from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.product.models import Product


class ProductRepository:
    """产品数据库操作类"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_product_by_id(self, product_id: int) -> Product | None:
        """按主键查询在售产品。"""
        return await self.session.scalar(
            select(Product).where(
                Product.id == product_id,
                Product.status == "active",
            )
        )

    async def find_by_id(self, category: str | None = None) -> list[Product]:
        """根据分类查询产品"""
        condition = [Product.status == "active"]
        if category:
            condition.append(Product.category == category)

        products = await self.session.scalars(
            select(Product)
            .where(*condition)
            .order_by(Product.id.desc())
        )
        return list(products.all())

    async def find_limited_by_category(
        self,
        category: str,
        premium_min: Decimal | None,
        limit: int,
    ) -> list[Product]:
        """按分类和最低保费上限查询指定数量的在售产品"""
        conditions = [
            Product.status == "active",
            Product.category == category,
        ]
        if premium_min is not None:
            conditions.append(Product.min_premium < premium_min)

        products = await self.session.scalars(
            select(Product)
            .where(*conditions)
            .order_by(
                Product.min_premium.asc().nullslast(),
                Product.id.asc(),
            )
            .limit(limit)
        )
        return list(products.all())

    async def find_page(
        self,
        page: int,
        page_size: int,
        category: str | None = None,
        keyword: str | None = None,
    ) -> tuple[list[Product], int]:
        """分页查询在售产品，返回 (当前页数据列表, 符合条件的总数)"""
        # 第 1 步：构造公共筛选条件（查总数 COUNT 和查当前页 SELECT 必须共用同一套条件，
        # 否则 total 和 items 对应不上）
        conditions = [Product.status == "active"]
        if category:
            conditions.append(Product.category == category)
        if keyword:
            # ilike 是 PostgreSQL 的不区分大小写模糊匹配（对应 SQL: name ILIKE '%关键词%'）
            conditions.append(Product.name.ilike(f"%{keyword}%"))

        # 第 2 步：先查符合条件的总记录数 total
        # 生成 SQL: SELECT count(*) FROM products WHERE ...
        count_stmt = select(func.count()).select_from(Product).where(*conditions)
        total = await self.session.scalar(count_stmt) or 0

        # 小优化：如果总数为 0，直接返回空列表，省去第二次查数据的 SQL 开销
        if total == 0:
            return [], 0

        # 第 3 步：计算偏移量 offset（跳过前面 (page - 1) 页的数据）
        # 例如 page_size=20：第 1 页跳过 0 条，第 2 页跳过 20 条，第 3 页跳过 40 条
        offset = (page - 1) * page_size

        # 第 4 步：查询当前页数据
        # 注意：分页查询必须加 order_by！否则数据库返回顺序不固定，翻页时会出现重复或漏数据
        items_stmt = (
            select(Product)
            .where(*conditions)
            .order_by(Product.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        products = await self.session.scalars(items_stmt)
        return list(products.all()), total
