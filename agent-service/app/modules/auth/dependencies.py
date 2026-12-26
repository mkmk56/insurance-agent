from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.infra.database import get_session
from app.modules.auth.models import User
from app.modules.auth.security import decode_token

bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized_error() -> AppError:
    return AppError(
        "Invalid or expired token",
        code="UNAUTHORIZED",
        status_code=401,
    )


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    """Resolve the logged-in user from ``Authorization: Bearer <token>``."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized_error()
    try:
        user_id = decode_token(credentials.credentials, "access")
    except ValueError as exc:
        raise unauthorized_error() from exc

    user = await session.get(User, user_id)
    if user is None or user.status != "active":
        raise unauthorized_error()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
