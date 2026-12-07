from fastapi import APIRouter

from atguigu.app.dependencies import SessionDep, UserRoleDep
from atguigu.app.schemas import (
    AccountProfile,
    DemoTokenRequest,
    DemoTokenResponse,
    LoginRequest,
    RegisterRequest,
)
from atguigu.app.services.auth import (
    create_demo_token,
    get_account_profile,
    login_user,
    register_user,
)

router = APIRouter(prefix="/api/v1/auth", tags=["演示账号认证"])


@router.post("/demo-token", description="获取演示账号的 JWT，user_001 对应用户库中真实听友账号")
async def demo_token_endpoint(payload: DemoTokenRequest) -> DemoTokenResponse:
    return create_demo_token(payload.username)


@router.post("/register", description="注册听友账号并直接签发 JWT")
async def register_endpoint(payload: RegisterRequest, session: SessionDep) -> DemoTokenResponse:
    return await register_user(session, payload)


@router.post("/login", description="用户名 + 密码登录")
async def login_endpoint(payload: LoginRequest, session: SessionDep) -> DemoTokenResponse:
    return await login_user(session, payload)


@router.get("/me", description="获取当前登录用户信息，包含听书业务用户 ID")
async def me_endpoint(current_user: UserRoleDep, session: SessionDep) -> AccountProfile:
    return await get_account_profile(session, current_user)
