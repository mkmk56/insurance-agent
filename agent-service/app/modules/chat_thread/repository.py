from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import ChatThread


class ChatThreadRepository:
    """会话数据库操作类"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def add(self, chat_thread: ChatThread) -> None:
        self.session.add(chat_thread)

    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        """查询指定用户的全部会话，按更新时间和创建时间倒序排列"""
        result = await self.session.scalars(
            select(ChatThread)
            .where(ChatThread.user_id == user_id)
            .order_by(
                ChatThread.updated_at.desc(),
                ChatThread.created_at.desc(),
            )
        )
        return list(result.all())

    async def find_owned(
        self,
        thread_id: UUID,
        user_id: int,
    ) -> ChatThread | None:
        """按会话 ID 和用户 ID 校验归属并查询会话"""
        return await self.session.scalar(
            select(ChatThread).where(
                ChatThread.id == thread_id,
                ChatThread.user_id == user_id,
            )
        )

    async def delete(self, chat_thread: ChatThread) -> None:
        """删除会话（调用方需保证该会话已通过归属校验）"""
        await self.session.delete(chat_thread)