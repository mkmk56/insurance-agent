from uuid import UUID

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat_thread.exceptions import ChatThreadNotFoundError
from app.modules.chat_thread.models import ChatThread
from app.modules.chat_thread.repository import ChatThreadRepository
from langgraph.graph.state import CompiledStateGraph
from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage

from app.modules.chat_thread.schemas import (
    ChatHistoryResponse,
    ChatMessageResponse,
)

class ChatThreadService:
    """会话业务服务类"""

    def __init__(self,
                 session: AsyncSession,
                 agent: CompiledStateGraph
    ):
        self.session = session
        self.repository = ChatThreadRepository(self.session)
        self.agent = agent


    async def add(self, user_id: int, title: str) -> ChatThread:
        async with self.session.begin():
            chat_thread = ChatThread(user_id=user_id, title=title)
            await self.repository.add(chat_thread)
        return chat_thread

    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        """查询当前用户的全部会话"""
        return await self.repository.list_by_user(user_id)

    async def rename(
        self,
        thread_id: UUID,
        user_id: int,
        title: str,
    ) -> ChatThread:
        """重命名当前用户拥有的会话"""
        async with self.session.begin():
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                raise ChatThreadNotFoundError

            thread.title = title

            await self.session.flush()
            await self.session.refresh(thread)

        return thread

    async def delete(
        self,
        thread_id: UUID,
        user_id: int,
        checkpointer: AsyncPostgresSaver,
    ) -> None:
        """删除当前用户拥有的会话，并清理 LangGraph 中保存的对话记录"""
        async with self.session.begin():
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                # 不存在或属于其他用户，统一按“不存在”处理，避免泄露他人会话信息
                raise ChatThreadNotFoundError

            await self.repository.delete(thread)

        # 业务表事务提交成功后，再清理 checkpointer 里的消息正文。
        # 顺序不能反：如果先删消息、后删业务表失败，会话还在但历史没了。
        # 反过来最坏只是留下无人引用的 checkpoint 数据，不影响用户。
        await checkpointer.adelete_thread(str(thread_id))


        async def get_history(
        self,
        thread_id: UUID,
        user_id: int,
        ) -> ChatHistoryResponse:
        # 1.校验会话归属
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                raise ChatThreadNotFoundError

            # 2.读取Agent最新状态
            config = {"configurable": {"thread_id": str(thread_id)}}
            snapshot = await self.agent.aget_state(config)

            # 3.只保留用户消息和AI消息
            messages = []
            for message in snapshot.values.get("messages", []):
                if isinstance(message, HumanMessage):
                    role = "user"
                elif isinstance(message, AIMessage):
                    role = "assistant"
                else:
                    continue

                if message.text:
                    messages.append(
                        ChatMessageResponse(
                            role=role,
                            content=message.text,
                        )
                    )

            return ChatHistoryResponse(
                thread_id=thread_id,
                messages=messages,
            )