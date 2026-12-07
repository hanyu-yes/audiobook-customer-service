from typing import Any, Literal

from pydantic import BaseModel


class CurrentUser(BaseModel):
    user_id: str
    role: Literal["user", "admin"]
    nickname: str | None = None
    access_token: str


class AgentRunRequest(BaseModel):
    conversation_id: str
    message: list[dict[str, Any]]
    history: list[dict[str, Any]]
