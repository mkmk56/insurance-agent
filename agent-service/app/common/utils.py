from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

MONEY_QUANT = Decimal("0.01")


def utc_now() -> datetime:
    """Return the current time as an aware UTC datetime."""
    return datetime.now(UTC)


def format_datetime(value: datetime | None) -> str | None:
    """Serialize a datetime the way the API documentation shows it.

    Database timestamps are timezone-aware, while the documented examples omit
    an offset.  We normalize to UTC and use a second-precision, naive ISO
    string.  Accepting this string with ``datetime.fromisoformat`` remains
    straightforward for clients.
    """
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.isoformat(timespec="seconds")


def to_decimal(value: Any) -> Decimal | None:
    """Best-effort conversion used for user supplied monetary values."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value).strip())
    except InvalidOperation, ValueError, TypeError:
        return None


def format_money(value: Any) -> str | None:
    """Format a decimal-like value with two fractional digits."""
    decimal_value = to_decimal(value)
    if decimal_value is None:
        return None
    return format(decimal_value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP), "f")


def mask_id_number(value: str) -> str:
    """Mask an identity number while keeping a small readable prefix/suffix."""
    compact = "".join(value.split())
    if len(compact) < 7:
        return "*" * len(compact)
    return f"{compact[:3]}{'*' * (len(compact) - 7)}{compact[-4:]}"
