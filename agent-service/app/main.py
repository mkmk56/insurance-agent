import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from app.agents.insurance_advicor import init_insurance_agent
from app.common.exceptions import register_exception_handlers
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.infra.checkpointer import init_checkpointer, close_checkpointer

# 初始化日志系统
configure_logging(settings.logging.level)
logger = get_logger(__name__)


# 生命周期管理（预留）
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"【{settings.app.name}】应用启动中...")
    from app.infra.database import check_database, close_database
    from app.infra.schema_compat import ensure_schema_compatibility
    try:
        await check_database()
        await ensure_schema_compatibility()
        checkpointer = await init_checkpointer()
        agent = await init_insurance_agent(checkpointer)
        app.state.checkpointer = checkpointer
        app.state.agent = agent
        yield
    finally:
        logger.info("应用关闭中... ")
        #关闭数据库连接池
        await close_database()
        #关闭检查pointer
        await close_checkpointer()


app = FastAPI(
    title=settings.app.name,
    debug=settings.app.debug,
    lifespan=lifespan,
)

register_exception_handlers(app)

from app.modules.auth.router import router as auth_router

app.include_router(auth_router)
from app.modules.product.router import router as product_router

app.include_router(product_router)
from app.modules.pricing.router import router as pricing_router

app.include_router(pricing_router)
from app.modules.insurance_plan.router import router as insurance_plan_router

app.include_router(insurance_plan_router)
from app.modules.policy.router import router as policy_router

from app.modules.chat.router import router as chat_router
app.include_router(chat_router)

app.include_router(policy_router)
from app.modules.claim.router import (
    claim_guides_router,
    claims_router,
)

app.include_router(claims_router)
app.include_router(claim_guides_router)
from app.modules.order.router import router as order_router

app.include_router(order_router)
from app.modules.chat_thread.router import router as chat_thread_router

app.include_router(chat_thread_router)


@app.get("/health", summary="健康检测接口")
async def health_check() -> dict[str, str]:
    logger.info("执行健康检查")
    return {"status": "ok"}

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app.host,
        port=settings.app.port,
        reload=False,
        loop= "asyncio:SelectorEventLoop"
        if sys.platform == "win32" else "auto",
    )
