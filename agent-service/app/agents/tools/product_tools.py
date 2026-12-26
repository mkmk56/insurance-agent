import json
from decimal import Decimal
from typing import Literal

from langchain_core.tools import tool

from app.infra.database import AsyncSessionFactory
from app.modules.product.models import Product
from app.modules.product.service import ProductService

ProductCategory = Literal["medical", "critical_illness", "accident", "life"]

CATEGORY_LABELS: dict[str, str] = {
    "medical": "医疗险",
    "critical_illness": "重疾险",
    "accident": "意外险",
    "life": "寿险",
}


def _serialize_products(products: list[Product]) -> str:
    """将 Product ORM 列表格式化为便于大模型阅读的 JSON 文本"""
    if not products:
        return "当前没有查询到符合条件的在售保险产品。"

    items = [
        {
            "id": p.id,
            "name": p.name,
            "category": p.category,
            "category_name": CATEGORY_LABELS.get(p.category, p.category),
            "insurer": p.insurer,
            "min_premium": str(p.min_premium) if p.min_premium is not None else None,
            "max_premium": str(p.max_premium) if p.max_premium is not None else None,
            "target_group": p.target_group,
            "highlights": p.highlights or [],
            "description": p.description,
            "clause_name": p.clause_name,
        }
        for p in products
    ]
    return json.dumps(items, ensure_ascii=False, indent=2)


@tool
async def list_insurance_products(
    category: ProductCategory | None = None,
) -> str:
    """查询“安心保”平台当前在售的保险产品列表。

    当用户询问“你们有什么产品”、“介绍一下你们的保险产品”或想了解某个险种有哪些产品时调用此工具。

    Args:
        category: 可选的产品分类，不传则返回全部在售产品。
            可选值：
            - "medical": 医疗险
            - "critical_illness": 重疾险
            - "accident": 意外险
            - "life": 寿险
    """
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products = await service.list_products(category=category)
    return _serialize_products(products)


@tool
async def search_candidate_products(
    categories: list[ProductCategory],
    premium_min: float | None = None,
    limit_per_category: int = 5,
) -> str:
    """按多个险种和预算上限筛选候选保险产品，适合给用户做组合方案推荐时调用。

    Args:
        categories: 需要查询的险种列表（至少 1 个），可选值：medical、critical_illness、accident、life。
        premium_min: 可选的最低年缴保费上限（元），只返回 min_premium 小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量（1~10，默认 5）。
    """
    if not categories:
        return "请至少指定一个险种分类。"

    safe_limit = max(1, min(limit_per_category, 10))
    budget = (
        Decimal(str(premium_min))
        if premium_min is not None and premium_min > 0
        else None
    )

    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products = await service.list_candidates(
            categories=list(categories),
            premium_min=budget,
            limit_per_category=safe_limit,
        )
    return _serialize_products(products)
