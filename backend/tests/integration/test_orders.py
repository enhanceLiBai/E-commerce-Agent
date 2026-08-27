"""订单查询集成测试（US2）：本人订单成功、越权不泄露、未登录 401。"""

import asyncio
from decimal import Decimal

import httpx
from httpx import ASGITransport

from src.main import app
from src.models import Order, User
from src.models.base import async_session_factory
from src.models.enums import OrderStatus
from src.services.orders import get_order_for_user, list_orders_for_user
from src.services.security import create_access_token


async def _seed() -> tuple[str, str, str]:
    """创建两个用户各一条订单，返回 (user1_id, user2_id, user2 订单号)。"""
    async with async_session_factory() as session:
        u1 = User(username="alice", password_hash="x")
        u2 = User(username="bob", password_hash="x")
        session.add_all([u1, u2])
        await session.flush()
        session.add(
            Order(
                order_no="ORD-2026-0001",
                user_id=u1.id,
                status=OrderStatus.DELIVERED.value,
                total_amount=Decimal("299.00"),
            )
        )
        session.add(
            Order(
                order_no="ORD-2026-0002",
                user_id=u2.id,
                status=OrderStatus.PENDING_PAYMENT.value,
                total_amount=Decimal("599.00"),
            )
        )
        await session.commit()
        return str(u1.id), str(u2.id), "ORD-2026-0002"


def test_list_orders_returns_only_own() -> None:
    """按用户查询应只返回本人订单，不包含他人订单。"""
    u1_id, _, _ = asyncio.run(_seed())

    async def run() -> list[Order]:
        async with async_session_factory() as session:
            return await list_orders_for_user(session, u1_id)

    orders = asyncio.run(run())
    assert [o.order_no for o in orders] == ["ORD-2026-0001"]


def test_get_order_for_user_rejects_other() -> None:
    """查询他人订单号应返回 None（不泄露存在性）。"""
    u1_id, _, other_order_no = asyncio.run(_seed())

    async def run() -> Order | None:
        async with async_session_factory() as session:
            return await get_order_for_user(session, u1_id, other_order_no)

    assert asyncio.run(run()) is None


async def _get_orders(token: str | None) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.get("/api/orders", headers=headers)


def test_orders_route_requires_login() -> None:
    """未登录访问订单接口应 401。"""
    asyncio.run(_seed())
    resp = asyncio.run(_get_orders(None))
    assert resp.status_code == 401


def test_orders_route_returns_only_own() -> None:
    """登录后订单接口只返回本人订单，不泄露他人订单。"""
    u1_id, _, _ = asyncio.run(_seed())
    resp = asyncio.run(_get_orders(create_access_token(u1_id)))
    assert resp.status_code == 200
    order_nos = [o["order_no"] for o in resp.json()]
    assert order_nos == ["ORD-2026-0001"]
