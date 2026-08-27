"""种子数据脚本：插入示例商品、库存、订单、退款规则与商品知识并生成嵌入。

用法（在 backend/ 目录）：
    python -m scripts.seed

需配置 ZHIPUAI_API_KEY（生成嵌入）与 DATABASE_URL。
"""

import asyncio
from decimal import Decimal

from sqlalchemy import delete

from src.config import get_settings
from src.database import init_db
from src.models import (
    Inventory,
    KnowledgeEntry,
    Order,
    OrderItem,
    Product,
    User,
)
from src.models.base import async_session_factory
from src.models.enums import KnowledgeKind, OrderStatus
from src.rag.embeddings import get_embedder
from src.services.security import hash_password

settings = get_settings()

# name / description / price / category / stock
PRODUCTS = [
    {"name": "轻便跑步鞋", "description": "透气网面缓震，适合日常慢跑", "price": "299.00", "category": "运动鞋", "stock": 50},
    {"name": "专业竞速跑鞋", "description": "碳板回弹，马拉松竞速款", "price": "899.00", "category": "运动鞋", "stock": 12},
    {"name": "无线降噪耳机", "description": "主动降噪，40 小时续航", "price": "599.00", "category": "耳机", "stock": 30},
    {"name": "入耳式运动耳机", "description": "防水防汗，稳固佩戴", "price": "199.00", "category": "耳机", "stock": 0},
    {"name": "智能手机", "description": "6.7 英寸屏幕，256G 存储", "price": "3999.00", "category": "手机", "stock": 20},
    {"name": "机械键盘", "description": "87 键茶轴，RGB 背光", "price": "399.00", "category": "外设", "stock": 15},
    {"name": "保温杯", "description": "316 不锈钢，500ml", "price": "89.00", "category": "生活", "stock": 100},
    {"name": "生鲜牛肉礼盒", "description": "冷鲜配送，当天发货", "price": "199.00", "category": "生鲜", "stock": 5},
    {"name": "编程入门书籍", "description": "Python 从入门到实践", "price": "59.00", "category": "图书", "stock": 80},
    {"name": "瑜伽垫", "description": "加厚防滑，附背带", "price": "129.00", "category": "运动", "stock": 40},
]

# (类别, 内容)
KNOWLEDGE = [
    (KnowledgeKind.REFUND_RULE, "未发货订单可随时撤回并全额退款。"),
    (KnowledgeKind.REFUND_RULE, "已发货未签收订单可申请退货退款。"),
    (KnowledgeKind.REFUND_RULE, "已签收订单支持 7 天无理由退货，需商品完好不影响二次销售。"),
    (KnowledgeKind.REFUND_RULE, "生鲜类商品不支持无理由退货。"),
    (KnowledgeKind.PRODUCT_KNOWLEDGE, "本店所有商品支持 7 天无理由退货。"),
    (KnowledgeKind.PRODUCT_KNOWLEDGE, "跑步鞋尺码偏小，建议拍大一码。"),
]

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo1234"


async def _seed() -> None:
    await init_db()
    embedder = get_embedder()

    product_texts = [f"{p['name']} {p['description']} {p['category']}" for p in PRODUCTS]
    knowledge_texts = [content for _, content in KNOWLEDGE]
    all_embeddings = await asyncio.to_thread(embedder.embed, product_texts + knowledge_texts)
    product_embeddings = all_embeddings[: len(PRODUCTS)]
    knowledge_embeddings = all_embeddings[len(PRODUCTS) :]

    async with async_session_factory() as session:
        # 幂等重跑：先清空旧数据（依赖顺序：先子后父）
        for model in (OrderItem, Order, Inventory, Product, KnowledgeEntry, User):
            await session.execute(delete(model))

        products: list[Product] = []
        for spec, emb in zip(PRODUCTS, product_embeddings, strict=True):
            product = Product(
                name=spec["name"],
                description=spec["description"],
                price=Decimal(spec["price"]),
                category=spec["category"],
                embedding=emb,
            )
            session.add(product)
            await session.flush()
            session.add(Inventory(product_id=product.id, quantity=spec["stock"]))
            products.append(product)

        user = User(username=DEMO_USERNAME, password_hash=hash_password(DEMO_PASSWORD))
        session.add(user)
        await session.flush()

        # 覆盖全部订单状态，便于端到端验证「查询订单状态」（FR-005）
        # (订单号, 状态, 商品下标, 金额)
        ORDER_SEEDS = [
            ("ORD-2026-0001", OrderStatus.PENDING_PAYMENT, 0, Decimal("299.00")),
            ("ORD-2026-0002", OrderStatus.PAID, 2, Decimal("599.00")),
            ("ORD-2026-0003", OrderStatus.SHIPPED, 5, Decimal("399.00")),
            ("ORD-2026-0004", OrderStatus.IN_TRANSIT, 4, Decimal("3999.00")),
            ("ORD-2026-0005", OrderStatus.DELIVERED, 6, Decimal("89.00")),
        ]
        for order_no, status, product_idx, amount in ORDER_SEEDS:
            order = Order(
                order_no=order_no,
                user_id=user.id,
                status=status.value,
                total_amount=amount,
            )
            session.add(order)
            await session.flush()
            session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=products[product_idx].id,
                    quantity=1,
                    price=amount,
                )
            )

        for (kind, content), emb in zip(KNOWLEDGE, knowledge_embeddings, strict=True):
            session.add(KnowledgeEntry(kind=kind.value, content=content, embedding=emb))

        await session.commit()

    print(
        "种子数据写入完成：",
        len(PRODUCTS),
        "个商品，",
        len(ORDER_SEEDS),
        "个订单（覆盖全部状态），",
        len(KNOWLEDGE),
        "条知识。",
    )


if __name__ == "__main__":
    asyncio.run(_seed())
