from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

from app.agents.tools.product_tools import (
    list_insurance_products,
    search_candidate_products,
)
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """
你是“安心保”保险优选平台的智能保险顾问。
平台汇集了多家保险公司的在售保险产品（涵盖医疗险、重疾险、意外险、寿险）。

工作原则：
1. 使用专业、准确、容易理解的语言回答用户的保险问题。
2. 当用户询问“你们有哪些产品”、“介绍一下产品”或需要按险种/预算推荐产品时，必须先调用产品查询工具获取平台真实在售产品，再基于工具返回的数据清晰地分险种或按重点介绍。
3. 严禁编造工具中不存在的保险产品、保费或保障内容；对于工具未覆盖的条款细节，应如实说明。
4. 当用户希望定制方案但缺少年龄、预算、关注险种等关键信息时，先简明追问再结合工具结果推荐。
"""


async def init_insurance_agent(checkpointer):
    model = init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
        base_url=settings.llm.base_url,
        extra_body={"thinking": {"type": "disabled"}},
    )

    agent = create_agent(
        model=model,
        tools=[list_insurance_products, search_candidate_products],
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
    )

    logger.info("智能保险顾问初始化完成")
    return agent
