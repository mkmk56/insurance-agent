from collections.abc import AsyncIterator

from fastapi.sse import ServerSentEvent
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.modules.chat.schema import ChatRequest
from app.modules.chat_thread.exceptions import ChatThreadNotFoundError
from app.modules.chat_thread.repository import ChatThreadRepository

logger = get_logger(__name__)

# 返回给前端的通用错误提示。真实原因只写日志，避免把模型厂商、地址、Key 等内部信息暴露给用户
CHAT_ERROR_MESSAGE = "智能顾问暂时无法回复，请稍后重试"


class ChatService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def chat_stream(
        self,
        user_id: int,
        request: ChatRequest,
    ) -> AsyncIterator[ServerSentEvent]:
        # 1.校验会话是否属于当前用户
        # 这里不能 raise 业务异常：本方法是异步生成器，响应头（200）随流一起发出，
        # 此时抛出的 AppError 到不了全局异常处理器，前端只会收到一个空的 200 流，什么提示都没有。
        # 所以直接发一个 error 事件，文案复用业务异常里定义好的 message
        thread = await self.repository.find_owned(
            request.thread_id,
            user_id,
        )
        if thread is None:
            yield ServerSentEvent(data=ChatThreadNotFoundError.message, event="error")
            return

        # 2.校验通过后，调用Agent
        # SSE 的响应头（200）在第一个事件发出时就已经发给前端了，
        # 之后再抛异常，HTTP 状态码已经改不了，前端只会看到连接被中断。
        # 所以流式过程中的异常必须在这里捕获，转成一个 error 事件发出去，前端才能显示提示。
        try:
            # 2.1.准备Agent输入
            _input = {"messages": [HumanMessage(content=request.message)]}
            config = {"configurable": {"thread_id": str(request.thread_id)}}

            # 2.2.使用v3协议获取异步事件流
            stream = await self.agent.astream_events(
                _input,
                config,
                version="v3",
            )

            # 2.3.只读取消息中的文本增量
            async for message in stream.messages:
                async for text in message.text:
                    yield ServerSentEvent(data=text, event="message")
        except Exception:
            # 只捕获 Exception，不捕获 CancelledError：
            # 用户中途关闭页面/断开连接属于正常取消，不应当作错误处理
            logger.exception(
                "对话流式调用失败",
                thread_id=str(request.thread_id),
                user_id=user_id,
            )
            yield ServerSentEvent(data=CHAT_ERROR_MESSAGE, event="error")
            return

        # 2.4.返回结束标识
        yield ServerSentEvent(data="[DONE]", event="done")