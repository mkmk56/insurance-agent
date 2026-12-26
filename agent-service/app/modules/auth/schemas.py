from typing import Any

from pydantic import BaseModel


class RegisterRequest(BaseModel):
    """注册请求。

    字段故意使用宽松类型并在服务层校验，以便按照接口文档返回
    ``INVALID_REGISTER_REQUEST``，而不是框架默认的 422。
    """

    username: Any = None
    email: Any = None
    password: Any = None


class LoginRequest(BaseModel):
    username: Any = None
    password: Any = None


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    display_name: str | None = None
    # 接口文档第 2 节与第 5 节分别使用了两种写法，二者同时返回以兼容客户端。
    displayName: str | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    user: UserResponse


class LogoutResponse(BaseModel):
    ok: bool
