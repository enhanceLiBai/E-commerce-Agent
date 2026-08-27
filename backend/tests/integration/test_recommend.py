"""商品推荐集成测试（US1）：真实 DB + 确定性嵌入，验证「返回商品」与「无结果→澄清」。"""

import asyncio
from decimal import Decimal

from langchain_core.messages import HumanMessage
from sqlalchemy import select

from src.agents.prompts import RECOMMEND_CLARIFY
from src.agents.state import AgentState
from src.agents.tools.recommend import recommend_tool
from src.models import Inventory, Product
from src.models.base import async_session_factory
from src.rag import retriever as retriever_module
from src.services import recommend as recommend_module


async def _seed_products(embedding: list[float]) -> None:
    """插入一个「有货」与一个「缺货」商品。"""
    async with async_session_factory() as session:
        for name, stock in (("轻便跑步鞋", 50), ("无线降噪耳机", 0)):
            product = Product(
                name=name,
                description="测试商品",
                price=Decimal("299.00"),
                category="测试",
                embedding=embedding,
            )
            session.add(product)
            await session.flush()
            session.add(Inventory(product_id=product.id, quantity=stock))
        await session.commit()


def test_recommend_returns_products(embedding_vector: list[float], monkeypatch) -> None:
    """有商品时，推荐工具应返回含商品名、价格与库存状态的文本。

    阈值过滤依赖真实语义相似度，而测试用 hash 假嵌入无法产生相似度，
    故此处替换检索为「直查全部商品」，单独验证推荐组装逻辑（检索+阈值另测）。
    """
    asyncio.run(_seed_products(embedding_vector))

    async def _search_all(session, query_text, top_k, **_kw):
        result = await session.execute(select(Product).limit(top_k))
        return list(result.scalars().all())

    monkeypatch.setattr(recommend_module, "search_products", _search_all)

    async def run() -> dict:
        state = AgentState(messages=[HumanMessage(content="想买跑鞋")], user_id="u1")
        return await recommend_tool(state)

    text = (asyncio.run(run()))["tool_result"]
    assert "轻便跑步鞋" in text
    assert "¥299.00" in text
    assert "有货" in text
    assert "缺货" in text  # 耳机库存为 0，应展示缺货


def test_recommend_clarify_when_empty() -> None:
    """无商品时，推荐工具应返回澄清追问话术（clean_tables 已保证空库）。"""

    async def run() -> dict:
        state = AgentState(messages=[HumanMessage(content="想买跑鞋")], user_id="u1")
        return await recommend_tool(state)

    result = asyncio.run(run())
    assert result["tool_result"] == RECOMMEND_CLARIFY


def test_search_products_threshold_filter(monkeypatch) -> None:
    """阈值过滤应保留高相似度商品、过滤低相似度噪声（用真实可控向量）。"""
    query_vec = [1.0] + [0.0] * 1023  # 方向 e0

    class _FixedEmbedder:
        dimension = 1024

        def embed(self, texts: list[str]) -> list[list[float]]:
            return [query_vec for _ in texts]

    monkeypatch.setattr(retriever_module, "get_embedder", lambda: _FixedEmbedder())

    async def seed() -> None:
        async with async_session_factory() as session:
            session.add_all(
                [
                    # cosine(query, 商品)=1.0，应保留
                    Product(name="高相似商品", price=Decimal("10.00"), category="x",
                            embedding=[1.0] + [0.0] * 1023),
                    # cosine(query, 商品)=0.0，应被过滤
                    Product(name="低相似商品", price=Decimal("20.00"), category="y",
                            embedding=[0.0, 1.0] + [0.0] * 1022),
                ]
            )
            await session.commit()

    asyncio.run(seed())

    async def run() -> list[Product]:
        async with async_session_factory() as session:
            return await retriever_module.search_products(
                session, "测试", 5, min_similarity=0.5, similarity_ratio=0.75
            )

    names = [p.name for p in asyncio.run(run())]
    assert "高相似商品" in names
    assert "低相似商品" not in names
