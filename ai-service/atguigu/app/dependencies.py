from typing import Annotated

from fastapi import Depends, Header, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.agent.harness.run.execute import AgentExecute
from atguigu.app.schemas import CurrentUser
from atguigu.app.services.admin import AdminService
from atguigu.app.services.auth import get_authorized_user
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import get_async_session

SessionDep = Annotated[AsyncSession, Depends(get_async_session)]


def require_user(authorization: Annotated[str | None, Header()] = None) -> CurrentUser:
    return get_authorized_user(authorization, "user")


def require_internal_service(
    token: Annotated[str | None, Header(alias="X-Internal-Service-Token")] = None,
):
    if token != get_settings().internal_service_token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无效的内部访问令牌")


def get_agent_executor(session: SessionDep, request: Request) -> AgentExecute:
    return AgentExecute(session, agent=request.app.state.agent)


def require_admin(authorization: Annotated[str | None, Header()] = None) -> CurrentUser:
    return get_authorized_user(authorization, "admin")


def get_admin_service(session: SessionDep) -> AdminService:
    return AdminService(session)


UserDep = Annotated[CurrentUser, Depends(require_user)]
AgentExecuteDep = Annotated[AgentExecute, Depends(get_agent_executor)]
AdminDep = Annotated[CurrentUser, Depends(require_admin)]
AdminServiceDep = Annotated[AdminService, Depends(get_admin_service)]
