"""数据模型聚合导出。导入本模块即向 Base.metadata 注册全部表。"""

from .base import Base, get_session
from .conversation import Conversation, Message
from .knowledge import KnowledgeEntry
from .order import Order, OrderItem
from .product import Inventory, Product
from .refund import RefundApplication
from .user import User

__all__ = [
    "Base",
    "get_session",
    "Conversation",
    "Message",
    "KnowledgeEntry",
    "Order",
    "OrderItem",
    "Inventory",
    "Product",
    "RefundApplication",
    "User",
]
