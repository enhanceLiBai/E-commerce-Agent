"""库存服务：按商品查询库存状态（FR-007）。"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Inventory, Product


async def get_product(session: AsyncSession, product_id: str) -> Product | None:
    """按 id 加载商品，非法 id 返回 None。"""
    try:
        pid = uuid.UUID(product_id)
    except (ValueError, TypeError):
        return None
    return await session.get(Product, pid)


async def get_inventory(session: AsyncSession, product_id: str) -> Inventory | None:
    """按商品 id 加载库存，非法 id 返回 None。"""
    try:
        pid = uuid.UUID(product_id)
    except (ValueError, TypeError):
        return None
    return await session.get(Inventory, pid)


def format_inventory(product: Product, inventory: Inventory | None) -> str:
    """把库存状态格式化为面向用户的文本。"""
    quantity = inventory.quantity if inventory else 0
    if quantity > 0:
        return f"{product.name} 有货，当前库存 {quantity} 件。"
    return f"{product.name} 目前缺货。如需替代商品，可以告诉我你的需求。"
