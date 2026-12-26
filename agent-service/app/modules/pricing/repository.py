from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.pricing.models import (
    InsurerApiAdapter,
    PremiumQuote,
    ProductPricingBinding,
    ProductPricingSchema,
)


class PricingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_active_schema(
        self,
        product_id: int,
        scenario: str,
    ) -> ProductPricingSchema | None:
        return await self.session.scalar(
            select(ProductPricingSchema)
            .where(
                ProductPricingSchema.product_id == product_id,
                ProductPricingSchema.scenario == scenario,
                ProductPricingSchema.status == "active",
            )
            .order_by(
                ProductPricingSchema.activated_at.desc().nullslast(),
                ProductPricingSchema.created_at.desc(),
                ProductPricingSchema.id.asc(),
            )
            .limit(1)
        )

    async def get_active_binding(
        self,
        product_id: int,
        scenario: str,
    ) -> tuple[ProductPricingBinding, ProductPricingSchema, InsurerApiAdapter] | None:
        row = (
            await self.session.execute(
                select(
                    ProductPricingBinding,
                    ProductPricingSchema,
                    InsurerApiAdapter,
                )
                .join(
                    ProductPricingSchema,
                    ProductPricingSchema.id == ProductPricingBinding.pricing_schema_id,
                )
                .join(
                    InsurerApiAdapter,
                    InsurerApiAdapter.id == ProductPricingBinding.adapter_id,
                )
                .where(
                    ProductPricingBinding.product_id == product_id,
                    ProductPricingBinding.status == "active",
                    ProductPricingSchema.scenario == scenario,
                    ProductPricingSchema.status == "active",
                    InsurerApiAdapter.status == "active",
                )
                .order_by(
                    ProductPricingBinding.updated_at.desc(),
                    ProductPricingSchema.activated_at.desc().nullslast(),
                    ProductPricingBinding.id.asc(),
                )
                .limit(1)
            )
        ).first()
        if row is None:
            return None
        return row[0], row[1], row[2]

    def add_quote(self, quote: PremiumQuote) -> None:
        self.session.add(quote)

    async def get_quotes_by_ids(self, quote_ids: list[UUID]) -> list[PremiumQuote]:
        if not quote_ids:
            return []
        result = await self.session.scalars(
            select(PremiumQuote).where(PremiumQuote.id.in_(quote_ids))
        )
        return list(result.all())
