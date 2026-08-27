"""订单服务：按用户查询订单，严格校验归属（FR-002 越权 100% 拒绝）。"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Order
from ..models.enums import OrderStatus

STATUS_LABELS = {
    OrderStatus.PENDING_PAYMENT.value: "待支付",
    OrderStatus.PAID.value: "已支付",
    OrderStatus.SHIPPED.value: "已发货",
    OrderStatus.IN_TRANSIT.value: "运输中",
    OrderStatus.DELIVERED.value: "已签收",
}


async def list_orders_for_user(session: AsyncSession, user_id: str) -> list[Order]:
    """按用户查询订单（items 经 selectin 预加载，无 N+1）。"""
    stmt = (
        select(Order)
        .where(Order.user_id == uuid.UUID(user_id))
        .order_by(Order.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_order_for_user(
    session: AsyncSession, user_id: str, order_no: str
) -> Order | None:
    """按订单号查询；仅当订单归属当前用户时返回，否则 None（不泄露存在性）。"""
    stmt = select(Order).where(
        Order.order_no == order_no,
        Order.user_id == uuid.UUID(user_id),
    )
    return await session.scalar(stmt)


def format_orders(orders: list[Order]) -> str:
    """把订单列表格式化为面向用户的文本。"""
    if not orders:
        return "你目前还没有订单。"
    lines = ["你的订单如下："]
    for order in orders:
        label = STATUS_LABELS.get(order.status, order.status)
        lines.append(f"- {order.order_no}｜{label}｜¥{order.total_amount}")
    return "\n".join(lines)
