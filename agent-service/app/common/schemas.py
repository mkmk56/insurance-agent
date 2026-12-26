from typing import Generic, TypeVar

from pydantic import BaseModel, Field

# 泛型类型变量 T：代表分页列表 items 里每一条数据的具体 Schema 类型
# 例如：PageResponse[ProductResponse] 时，T 就是 ProductResponse
T = TypeVar("T")


class PageResponse(BaseModel, Generic[T]):
    """
    通用分页响应模型（对应接口文档 3.3 分页列表）

    为什么用泛型 Generic[T]？
    因为产品、订单、理赔、会话等所有分页接口的外层结构完全一样（items / page / page_size / total），
    只有 items 里面的元素类型不同。用泛型写一次，全项目都能复用。
    """

    items: list[T] = Field(description="当前页数据列表")
    page: int = Field(ge=1, description="当前页码（从 1 开始）")
    page_size: int = Field(ge=1, description="每页条数")
    total: int = Field(ge=0, description="符合条件的总记录数")
