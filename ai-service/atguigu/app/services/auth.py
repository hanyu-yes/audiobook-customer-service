import jwt
from fastapi import HTTPException, status

from atguigu.app.schemas import CurrentUser
from atguigu.common.settings import get_settings


def get_authorized_user(authorization: str | None, required_role: str) -> CurrentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer Token必须提供")

    access_token = authorization.split(" ", 1)[1]
    current_user = decode_token(access_token)

    ROLE_HIERARCHY = {"user": 0, "admin": 1}
    if ROLE_HIERARCHY[current_user.role] < ROLE_HIERARCHY[required_role]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="当前用户没有接口访问权限")

    return current_user


def decode_token(access_token: str) -> CurrentUser:
    payload = jwt.decode(
        access_token,
        get_settings().jwt_secret,
        algorithms=[get_settings().jwt_algorithm],
    )
    return CurrentUser.model_validate({**payload, "access_token": access_token})
