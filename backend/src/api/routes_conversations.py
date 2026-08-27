"""会话历史路由：查询会话消息（校验归属，越权 403 不泄露存在性）。"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..api.deps import get_current_user
from ..models import Conversation, Message, User
from ..models.base import get_session

router = APIRouter(prefix="/api", tags=["conversations"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]


class MessageResponse(BaseModel):
    role: str
    content: str


@router.get(
    "/conversations/{conversation_id}/messages", response_model=list[MessageResponse]
)
async def list_messages(
    conversation_id: str, user: CurrentUser, session: SessionDep
) -> list[MessageResponse]:
    """返回会话完整消息记录（数据库保留的完整历史）。"""
    try:
        cid = uuid.UUID(conversation_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在。"
        ) from None

    conversation = await session.get(Conversation, cid)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="你没有权限访问该会话。"
        )

    rows = await session.execute(
        select(Message)
        .where(Message.conversation_id == cid)
        .order_by(Message.created_at)
    )
    return [MessageResponse(role=m.role, content=m.content) for m in rows.scalars().all()]
