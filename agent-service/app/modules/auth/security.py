from datetime import timedelta
from typing import Literal
from uuid import uuid4

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from app.common.utils import utc_now
from app.core.config import settings

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password, password_hash)
    except PwdlibError, ValueError:
        # 种子数据里的占位 hash 不是合法 argon2 字符串，按凭证错误处理。
        return False


def _create_token(
    user_id: int,
    token_type: Literal["access", "refresh"],
    expires_delta: timedelta,
) -> str:
    now = utc_now()
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "jti": uuid4().hex,
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(
        payload,
        settings.auth.secret_key,
        algorithm=settings.auth.algorithm,
    )


def create_access_token(user_id: int) -> str:
    return _create_token(
        user_id,
        "access",
        timedelta(minutes=settings.auth.access_token_expire_minutes),
    )


def create_refresh_token(user_id: int) -> str:
    return _create_token(
        user_id,
        "refresh",
        timedelta(days=settings.auth.refresh_token_expire_days),
    )


def decode_token(token: str, expected_type: Literal["access", "refresh"]) -> int:
    """Decode a JWT and return its user id.

    Raises ``ValueError`` for any invalid, expired, or wrong-type token so the
    caller can convert it to the documented business error code.
    """
    try:
        payload = jwt.decode(
            token,
            settings.auth.secret_key,
            algorithms=[settings.auth.algorithm],
        )
    except InvalidTokenError as exc:
        raise ValueError("Invalid or expired token") from exc

    if payload.get("type") != expected_type:
        raise ValueError("Invalid or expired token")

    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid or expired token") from exc

    if user_id <= 0:
        raise ValueError("Invalid or expired token")
    return user_id
