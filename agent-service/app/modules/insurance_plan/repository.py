from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from app.modules.product.models import Product


def _plan_load_options():
    return (selectinload(InsurancePlan.items).joinedload(InsurancePlanItem.product),)


class InsurancePlanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_user(self, user_id: int) -> list[InsurancePlan]:
        result = await self.session.scalars(
            select(InsurancePlan)
            .where(InsurancePlan.user_id == user_id)
            .options(*_plan_load_options())
            .order_by(
                InsurancePlan.updated_at.desc(),
                InsurancePlan.created_at.desc(),
                InsurancePlan.id.asc(),
            )
        )
        return list(result.all())

    async def find_current(self, user_id: int) -> InsurancePlan | None:
        return await self.session.scalar(
            select(InsurancePlan)
            .where(
                InsurancePlan.user_id == user_id,
                InsurancePlan.status != "insured",
            )
            .options(*_plan_load_options())
            .order_by(
                InsurancePlan.updated_at.desc(),
                InsurancePlan.created_at.desc(),
                InsurancePlan.id.asc(),
            )
            .limit(1)
        )

    async def find_owned(
        self,
        plan_id: UUID,
        user_id: int,
        *,
        populate_existing: bool = False,
    ) -> InsurancePlan | None:
        statement = (
            select(InsurancePlan)
            .where(
                InsurancePlan.id == plan_id,
                InsurancePlan.user_id == user_id,
            )
            .options(*_plan_load_options())
        )
        if populate_existing:
            statement = statement.execution_options(populate_existing=True)
        return await self.session.scalar(statement)

    async def get_products_by_ids(self, product_ids: list[int]) -> list[Product]:
        if not product_ids:
            return []
        result = await self.session.scalars(
            select(Product).where(
                Product.id.in_(product_ids),
                Product.status == "active",
            )
        )
        return list(result.all())

    def add(self, plan: InsurancePlan) -> None:
        self.session.add(plan)

    async def delete_items(self, plan_id: UUID) -> None:
        await self.session.execute(
            delete(InsurancePlanItem).where(InsurancePlanItem.plan_id == plan_id)
        )
