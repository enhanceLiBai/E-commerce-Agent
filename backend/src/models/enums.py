"""业务枚举。

以字符串为值存库，避免引入数据库原生 enum 带来的迁移负担；服务层用这些枚举做运行时校验。
"""

from enum import Enum


class OrderStatus(str, Enum):
    """订单状态流转：pending_payment → paid → shipped → in_transit → delivered。"""

    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    SHIPPED = "shipped"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"


class RefundStatus(str, Enum):
    """退款申请状态：审核驱动，智能体只写入 pending。"""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class MessageRole(str, Enum):
    """消息角色。"""

    USER = "user"
    ASSISTANT = "assistant"


class KnowledgeKind(str, Enum):
    """知识条目类别：退款规则 或 商品知识。"""

    REFUND_RULE = "refund_rule"
    PRODUCT_KNOWLEDGE = "product_knowledge"
