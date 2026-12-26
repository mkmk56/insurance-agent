from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.modules.claim.models import Claim


class ClaimRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_user(
        self,
        user_id: int,
        policy_id: UUID | None = None,
        status: str | None = None,
    ) -> list[Claim]:
        statement = (
            select(Claim)
            .where(Claim.user_id == user_id)
            .options(joinedload(Claim.policy))
            .order_by(
                Claim.updated_at.desc(),
                Claim.submitted_at.desc(),
                Claim.id.asc(),
            )
        )
        if policy_id is not None:
            statement = statement.where(Claim.policy_id == policy_id)
        if status:
            statement = statement.where(Claim.status == status)
        result = await self.session.scalars(statement)
        return list(result.all())

    async def find_owned(self, claim_id: UUID, user_id: int) -> Claim | None:
        return await self.session.scalar(
            select(Claim)
            .where(
                Claim.id == claim_id,
                Claim.user_id == user_id,
            )
            .options(joinedload(Claim.policy))
        )
