"""推荐服务：语义检索 + 组装推荐（仅当前会话，不读用户历史 FR-004）。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..models import Inventory, Product
from ..rag.retriever import search_products

settings = get_settings()


async def build_recommendation(
    session: AsyncSession, message: str, top_k: int | None = None
) -> str | None:
    """根据用户消息生成推荐文本；无法给出推荐时返回 None（调用方追问澄清）。"""
    k = top_k or settings.recommend_top_k
    products = await search_products(
        session,
        message,
        k,
        min_similarity=settings.recommend_min_similarity,
        similarity_ratio=settings.recommend_similarity_ratio,
    )
    if not products:
        return None

    # 一次批量加载库存，消除 N+1 查询
    ids = [p.id for p in products]
    inv_rows = await session.execute(
        select(Inventory).where(Inventory.product_id.in_(ids))
    )
    inv_map = {inv.product_id: inv.quantity for inv in inv_rows.scalars()}

    lines: list[str] = ["为你找到以下相关商品："]
    for product in products:
        quantity = inv_map.get(product.id, 0)
        stock = "有货" if quantity > 0 else "缺货"
        lines.append(f"- {product.name}｜¥{product.price}｜{stock}")
        if product.description:
            lines.append(f"  {product.description}")
    return "\n".join(lines)
