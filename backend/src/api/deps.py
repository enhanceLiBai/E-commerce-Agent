"""FastAPI 鉴权依赖。"""

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import User
from ..models.base import get_session
from ..services.security import decode_access_token

_bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
BearerDep = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


async def get_current_user(
    credentials: BearerDep,
    session: SessionDep,
) -> User:
    """必须登录：解析 Bearer token 并加载用户，否则 401。"""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="请先登录")
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已过期，请重新登录"
        )
    user = await _load_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在")
    return user


async def get_optional_user(
    credentials: BearerDep,
    session: SessionDep,
) -> User | None:
    """可选登录：对话本身允许匿名，售后操作需登录（FR-001）。"""
    if credentials is None:
        return None
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        return None
    return await _load_user(session, user_id)


async def _load_user(session: AsyncSession, user_id: str) -> User | None:
    """按 UUID 字符串加载用户，非法 UUID 返回 None。"""
    try:
        uid = uuid.UUID(user_id)
    except (ValueError, TypeError):
        return None
    return await session.get(User, uid)
