from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.modules.auth.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from app.modules.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def _invalid_register(message: str) -> AppError:
    return AppError(
        message,
        code="INVALID_REGISTER_REQUEST",
        status_code=400,
    )


def _user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        displayName=user.display_name,
    )


def build_auth_response(user: User) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user.id),
        token_type="Bearer",
        user=_user_response(user),
    )


def build_refresh_token(user: User) -> str:
    return create_refresh_token(user.id)


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = UserRepository(session)

    async def register(self, payload: RegisterRequest) -> User:
        raw_username = payload.username
        raw_email = payload.email
        raw_password = payload.password

        if not isinstance(raw_username, str) or not raw_username.strip():
            raise _invalid_register("用户名不能为空")
        username = raw_username.strip()
        if len(username) > 80:
            raise _invalid_register("用户名长度不能超过 80 个字符")

        if not isinstance(raw_email, str):
            raise _invalid_register("邮箱格式错误")
        email = raw_email.strip().lower()
        if "@" not in email or len(email) > 160:
            raise _invalid_register("邮箱格式错误")

        if not isinstance(raw_password, str) or len(raw_password) < 6:
            raise _invalid_register("密码长度至少 6 位")

        if await self.repository.exists_username_or_email(username, email):
            raise AppError(
                "用户名或邮箱已存在",
                code="USER_EXISTS",
                status_code=409,
            )

        user = User(
            username=username,
            email=email,
            password_hash=hash_password(raw_password),
            display_name=username,
            status="active",
        )
        self.repository.add(user)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppError(
                "用户名或邮箱已存在",
                code="USER_EXISTS",
                status_code=409,
            ) from exc
        await self.session.refresh(user)
        return user

    async def login(self, payload: LoginRequest) -> User:
        raw_identifier = payload.username
        raw_password = payload.password
        identifier = raw_identifier.strip() if isinstance(raw_identifier, str) else ""
        if not identifier or not isinstance(raw_password, str) or not raw_password:
            raise AppError(
                "用户名/邮箱或密码错误",
                code="INVALID_CREDENTIALS",
                status_code=400,
            )

        user = await self.repository.find_by_identifier(identifier)
        if (
            user is None
            or user.status != "active"
            or not verify_password(raw_password, user.password_hash)
        ):
            raise AppError(
                "用户名/邮箱或密码错误",
                code="INVALID_CREDENTIALS",
                status_code=400,
            )
        return user

    async def refresh(self, refresh_token: str | None) -> User:
        if not refresh_token:
            raise AppError(
                "Refresh token is invalid or expired",
                code="INVALID_REFRESH_TOKEN",
                status_code=401,
            )
        try:
            user_id = decode_token(refresh_token, "refresh")
        except ValueError as exc:
            raise AppError(
                "Refresh token is invalid or expired",
                code="INVALID_REFRESH_TOKEN",
                status_code=401,
            ) from exc

        user = await self.repository.get(user_id)
        if user is None:
            raise AppError(
                "User not found",
                code="USER_NOT_FOUND",
                status_code=404,
            )
        if user.status != "active":
            raise AppError(
                "User is inactive",
                code="INACTIVE_USER",
                status_code=400,
            )
        return user
