from typing import Any, Literal

from pydantic import BaseModel


class ChatMessageRequest(BaseModel):
    message_id: str
    type: Literal["text", "object"]
    content: dict[str, Any]


class CurrentUser(BaseModel):
    user_id: str
    role: Literal["user", "staff", "admin"] = "user"
    nickname: str | None = None


class ReplyRequest(BaseModel):
    text: str


class DemoTokenRequest(BaseModel):
    username: str = "user_001"


class RegisterRequest(BaseModel):
    username: str
    password: str
    nickname: str | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


class DemoTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str
    nickname: str | None = None
    audio_user_id: str | None = None


class AccountProfile(BaseModel):
    user_id: str
    role: str
    nickname: str | None = None
    audio_user_id: str | None = None
