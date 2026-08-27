"""商品推荐工具（US1）。"""

from typing import Any

from ...models.base import async_session_factory
from ...services.recommend import build_recommendation
from ..graph import register_tool
from ..prompts import RECOMMEND_CLARIFY
from ..state import AgentState, Intent


@register_tool(Intent.RECOMMEND)
async def recommend_tool(state: AgentState) -> dict[str, Any]:
    """语义检索相关商品并组装推荐；无结果时返回澄清追问话术。

    优先使用指代消解后的 ``state.query``，回退到最后一条用户消息原文。
    """
    last = state.messages[-1]
    fallback = last.content if isinstance(last.content, str) else str(last.content)
    text = state.query or fallback
    async with async_session_factory() as session:
        result = await build_recommendation(session, text)
    if result is None:
        return {"tool_result": RECOMMEND_CLARIFY}
    return {"tool_result": result}
