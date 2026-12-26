from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def find_by_identifier(self, identifier: str) -> User | None:
        return await self.session.scalar(
            select(User).where(
                or_(
                    User.username == identifier,
                    func.lower(User.email) == identifier.lower(),
                )
            )
        )

    async def exists_username_or_email(self, username: str, email: str) -> bool:
        return (
            await self.session.scalar(
                select(User.id)
                .where(
                    or_(
                        User.username == username,
                        func.lower(User.email) == email.lower(),
                    )
                )
                .limit(1)
            )
            is not None
        )

    def add(self, user: User) -> None:
        self.session.add(user)
