import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.common.utils import format_datetime, format_money, utc_now
from app.modules.auth.models import User
from app.modules.order.models import Order
from app.modules.order.repository import OrderRepository
from app.modules.order.schemas import (
    OrderCreateRequest,
    OrderListResponse,
    OrderResponse,
)
from app.modules.pricing.repository import PricingRepository


def _order_response(order: Order) -> OrderResponse:
    return OrderResponse(
        id=str(order.id),
        user_id=order.user_id,
        thread_id=str(order.thread_id) if order.thread_id else None,
        order_number=order.order_number,
        confirmation_id=order.confirmation_id,
        idempotency_key=order.idempotency_key,
        items=list(order.items or []),
        quote_ids=[str(quote_id) for quote_id in (order.quote_ids or [])],
        total_premium=format_money(order.total_premium) or "0.00",
        recommendation_snapshot=order.recommendation_snapshot,
        status=order.status,
        created_at=format_datetime(order.created_at) or "",
        updated_at=format_datetime(order.updated_at) or "",
    )


class OrderService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = OrderRepository(session)
        self.pricing_repository = PricingRepository(session)

    async def list_orders(self, user_id: int) -> OrderListResponse:
        orders = await self.repository.list_by_user(user_id)
        return OrderListResponse(items=[_order_response(o) for o in orders])

    async def get_order(self, order_id: UUID, user_id: int) -> OrderResponse:
        order = await self.repository.find_owned(order_id, user_id)
        if order is None:
            raise AppError(
                "Order not found",
                code="ORDER_NOT_FOUND",
                status_code=404,
            )
        return _order_response(order)

    @staticmethod
    def _quote_not_found() -> AppError:
        return AppError(
            "Quote not found",
            code="QUOTE_NOT_FOUND",
            status_code=404,
        )

    async def create_order(
        self,
        user: User,
        payload: OrderCreateRequest,
    ) -> OrderResponse:
        key = payload.idempotency_key
        key = key.strip() if isinstance(key, str) else None
        if key == "":
            key = None
        if key is not None and len(key) > 160:
            raise AppError(
                "idempotency_key is too long",
                code="INVALID_ORDER_REQUEST",
                status_code=400,
            )

        if key is not None:
            existing = await self.repository.find_by_idempotency_key(key)
            if existing is not None:
                if existing.user_id == user.id:
                    return _order_response(existing)
                raise AppError(
                    "Idempotency key already used",
                    code="IDEMPOTENCY_KEY_CONFLICT",
                    status_code=409,
                )

        quote_uuids: list[UUID] = []
        for quote_id in payload.quote_ids or []:
            if quote_id not in quote_uuids:
                quote_uuids.append(quote_id)

        input_items = payload.items or []
        for item in input_items:
            if not isinstance(item, dict):
                continue
            raw_quote_id = item.get("quote_id") or item.get("quoteId")
            if not raw_quote_id:
                continue
            try:
                quote_uuid = UUID(str(raw_quote_id))
            except (TypeError, ValueError) as exc:
                raise self._quote_not_found() from exc
            if quote_uuid not in quote_uuids:
                quote_uuids.append(quote_uuid)

        quotes = await self.pricing_repository.get_quotes_by_ids(quote_uuids)
        quotes_by_id = {quote.id: quote for quote in quotes}
        if len(quotes_by_id) != len(quote_uuids):
            raise self._quote_not_found()
        for quote in quotes:
            if quote.user_id is not None and quote.user_id != user.id:
                raise self._quote_not_found()
        ordered_quotes = [quotes_by_id[quote_id] for quote_id in quote_uuids]

        if input_items:
            order_items = [dict(item) for item in input_items]
        else:
            order_items = [
                {
                    "quote_id": str(quote.id),
                    "product_id": quote.product_id,
                }
                for quote in ordered_quotes
            ]

        total_premium = sum(
            (quote.total_premium for quote in ordered_quotes),
            Decimal(0),
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        now = utc_now()
        stamp = now.strftime("%Y%m%d%H%M%S")
        suffix = uuid4().hex[:8].upper()
        fingerprint = hashlib.sha256(
            json.dumps(
                payload.model_dump(mode="json"),
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            ).encode("utf-8")
        ).hexdigest()

        order = Order(
            id=uuid4(),
            user_id=user.id,
            thread_id=payload.thread_id,
            order_number=f"ORD-{stamp}-{suffix}",
            confirmation_id=payload.confirmation_id,
            idempotency_key=key,
            idempotency_fingerprint=fingerprint,
            items=order_items,
            quote_ids=quote_uuids,
            total_premium=total_premium,
            recommendation_snapshot=payload.recommendation_snapshot,
            status="pending_payment",
            created_at=now,
            updated_at=now,
        )
        self.repository.add(order)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            if key is not None:
                existing = await self.repository.find_by_idempotency_key(key)
                if existing is not None and existing.user_id == user.id:
                    return _order_response(existing)
            raise AppError(
                "Order conflicts with an existing order",
                code="ORDER_CONFLICT",
                status_code=409,
            ) from exc

        return _order_response(order)

    async def cancel_order(self, order_id: UUID, user_id: int) -> OrderResponse:
        order = await self.repository.find_owned(order_id, user_id)
        if order is None:
            raise AppError(
                "Order not found",
                code="ORDER_NOT_FOUND",
                status_code=404,
            )
        if order.status != "cancelled":
            order.status = "cancelled"
            order.updated_at = utc_now()
            await self.session.commit()
        return _order_response(order)
