"""pytest 测试基础设施：测试数据库 + 确定性嵌入 mock。

集成测试连接独立的测试库（默认 ecommerce_test），避免污染开发库；
嵌入用确定性 hash 向量 mock，避免测试依赖智谱嵌入 API。
运行前需先创建测试库：``CREATE DATABASE ecommerce_test;``
"""

import asyncio
import hashlib
import os

# 必须在 import src 之前设置 DATABASE_URL，使 engine 指向测试库
os.environ.setdefault(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:mysecretpassword@localhost:5432/ecommerce_test",
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
# 测试用多事件循环（asyncio.run）操作 DB，关闭连接池避免跨循环复用连接
os.environ["DATABASE_POOL_DISABLED"] = "true"

import pytest  # noqa: E402
from sqlalchemy import delete  # noqa: E402

from src.database import init_db  # noqa: E402
from src.models import (  # noqa: E402
    Conversation,
    Inventory,
    KnowledgeEntry,
    Message,
    Order,
    OrderItem,
    Product,
    RefundApplication,
    User,
)
from src.models.base import async_session_factory  # noqa: E402


class FakeEmbedder:
    """确定性伪嵌入：hash 到固定向量，仅保证 SQL 可执行与顺序稳定。"""

    def __init__(self, dimension: int = 1024) -> None:
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed(self, texts: list[str]) -> list[list[float]]:
        result = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            result.append(
                [(digest[i % len(digest)] / 255.0) - 0.5 for i in range(self._dimension)]
            )
        return result


@pytest.fixture(autouse=True)
def _patch_embedder(monkeypatch):
    """替换检索层使用的嵌入器，避免调用外部 API。"""
    monkeypatch.setattr("src.rag.retriever.get_embedder", lambda: FakeEmbedder())


@pytest.fixture
def embedding_vector() -> list[float]:
    """确定性非零向量，供测试写入 embedding 列（维度与配置一致，非零避免 cosine 退化）。"""
    return [0.1] * 1024


@pytest.fixture(scope="session", autouse=True)
def _init_db():
    asyncio.run(init_db())
    yield


@pytest.fixture(autouse=True)
def _clean_tables(_init_db):
    """每个测试前清空业务表，保证测试隔离。"""

    async def clean() -> None:
        async with async_session_factory() as session:
            for model in (
                OrderItem,
                Order,
                RefundApplication,
                Inventory,
                Product,
                KnowledgeEntry,
                Message,
                Conversation,
                User,
            ):
                await session.execute(delete(model))
            await session.commit()

    asyncio.run(clean())
    yield
