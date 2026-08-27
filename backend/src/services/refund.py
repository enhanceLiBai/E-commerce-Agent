"""退款服务：检索规则 → 判断 → 生成 pending 申请（不执行资金 FR-006）。"""

from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..agents.llm import get_chat_model
from ..config import get_settings
from ..models import Order, RefundApplication
from ..models.enums import KnowledgeKind, RefundStatus
from ..rag.retriever import search_knowledge
from .orders import get_order_for_user

settings = get_settings()


@dataclass
class RefundResult:
    """退款判断与申请结果。

    status 取值：granted（已生成申请）/ rejected（不符合规则）/ forbidden（越权或不存在）。
    """

    status: str
    message: str
    refund_id: str | None = None


class _RefundDecision(BaseModel):
    """LLM 结构化退款判断结果。"""

    eligible: bool
    reason: str


async def _evaluate(order: Order, rules_text: str) -> _RefundDecision | None:
    """用 LLM 结合订单状态与退款规则判断是否符合条件。"""
    llm = get_chat_model(temperature=0.0).with_structured_output(_RefundDecision)
    prompt = (
        f"订单当前状态：{order.status}\n\n退款/退货规则：\n{rules_text or '（无可用规则）'}\n\n"
        "请严格依据规则判断该订单能否退款，并给出理由。"
    )
    return await llm.ainvoke(
        [
            SystemMessage(content="你是电商退款审核助手，严格依据给定规则判断，不臆造规则。"),
            HumanMessage(content=prompt),
        ]
    )


async def apply_refund(
    session: AsyncSession, user_id: str, order_no: str
) -> RefundResult:
    """判断订单能否退款；符合则写入 pending 申请（不执行资金操作）。"""
    order = await get_order_for_user(session, user_id, order_no)
    if order is None:
        # 越权或订单不存在统一返回无权限，不泄露订单存在性（FR-002）
        return RefundResult(status="forbidden", message="你没有权限操作该订单。")

    rules = await search_knowledge(
        session,
        f"退款退货规则 订单状态 {order.status}",
        settings.qa_top_k,
        kind=KnowledgeKind.REFUND_RULE,
    )
    rules_text = "\n".join(rule.content for rule in rules)
    decision = await _evaluate(order, rules_text)
    if decision is None:
        return RefundResult(
            status="rejected", message="暂时无法判断退款条件，请联系人工客服。"
        )

    if not decision.eligible:
        return RefundResult(
            status="rejected", message=f"该订单暂不符合退款条件：{decision.reason}"
        )

    application = RefundApplication(
        user_id=order.user_id,
        order_id=order.id,
        status=RefundStatus.PENDING.value,
        rule_verdict=decision.reason,
    )
    session.add(application)
    await session.commit()
    await session.refresh(application)
    return RefundResult(
        status="granted",
        message=f"已为你提交退款申请（单号 {application.id}），审核通过后将为你处理。依据：{decision.reason}",
        refund_id=str(application.id),
    )
