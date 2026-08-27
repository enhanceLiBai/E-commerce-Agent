"""库存查询工具（US4）。"""

from typing import Any

from ...models.base import async_session_factory
from ...rag.retriever import search_products
from ...services.inventory import format_inventory, get_inventory
from ..graph import register_tool
from ..prompts import ERROR_PRODUCT_NOT_FOUND
from ..state import AgentState, Intent


@register_tool(Intent.INVENTORY)
async def inventory_tool(state: AgentState) -> dict[str, Any]:
    """按用户提到的商品语义匹配后查询库存。

    优先使用指代消解后的 ``state.query``，回退到最后一条用户消息原文。
    """
    last = state.messages[-1]
    fallback = last.content if isinstance(last.content, str) else str(last.content)
    text = state.query or fallback
    async with async_session_factory() as session:
        products = await search_products(session, text, 1)
        if not products:
            return {"tool_result": ERROR_PRODUCT_NOT_FOUND}
        product = products[0]
        inventory = await get_inventory(session, str(product.id))
    return {"tool_result": format_inventory(product, inventory)}
