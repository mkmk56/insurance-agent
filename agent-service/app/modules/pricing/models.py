from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class ProductPricingSchema(Base, CreateAtMixin):
    """产品动态保费试算表单模板。"""

    __tablename__ = "product_pricing_schemas"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    product_id: Mapped[int] = mapped_column(BigInteger)
    scenario: Mapped[str] = mapped_column(String(80))
    schema_version: Mapped[str] = mapped_column(String(80))
    schema_json: Mapped[dict[str, Any]] = mapped_column(JSONB)
    schema_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    activated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class InsurerApiAdapter(Base, CreateAtMixin, UpdateAtMixin):
    """保险公司保费试算适配器。"""

    __tablename__ = "insurer_api_adapters"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    insurer_code: Mapped[str] = mapped_column(String(80), unique=True)
    adapter_type: Mapped[str] = mapped_column(String(40))
    adapter_name: Mapped[str] = mapped_column(String(120))
    base_url: Mapped[str | None] = mapped_column(String(500))
    auth_type: Mapped[str] = mapped_column(String(40), default="none")
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="active")


class ProductPricingBinding(Base, CreateAtMixin, UpdateAtMixin):
    """产品、模板和保险公司适配器之间的绑定。"""

    __tablename__ = "product_pricing_bindings"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    product_id: Mapped[int] = mapped_column(BigInteger)
    pricing_schema_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    adapter_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    external_product_code: Mapped[str] = mapped_column(String(120))
    api_code: Mapped[str] = mapped_column(String(120))
    field_mapping: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    response_mapping: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    mock_config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="active")


class PremiumQuote(Base, CreateAtMixin):
    """一次保费试算的持久化快照。"""

    __tablename__ = "premium_quotes"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    product_id: Mapped[int] = mapped_column(BigInteger)
    request_params: Mapped[dict[str, Any]] = mapped_column(JSONB)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB)
    total_premium: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    pricing_mode: Mapped[str] = mapped_column(String(30))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    pricing_schema_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    schema_version: Mapped[str | None] = mapped_column(String(80))
    adapter_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    answers: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    external_request: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    external_response: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
