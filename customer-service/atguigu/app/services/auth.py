import base64
import hashlib
import hmac
import re
import secrets

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.app.models.models import ServiceUser
from atguigu.app.schemas import (
    AccountProfile,
    CurrentUser,
    DemoTokenResponse,
    LoginRequest,
    RegisterRequest,
)
from atguigu.common.settings import get_settings

# demo 用户的 user_id 直接映射到 audio-data 用户库 user_account.id
# user_001 → 听友000002（有 VIP 订单、退款单、会员权益，演示数据最全）
DEMO_USERS: dict[str, dict[str, str]] = {
    "user_001": {"user_id": "2", "role": "user", "nickname": "听友000002"},
    "user_002": {"user_id": "16", "role": "user", "nickname": "听友000016"},
    "user_003": {"user_id": "3", "role": "user", "nickname": "听友000003"},
    "agent_001": {"user_id": "agent_001", "role": "staff", "nickname": "客服小周"},
    "admin_001": {"user_id": "admin_001", "role": "admin", "nickname": "管理员"},
}


def authorized_user(authorization: str | None, *require_role: str) -> CurrentUser:
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户身份认证失败")

    access_token = authorization.split(" ", 1)[1]
    current_user = decode_access_token(access_token)
    if current_user.role not in require_role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="暂无访问接口资源的权限")
    return current_user


def decode_access_token(access_token: str) -> CurrentUser:
    user_info_dict = jwt.decode(
        access_token,
        key=get_settings().jwt_secret,
        algorithms=[get_settings().jwt_algorithm],
    )
    return CurrentUser.model_validate(user_info_dict)


def encode_access_token(user_id: str, role: str = "user", nickname: str | None = None) -> str:
    payload = {
        "user_id": user_id,
        "role": role,
        "nickname": nickname,
    }
    return jwt.encode(payload, key=get_settings().jwt_secret, algorithm=get_settings().jwt_algorithm)


def create_demo_token(username: str) -> DemoTokenResponse:
    demo_user = DEMO_USERS.get(username)
    if demo_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"演示账号不存在：{username}，可选：{'、'.join(DEMO_USERS)}",
        )
    access_token = encode_access_token(
        user_id=demo_user["user_id"],
        role=demo_user["role"],
        nickname=demo_user["nickname"],
    )
    return DemoTokenResponse(
        access_token=access_token,
        user_id=demo_user["user_id"],
        role=demo_user["role"],
        nickname=demo_user["nickname"],
        audio_user_id=demo_user["user_id"] if demo_user["role"] == "user" else None,
    )


USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,32}$")
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 64
PASSWORD_ITERATIONS = 260_000
MEMBER_KEY_PREFIX = "member_"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ITERATIONS,
        base64.b64encode(salt).decode(),
        base64.b64encode(digest).decode(),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), base64.b64decode(salt_b64), int(iterations)
        )
        return hmac.compare_digest(digest, base64.b64decode(digest_b64))
    except (ValueError, TypeError):
        return False


def _token_for_service_user(user: ServiceUser) -> DemoTokenResponse:
    user_id = f"{MEMBER_KEY_PREFIX}{user.id}"
    access_token = encode_access_token(user_id=user_id, role=user.role, nickname=user.nickname)
    return DemoTokenResponse(
        access_token=access_token,
        user_id=user_id,
        role=user.role,
        nickname=user.nickname,
        audio_user_id=user.audio_user_id,
    )


async def register_user(session: AsyncSession, payload: RegisterRequest) -> DemoTokenResponse:
    username = payload.username.strip()
    if not USERNAME_PATTERN.fullmatch(username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名需为 3-32 位字母、数字或下划线",
        )
    if username in DEMO_USERS:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该用户名为系统保留账号")
    if not PASSWORD_MIN_LENGTH <= len(payload.password) <= PASSWORD_MAX_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"密码长度需为 {PASSWORD_MIN_LENGTH}-{PASSWORD_MAX_LENGTH} 位",
        )
    nickname = (payload.nickname or "").strip() or username
    if len(nickname) > 40:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="昵称最长 40 个字符")

    existing = await session.scalar(select(ServiceUser.id).where(ServiceUser.username == username))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="用户名已被注册")

    settings = get_settings()
    user = ServiceUser(
        username=username,
        password_hash=hash_password(payload.password),
        nickname=nickname,
        role="user",
        audio_user_id="",
    )
    session.add(user)
    try:
        await session.flush()
        user.audio_user_id = str(
            settings.register_audio_user_base
            + (user.id - 1) % settings.register_audio_user_span
        )
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="用户名已被注册")
    return _token_for_service_user(user)


async def login_user(session: AsyncSession, payload: LoginRequest) -> DemoTokenResponse:
    username = payload.username.strip()
    user = await session.scalar(select(ServiceUser).where(ServiceUser.username == username))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码不正确",
        )
    return _token_for_service_user(user)


async def get_account_profile(session: AsyncSession, current_user: CurrentUser) -> AccountProfile:
    if current_user.user_id.startswith(MEMBER_KEY_PREFIX):
        try:
            service_user_id = int(current_user.user_id.removeprefix(MEMBER_KEY_PREFIX))
        except ValueError:
            service_user_id = None
        if service_user_id is not None:
            user = await session.scalar(select(ServiceUser).where(ServiceUser.id == service_user_id))
            if user is not None:
                return AccountProfile(
                    user_id=current_user.user_id,
                    role=user.role,
                    nickname=user.nickname,
                    audio_user_id=user.audio_user_id or None,
                )
        return AccountProfile(
            user_id=current_user.user_id,
            role=current_user.role,
            nickname=current_user.nickname,
        )
    return AccountProfile(
        user_id=current_user.user_id,
        role=current_user.role,
        nickname=current_user.nickname,
        audio_user_id=current_user.user_id if current_user.role == "user" else None,
    )


async def resolve_audio_user_id(session: AsyncSession, user_key: str) -> str:
    """把注册会员的会话身份映射到听友平台真实用户 ID，其余账号原样返回。"""
    if not user_key.startswith(MEMBER_KEY_PREFIX):
        return user_key
    try:
        service_user_id = int(user_key.removeprefix(MEMBER_KEY_PREFIX))
    except ValueError:
        return user_key
    audio_user_id = await session.scalar(
        select(ServiceUser.audio_user_id).where(ServiceUser.id == service_user_id)
    )
    return audio_user_id or user_key
