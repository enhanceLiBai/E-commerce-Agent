"""订单查询工具（US2）。"""

from typing import Any

from ...models.base import async_session_factory
from ...services.orders import format_orders, list_orders_for_user
from ..graph import register_tool
from ..prompts import ERROR_NOT_AUTHENTICATED
from ..state import AgentState, Intent


@register_tool(Intent.ORDER_QUERY)
async def order_query_tool(state: AgentState) -> dict[str, Any]:
    """列出当前用户订单；未登录则引导登录（FR-001）。"""
    if not state.user_id:
        return {"tool_result": ERROR_NOT_AUTHENTICATED}
    async with async_session_factory() as session:
        orders = await list_orders_for_user(session, state.user_id)
    return {"tool_result": format_orders(orders)}
