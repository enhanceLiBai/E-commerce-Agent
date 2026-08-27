"""RAG 检索诊断：对比不同 query 变体的语义检索效果（真实嵌入 + 真实 DB）。

用法（在 backend/ 目录）：
    python -m scripts._diagnose_rag
"""

import asyncio
import math

from sqlalchemy import select

from src.models import Product
from src.models.base import async_session_factory
from src.rag.embeddings import get_embedder

QUERIES = [
    "想买一双跑鞋",
    "跑鞋",
    "跑步鞋 运动鞋 缓震",
    "一双轻便的跑步鞋",
]


def cosine_sim(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0


async def main() -> None:
    embedder = get_embedder()
    async with async_session_factory() as session:
        products = (
            await session.execute(select(Product).where(Product.embedding.is_not(None)))
        ).scalars().all()

    query_vecs = embedder.embed(QUERIES)  # 同步网络调用

    for q_text, q_vec in zip(QUERIES, query_vecs):
        print(f"\n=== Query: 「{q_text}」 ===")
        scored = [
            (cosine_sim(q_vec, p.embedding), p.name, p.category)
            for p in products
            if p.embedding is not None
        ]
        scored.sort(key=lambda x: -x[0])
        for sim, name, cat in scored[:8]:
            print(f"  {sim:.4f}  {name}  [{cat}]")


if __name__ == "__main__":
    asyncio.run(main())
