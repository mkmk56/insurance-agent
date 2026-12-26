from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.infra.database import get_session
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
)
from app.modules.auth.service import (
    AuthService,
    build_auth_response,
    build_refresh_token,
)

router = APIRouter(prefix="/api/v1/auth", tags=["认证接口"])


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AuthService:
    return AuthService(session)


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.auth.refresh_cookie_name,
        value=token,
        max_age=settings.auth.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.auth.refresh_cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.auth.refresh_cookie_name,
        path="/api/v1/auth",
        secure=settings.auth.refresh_cookie_secure,
        httponly=True,
        samesite="lax",
    )


@router.post("/register", response_model=AuthResponse, summary="用户注册")
async def register(
    payload: RegisterRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    user = await service.register(payload)
    _set_refresh_cookie(response, build_refresh_token(user))
    return build_auth_response(user)


@router.post("/login", response_model=AuthResponse, summary="用户登录")
async def login(
    payload: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    user = await service.login(payload)
    _set_refresh_cookie(response, build_refresh_token(user))
    return build_auth_response(user)


@router.post("/refresh", response_model=AuthResponse, summary="刷新 access token")
async def refresh_access_token(
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    refresh_token = request.cookies.get(settings.auth.refresh_cookie_name)
    user = await service.refresh(refresh_token)
    _set_refresh_cookie(response, build_refresh_token(user))
    return build_auth_response(user)


@router.post("/logout", response_model=LogoutResponse, summary="退出登录")
async def logout(response: Response) -> LogoutResponse:
    _clear_refresh_cookie(response)
    return LogoutResponse(ok=True)
