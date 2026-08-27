"""退款申请工具（US3）。"""

import re
from typing import Any

from ...models.base import async_session_factory
from ...services.refund import apply_refund
from ..graph import register_tool
from ..prompts import ERROR_NOT_AUTHENTICATED
from ..state import AgentState, Intent

_ORDER_NO_RE = re.compile(r"ORD-\d+-\d+", re.IGNORECASE)


def _extract_order_no(text: str) -> str | None:
    """从文本中提取订单号（形如 ORD-2026-0001）。"""
    match = _ORDER_NO_RE.search(text)
    return match.group(0).upper() if match else None


@register_tool(Intent.REFUND)
async def refund_tool(state: AgentState) -> dict[str, Any]:
    """判断订单能否退款，符合则生成 pending 申请。"""
    if not state.user_id:
        return {"tool_result": ERROR_NOT_AUTHENTICATED}

    last = state.messages[-1]
    text = last.content if isinstance(last.content, str) else str(last.content)
    order_no = state.current_order_no or _extract_order_no(text)
    if not order_no:
        return {
            "tool_result": "请告诉我你想退款的订单号，例如「退款订单 ORD-2026-0001」。"
        }

    async with async_session_factory() as session:
        result = await apply_refund(session, state.user_id, order_no)
    return {"tool_result": result.message}
