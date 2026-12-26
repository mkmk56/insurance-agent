from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProductResponse(BaseModel):
    """保险产品响应结果"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    clause_name: str
    category: str
    insurer: str
    image_url: str | None = None
    description: str | None = None
    min_premium: Decimal | None = None
    max_premium: Decimal | None = None
    target_group: str | None = None
    highlights: list[str] = Field(default_factory=list)
    status: str

    @field_validator("highlights", mode="before")
    @classmethod
    def ensure_highlights_list(cls, value: list[str] | None) -> list[str]:
        return [] if value is None else value
