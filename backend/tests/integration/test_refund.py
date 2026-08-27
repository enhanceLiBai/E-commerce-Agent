"""退款集成测试（US3）：符合规则生成 pending、不符合拒绝、越权 403（mock LLM 判断）。"""

import asyncio
from decimal import Decimal
from types import SimpleNamespace

import httpx
from httpx import ASGITransport
from sqlalchemy import select

from src.main import app
from src.models import KnowledgeEntry, Order, RefundApplication, User
from src.models.base import async_session_factory
from src.models.enums import KnowledgeKind, OrderStatus, RefundStatus
from src.services import refund as refund_service
from src.services.refund import apply_refund
from src.services.security import create_access_token


async def _seed(embedding: list[float]) -> tuple[str, str, str]:
    """创建两个用户、各一订单及一条退款规则；返回 (owner_id, other_id, owner_order_no)。"""
    async with async_session_factory() as session:
        u1 = User(username="alice", password_hash="x")
        u2 = User(username="bob", password_hash="x")
        session.add_all([u1, u2])
        await session.flush()
        session.add(
            Order(
                order_no="ORD-2026-0001",
                user_id=u1.id,
                status=OrderStatus.PENDING_PAYMENT.value,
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
        session.add(
            KnowledgeEntry(
                kind=KnowledgeKind.REFUND_RULE.value,
                content="未发货订单可随时撤回并全额退款。",
                embedding=embedding,
            )
        )
        await session.commit()
        return str(u1.id), str(u2.id), "ORD-2026-0001"


def test_refund_granted_creates_pending(monkeypatch, embedding_vector: list[float]) -> None:
    """符合规则时生成 pending 申请并返回依据。"""
    owner_id, _, owner_order_no = asyncio.run(_seed(embedding_vector))

    async def fake_evaluate(order, rules_text):
        return SimpleNamespace(eligible=True, reason="未发货可退款")

    monkeypatch.setattr(refund_service, "_evaluate", fake_evaluate)

    async def run():
        async with async_session_factory() as session:
            return await apply_refund(session, owner_id, owner_order_no)

    result = asyncio.run(run())
    assert result.status == "granted"
    assert result.refund_id is not None

    async def check() -> list[RefundApplication]:
        async with async_session_factory() as session:
            return (await session.execute(select(RefundApplication))).scalars().all()

    apps = asyncio.run(check())
    assert len(apps) == 1
    assert apps[0].status == RefundStatus.PENDING.value


def test_refund_rejected_when_ineligible(monkeypatch, embedding_vector: list[float]) -> None:
    """不符合规则时拒绝且不生成申请。"""
    owner_id, _, owner_order_no = asyncio.run(_seed(embedding_vector))

    async def fake_evaluate(order, rules_text):
        return SimpleNamespace(eligible=False, reason="已签收超 7 天")

    monkeypatch.setattr(refund_service, "_evaluate", fake_evaluate)

    async def run():
        async with async_session_factory() as session:
            return await apply_refund(session, owner_id, owner_order_no)

    result = asyncio.run(run())
    assert result.status == "rejected"
    assert "不符合" in result.message

    async def check() -> list[RefundApplication]:
        async with async_session_factory() as session:
            return (await session.execute(select(RefundApplication))).scalars().all()

    assert asyncio.run(check()) == []


def test_refund_rejected_when_undecidable(monkeypatch, embedding_vector: list[float]) -> None:
    """LLM 无法判断时拒绝且不生成申请。"""
    owner_id, _, owner_order_no = asyncio.run(_seed(embedding_vector))

    async def fake_evaluate(order, rules_text):
        return None

    monkeypatch.setattr(refund_service, "_evaluate", fake_evaluate)

    async def run():
        async with async_session_factory() as session:
            return await apply_refund(session, owner_id, owner_order_no)

    result = asyncio.run(run())
    assert result.status == "rejected"
    assert "无法判断" in result.message


def test_refund_forbidden_for_other_order(embedding_vector: list[float]) -> None:
    """操作他人订单应返回 forbidden（不泄露存在性）。"""
    owner_id, _, _ = asyncio.run(_seed(embedding_vector))

    async def run():
        async with async_session_factory() as session:
            return await apply_refund(session, owner_id, "ORD-2026-0002")

    result = asyncio.run(run())
    assert result.status == "forbidden"


async def _post_refund(token: str, order_no: str) -> httpx.Response:
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        return await client.post(
            "/api/refunds",
            json={"order_no": order_no},
            headers={"Authorization": f"Bearer {token}"},
        )


def test_refund_route_forbidden(embedding_vector: list[float]) -> None:
    """通过接口操作他人订单应 403。"""
    owner_id, _, _ = asyncio.run(_seed(embedding_vector))
    resp = asyncio.run(_post_refund(create_access_token(owner_id), "ORD-2026-0002"))
    assert resp.status_code == 403
