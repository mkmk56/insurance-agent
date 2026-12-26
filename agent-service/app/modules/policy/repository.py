from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.modules.policy.models import Policy


class PolicyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_user(
        self,
        user_id: int,
        status: str | None = None,
    ) -> list[Policy]:
        statement = (
            select(Policy)
            .where(Policy.user_id == user_id)
            .options(joinedload(Policy.product))
            .order_by(
                Policy.effective_at.desc(),
                Policy.created_at.desc(),
                Policy.id.asc(),
            )
        )
        if status is not None:
            statement = statement.where(Policy.status == status)
        result = await self.session.scalars(statement)
        return list(result.all())

    async def find_owned(self, policy_id: UUID, user_id: int) -> Policy | None:
        return await self.session.scalar(
            select(Policy)
            .where(
                Policy.id == policy_id,
                Policy.user_id == user_id,
            )
            .options(joinedload(Policy.product))
        )
