"""数据库初始化：启用 pgvector 扩展、建表与向量索引（幂等）。"""

from sqlalchemy import text

from . import models  # noqa: F401  触发全部模型注册到 Base.metadata
from .models import Base
from .models.base import engine


async def init_db() -> None:
    """创建扩展、全部表与 HNSW 余弦相似度索引。

    幂等：使用 ``IF NOT EXISTS``，可在应用每次启动时安全调用。
    HNSW 使用 partial index 跳过尚无向量的行（pgvector 支持 partial index）。
    """
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS products_embedding_hnsw_idx "
                "ON products USING hnsw (embedding vector_cosine_ops) "
                "WHERE embedding IS NOT NULL"
            )
        )
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS knowledge_entries_embedding_hnsw_idx "
                "ON knowledge_entries USING hnsw (embedding vector_cosine_ops) "
                "WHERE embedding IS NOT NULL"
            )
        )
