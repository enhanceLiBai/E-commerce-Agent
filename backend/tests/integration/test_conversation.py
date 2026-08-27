"""会话管理集成测试（FR-009/FR-010）：多轮上下文维持与超阈值清空。"""

import asyncio

from sqlalchemy import select

from src.models import Message
from src.models.base import async_session_factory
from src.services.conversation import (
    add_assistant_message,
    add_user_message,
    get_or_create_conversation,
    load_context_messages,
)


def test_add_and_load_context() -> None:
    """多轮消息应被记录，并在未超阈值时作为上下文加载。"""

    async def run() -> list[tuple[str, str]]:
        async with async_session_factory() as session:
            conv = await get_or_create_conversation(session, None)
            await add_user_message(session, conv.id, "想买跑鞋")
            await add_assistant_message(session, conv.id, "为你找到以下商品…")
            await session.commit()
            return await load_context_messages(session, conv.id, conv.turn_count)

    history = asyncio.run(run())
    roles = [role for role, _ in history]
    assert "user" in roles
    assert "assistant" in roles


def test_load_context_cleared_over_threshold() -> None:
    """超过轮次阈值时应清空内存上下文，但数据库记录仍保留（FR-009）。"""

    async def run() -> tuple[list[tuple[str, str]], object]:
        async with async_session_factory() as session:
            conv = await get_or_create_conversation(session, None)
            await add_user_message(session, conv.id, "你好")
            await session.commit()
            cleared = await load_context_messages(session, conv.id, 999)
            return cleared, conv.id

    cleared, conv_id = asyncio.run(run())
    assert cleared == []

    async def check() -> list[Message]:
        async with async_session_factory() as session:
            return (
                await session.execute(
                    select(Message).where(Message.conversation_id == conv_id)
                )
            ).scalars().all()

    rows = asyncio.run(check())
    assert len(rows) == 1  # DB 记录完整保留，仅清空内存上下文
