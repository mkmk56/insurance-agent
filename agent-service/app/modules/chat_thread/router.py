from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.chat_thread.schemas import ChatThreadCreate, ChatThreadResponse
from app.modules.chat_thread.service import ChatThreadService

router = APIRouter(prefix="/api/v1/chat-threads", tags=["会话管理相关接口"])


def get_service(
        request: Request,
        session: AsyncSession = Depends(get_session)
                ) -> ChatThreadService:
    return ChatThreadService(
        session,
        agent=request.app.state.agent
                             )


@router.post("", response_model=ChatThreadResponse)
async def create_chat_thread(
    request: ChatThreadCreate,
    user_id: Annotated[int, Header(alias="x-user-id")],
    service: ChatThreadService = Depends(get_service),
) -> ChatThreadResponse:
    """创建新会话"""
    return await service.add(user_id, request.title)


@router.get("", response_model=list[ChatThreadResponse])
async def list_chat_threads(
    user_id: Annotated[int, Header(alias="x-user-id")],
    service: ChatThreadService = Depends(get_service),
) -> list[ChatThreadResponse]:
    """查询当前用户的会话列表"""
    return await service.list_by_user(user_id)


@router.patch("/{thread_id}", response_model=ChatThreadResponse)
async def rename_chat_thread(
    thread_id: UUID,
    request: ChatThreadCreate,
    user_id: Annotated[int, Header(alias="x-user-id")],
    service: ChatThreadService = Depends(get_service),
) -> ChatThreadResponse:
    """重命名会话"""
    return await service.rename(thread_id, user_id, request.title)


@router.delete("/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_thread(
    thread_id: UUID,
    request: Request,
    user_id: Annotated[int, Header(alias="x-user-id")],
    service: ChatThreadService = Depends(get_service),
) -> Response:
    """删除会话（同时清理该会话的对话记录）"""
    # checkpointer 在应用启动时由 lifespan 创建并挂到 app.state 上
    await service.delete(thread_id, user_id, request.app.state.checkpointer)
    # 204 表示删除成功且没有响应体，对应前端 api.ts 里对 204 的处理
    return Response(status_code=status.HTTP_204_NO_CONTENT)



