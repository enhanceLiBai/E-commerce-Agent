"""退款订单号提取 + 退款规则判断单元测试。"""

import asyncio
from types import SimpleNamespace

from src.agents.tools.refund import _extract_order_no
from src.services import refund as refund_module
from src.services.refund import _RefundDecision


def test_extract_order_no_found() -> None:
    assert _extract_order_no("我想退款订单 ORD-2026-0001") == "ORD-2026-0001"


def test_extract_order_no_case_insensitive() -> None:
    assert _extract_order_no("退款 ord-2026-0002") == "ORD-2026-0002"


def test_extract_order_no_missing() -> None:
    assert _extract_order_no("我想退款") is None


def test_evaluate_returns_llm_decision(monkeypatch) -> None:
    """退款判断应透传 LLM 结构化输出结果。"""
    decision = _RefundDecision(eligible=True, reason="未发货可退款")

    class _FakeStructured:
        async def ainvoke(self, messages):
            return decision

    class _FakeModel:
        def with_structured_output(self, schema):
            return _FakeStructured()

    monkeypatch.setattr(
        refund_module, "get_chat_model", lambda temperature=0.0: _FakeModel()
    )
    order = SimpleNamespace(status="pending_payment")
    result = asyncio.run(
        refund_module._evaluate(order, "未发货订单可随时撤回并全额退款。")
    )
    assert result.eligible is True
    assert result.reason == "未发货可退款"
