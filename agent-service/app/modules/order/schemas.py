from typing import Any
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class OrderCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    quote_ids: list[UUID] | None = Field(
        default=None,
        validation_alias=AliasChoices("quote_ids", "quoteIds"),
    )
    idempotency_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("idempotency_key", "idempotencyKey"),
    )
    thread_id: UUID | None = Field(
        default=None,
        validation_alias=AliasChoices("thread_id", "threadId"),
    )
    confirmation_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("confirmation_id", "confirmationId"),
    )
    items: list[dict[str, Any]] | None = None
    recommendation_snapshot: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "recommendation_snapshot",
            "recommendationSnapshot",
        ),
    )


class OrderResponse(BaseModel):
    id: str
    user_id: int
    thread_id: str | None = None
    order_number: str
    confirmation_id: str | None = None
    idempotency_key: str | None = None
    items: list[dict[str, Any]]
    quote_ids: list[str]
    total_premium: str
    recommendation_snapshot: dict[str, Any] | None = None
    status: str
    created_at: str
    updated_at: str


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
