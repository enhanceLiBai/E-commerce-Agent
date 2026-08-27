"""对话路由：SSE 流式输出（FR-012 / SC-007）。"""

import json
import uuid
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..agents import tools  # noqa: F401  # 先触发工具注册，再构建图
from ..agents.graph import build_graph
from ..agents.prompts import FALLBACK_REPLY
from ..agents.state import AgentState, Intent
from ..api.deps import get_optional_user
from ..models import User
from ..models.base import get_session
from ..services import conversation as conversation_service
from ..services.conversation import ConversationForbiddenError

router = APIRouter(prefix="/api", tags=["chat"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]

_graph = build_graph()


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str


def _sse(event: str, data: dict) -> str:
    """构造一条 SSE 帧。"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    user: Annotated[User | None, Depends(get_optional_user)],
    session: SessionDep,
) -> StreamingResponse:
    """处理一轮对话并以 SSE 流式返回回复。"""
    user_id = str(user.id) if user else None
    try:
        conversation = await conversation_service.get_or_create_conversation(
            session, user_id, payload.conversation_id
        )
    except ConversationForbiddenError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    turn_count = await conversation_service.add_user_message(
        session, conversation.id, payload.message
    )
    await session.commit()

    history = await conversation_service.load_context_messages(
        session, conversation.id, turn_count
    )
    seed_messages = [
        HumanMessage(content=c) if role == "user" else AIMessage(content=c)
        for role, c in history
    ]
    seed_messages.append(HumanMessage(content=payload.message))
    initial_state = AgentState(messages=seed_messages, user_id=user_id)

    async def event_stream() -> AsyncGenerator[str, None]:
        parts: list[str] = []
        intent = Intent.FALLBACK
        # 同时取 token 级消息流（messages）与意图（updates），避免二次调用图
        async for mode, data in _graph.astream(
            initial_state, stream_mode=["messages", "updates"]
        ):
            if mode == "updates":
                for node, update in data.items():
                    if node == "classify" and update.get("intent") is not None:
                        intent = update["intent"]
            elif mode == "messages":
                message, _metadata = data
                if message is None:
                    continue
                content = (
                    message.content if isinstance(message.content, str)
                    else str(message.content or "")
                )
                if content:
                    parts.append(content)
                    yield _sse("token", {"delta": content})

        final_text = "".join(parts) or FALLBACK_REPLY
        yield _sse(
            "done",
            {"conversation_id": str(conversation.id), "intent": intent.value},
        )
        # 助手回复落库，供审计与历史查询
        await conversation_service.add_assistant_message(
            session, uuid.UUID(str(conversation.id)), final_text
        )
        await session.commit()

    return StreamingResponse(event_stream(), media_type="text/event-stream")
