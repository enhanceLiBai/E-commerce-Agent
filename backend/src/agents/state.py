"""Agent 状态定义与意图枚举。"""

from enum import Enum
from typing import Annotated

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class Intent(str, Enum):
    """意图类别，映射到五大用户故事 + 兜底。"""

    RECOMMEND = "recommend"        # US1 商品推荐
    ORDER_QUERY = "order_query"    # US2 订单查询
    REFUND = "refund"              # US3 退款申请
    INVENTORY = "inventory"        # US4 库存查询
    PRODUCT_QA = "product_qa"      # US5 商品问答
    FALLBACK = "fallback"          # 闲聊 / 无法识别


class AgentState(BaseModel):
    """LangGraph 状态图的状态（Pydantic 强类型 + 运行时校验）。"""

    # add_messages reducer：跨轮追加消息而非覆盖
    messages: Annotated[list[AnyMessage], add_messages] = Field(default_factory=list)
    user_id: str | None = None
    intent: Intent = Intent.FALLBACK
    # 指代消解后的完整查询（供检索类工具使用），由意图分类节点产出
    query: str | None = None
    # 跨轮上下文记忆：当前讨论的订单 / 商品（FR-010）
    current_order_no: str | None = None
    current_product_id: str | None = None
    # 工具产出文本，供回复节点引用；仅存活于单次运行，不落库
    tool_result: str | None = None
