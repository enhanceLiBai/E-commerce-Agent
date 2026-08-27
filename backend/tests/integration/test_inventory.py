"""库存查询集成测试（US4）：有货/缺货/商品不存在 404。"""

import asyncio
import uuid
from decimal import Decimal

import httpx
from httpx import ASGITransport

from src.main import app
from src.models import Inventory, Product
from src.models.base import async_session_factory


async def _seed(embedding: list[float]) -> tuple[str, str]:
    """创建「有货」与「缺货」两个商品，返回 (有货 id, 缺货 id)。"""
    async with async_session_factory() as session:
        p1 = Product(
            name="轻便跑步鞋", description="测试", price=Decimal("299.00"),
            category="测试", embedding=embedding,
        )
        p2 = Product(
            name="入耳式运动耳机", description="测试", price=Decimal("199.00"),
            category="测试", embedding=embedding,
        )
        session.add_all([p1, p2])
        await session.flush()
        session.add(Inventory(product_id=p1.id, quantity=50))
        session.add(Inventory(product_id=p2.id, quantity=0))
        await session.commit()
        return str(p1.id), str(p2.id)


async def _get(product_id: str) -> httpx.Response:
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get(f"/api/products/{product_id}/inventory")


def test_inventory_in_stock(embedding_vector: list[float]) -> None:
    in_stock_id, _ = asyncio.run(_seed(embedding_vector))
    resp = asyncio.run(_get(in_stock_id))
    assert resp.status_code == 200
    data = resp.json()
    assert data["in_stock"] is True
    assert data["quantity"] == 50


def test_inventory_out_of_stock(embedding_vector: list[float]) -> None:
    _, out_id = asyncio.run(_seed(embedding_vector))
    resp = asyncio.run(_get(out_id))
    assert resp.status_code == 200
    assert resp.json()["in_stock"] is False


def test_inventory_not_found(embedding_vector: list[float]) -> None:
    asyncio.run(_seed(embedding_vector))
    resp = asyncio.run(_get(str(uuid.uuid4())))
    assert resp.status_code == 404
