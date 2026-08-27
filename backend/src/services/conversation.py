"""会话管理：会话创建/获取、消息持久化、轮次计数与超阈值清空语义（FR-009/FR-010）。"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..models import Conversation, Message
from ..models.enums import MessageRole

settings = get_settings()


class ConversationForbiddenError(Exception):
    """会话归属不匹配（越权访问）。"""


def should_clear_context(turn_count: int) -> bool:
    """判断当前轮次是否超过阈值、需清空内存上下文（FR-009）。"""
    return turn_count > settings.turn_limit


async def get_or_create_conversation(
    session: AsyncSession,
    user_id: str | None,
    conversation_id: str | None = None,
) -> Conversation:
    """按 id 获取会话，或创建新会话。

    归属校验：登录用户只能续用自己的会话；匿名会话可被首次登录用户绑定。
    越权时抛出 :class:`ConversationForbiddenError`。
    """
    if conversation_id:
        try:
            cid = uuid.UUID(conversation_id)
        except (ValueError, TypeError):
            cid = None
        if cid is not None:
            conv = await session.get(Conversation, cid)
            if conv is not None:
                if user_id is not None and conv.user_id is not None and str(conv.user_id) != user_id:
                    raise ConversationForbiddenError("会话归属不匹配")
                if user_id is not None and conv.user_id is None:
                    conv.user_id = uuid.UUID(user_id)
                return conv
    conv = Conversation(user_id=uuid.UUID(user_id) if user_id else None)
    session.add(conv)
    await session.flush()
    return conv


async def add_user_message(
    session: AsyncSession, conversation_id: uuid.UUID, content: str
) -> int:
    """记录用户消息并递增轮次，返回递增后的 turn_count。"""
    session.add(
        Message(conversation_id=conversation_id, role=MessageRole.USER.value, content=content)
    )
    conv = await session.get(Conversation, conversation_id)
    conv.turn_count += 1
    await session.flush()
    return conv.turn_count


async def add_assistant_message(
    session: AsyncSession, conversation_id: uuid.UUID, content: str
) -> None:
    """记录助手回复消息。"""
    session.add(
        Message(
            conversation_id=conversation_id,
            role=MessageRole.ASSISTANT.value,
            content=content,
        )
    )
    await session.flush()


async def load_context_messages(
    session: AsyncSession, conversation_id: uuid.UUID, turn_count: int
) -> list[tuple[str, str]]:
    """加载播种给 Agent 的上下文消息（不含当前输入）。

    若 turn_count 超过阈值，返回空列表，实现「仅清空内存上下文」——
    数据库完整记录保留（FR-009）。
    """
    if should_clear_context(turn_count):
        return []
    rows = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(settings.turn_limit * 2)
    )
    messages = list(reversed(rows.scalars().all()))
    return [(m.role, m.content) for m in messages]
