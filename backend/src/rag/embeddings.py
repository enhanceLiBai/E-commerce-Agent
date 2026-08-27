"""嵌入模型封装：统一接口，底层可切换供应商（当前智谱 embedding-2）。

智谱官方 SDK 为同步调用，故 ``embed`` 为同步方法；异步调用方负责用
``asyncio.to_thread`` 包装，避免阻塞事件循环（宪法性能要求）。
"""

from typing import Protocol

from zhipuai import ZhipuAI

from ..config import get_settings

settings = get_settings()


class Embedder(Protocol):
    """嵌入接口协议，允许在不改调用方的前提下切换实现。"""

    @property
    def dimension(self) -> int: ...

    def embed(self, texts: list[str]) -> list[list[float]]:
        """将一批文本编码为等长向量，顺序与输入一致。"""


class ZhipuaiEmbedder:
    """智谱 embedding-2 实现。"""

    def __init__(self, api_key: str, model: str, dimension: int) -> None:
        self._client = ZhipuAI(api_key=api_key)
        self._model = model
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = self._client.embeddings.create(model=self._model, input=texts)
        # 按 index 排序，确保返回顺序与输入一致
        items = sorted(resp.data, key=lambda d: d.index)
        return [d.embedding for d in items]


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    """返回进程内缓存的嵌入器单例。"""
    global _embedder
    if _embedder is None:
        _embedder = ZhipuaiEmbedder(
            api_key=settings.zhipuai_api_key,
            model=settings.zhipuai_embedding_model,
            dimension=settings.embedding_dim,
        )
    return _embedder
