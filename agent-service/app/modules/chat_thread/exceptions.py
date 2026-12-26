from fastapi import status

from app.common.exceptions import AppError


class ChatThreadNotFoundError(AppError):
    """会话不存在或不属于当前用户"""

    status_code = status.HTTP_404_NOT_FOUND
    code = "CHAT_THREAD_NOT_FOUND"
    message = "会话不存在或者不属于当前用户"
