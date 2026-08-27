"""商品问答工具（US5，RAG）。"""

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from ...config import get_settings
from ...models.base import async_session_factory
from ...rag.retriever import search_knowledge
from ..graph import register_tool
from ..llm import get_chat_model
from ..prompts import PRODUCT_QA_REPLY_SYSTEM
from ..state import AgentState, Intent

settings = get_settings()


@register_tool(Intent.PRODUCT_QA)
async def product_qa_tool(state: AgentState) -> dict[str, Any]:
    """检索知识库并用 LLM 基于检索结果回答；无答案时诚实说明不编造（FR-008）。

    优先使用指代消解后的 ``state.query``，回退到最后一条用户消息原文。
    """
    last = state.messages[-1]
    fallback = last.content if isinstance(last.content, str) else str(last.content)
    text = state.query or fallback
    async with async_session_factory() as session:
        entries = await search_knowledge(session, text, settings.qa_top_k)
    if not entries:
        return {
            "tool_result": "抱歉，暂时没有找到相关信息。建议转人工客服进一步咨询。"
        }

    context = "\n".join(entry.content for entry in entries)
    llm = get_chat_model(temperature=0.2)
    reply = await llm.ainvoke(
        [
            SystemMessage(content=PRODUCT_QA_REPLY_SYSTEM),
            HumanMessage(content=f"知识片段：\n{context}\n\n用户问题：{text}"),
        ]
    )
    return {"tool_result": reply.content}
