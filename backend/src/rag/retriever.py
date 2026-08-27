"""向量检索：pgvector 语义检索商品与知识条目。

嵌入调用为同步外部 I/O，用 ``asyncio.to_thread`` 包装以不阻塞事件循环。
"""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import KnowledgeEntry, Product
from ..models.enums import KnowledgeKind
from .embeddings import get_embedder


async def _embed_query(text: str) -> list[float]:
    embedder = get_embedder()
    return (await asyncio.to_thread(embedder.embed, [text]))[0]


async def search_products(
    session: AsyncSession,
    query_text: str,
    top_k: int,
    *,
    min_similarity: float | None = None,
    similarity_ratio: float = 0.75,
) -> list[Product]:
    """语义检索最相关的 top-k 个商品（余弦相似度）。

    ``min_similarity`` 非 None 时启用阈值过滤：保留相似度 >= ``max(min_similarity,
    top1 * similarity_ratio)`` 的商品，过滤掉明显不相关的噪声（如「跑鞋」检索出的
    耳机、瑜伽垫）。不传则原样返回 top_k（用于库存 top1 精确查找）。
    """
    query_vec = await _embed_query(query_text)
    distance = Product.embedding.cosine_distance(query_vec)

    if min_similarity is None:
        stmt = (
            select(Product)
            .where(Product.embedding.is_not(None))
            .order_by(distance)
            .limit(top_k)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    # 启用过滤：先取候选集（多于 top_k），再按相似度阈值裁剪
    candidate_k = max(top_k * 3, 10)
    stmt = (
        select(Product, distance.label("distance"))
        .where(Product.embedding.is_not(None))
        .order_by(distance)
        .limit(candidate_k)
    )
    rows = (await session.execute(stmt)).all()
    if not rows:
        return []

    top_sim = 1.0 - rows[0].distance
    threshold = max(min_similarity, top_sim * similarity_ratio)
    products: list[Product] = []
    for product, dist in rows:
        if 1.0 - dist >= threshold:
            products.append(product)
    return products[:top_k]


async def search_knowledge(
    session: AsyncSession,
    query_text: str,
    top_k: int,
    kind: KnowledgeKind | None = None,
) -> list[KnowledgeEntry]:
    """语义检索最相关的 top-k 条知识条目，可按类别过滤。"""
    query_vec = await _embed_query(query_text)
    stmt = (
        select(KnowledgeEntry)
        .where(KnowledgeEntry.embedding.is_not(None))
        .order_by(KnowledgeEntry.embedding.cosine_distance(query_vec))
        .limit(top_k)
    )
    if kind is not None:
        stmt = stmt.where(KnowledgeEntry.kind == kind.value)
    result = await session.execute(stmt)
    return list(result.scalars().all())
