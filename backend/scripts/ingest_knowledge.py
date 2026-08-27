"""把 Markdown 规则文件向量化写入知识库（knowledge_entries 表）。

用法（在 backend/ 目录）：
    python -m scripts.ingest_knowledge                    # 默认读 src/rag/平台规则.md
    python -m scripts.ingest_knowledge 路径/文件.md        # 指定其他文件

切分策略（复用 LangChain text splitters）：
    1. MarkdownHeaderTextSplitter 按 #/##/### 标题分节，标题元数据映射到知识类别（kind）；
    2. RecursiveCharacterTextSplitter 在每节内按换行/标点细化为条目。

按类别幂等重写：只清空并重写本次涉及的类别，其他类别保留。

需配置 ZHIPUAI_API_KEY（生成嵌入）与 DATABASE_URL。
"""

import asyncio
import sys
from pathlib import Path

from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)
from sqlalchemy import delete

from src.database import init_db
from src.models import KnowledgeEntry
from src.models.base import async_session_factory
from src.models.enums import KnowledgeKind
from src.rag.embeddings import get_embedder

DEFAULT_MD = Path("src/rag/平台规则.md")

_REFUND_HINTS = ("退款", "退货", "规则")
_PRODUCT_HINTS = ("商品", "知识", "属性")


def _heading_to_kind(heading: str) -> KnowledgeKind | None:
    h = heading.strip()
    if any(k in h for k in _REFUND_HINTS):
        return KnowledgeKind.REFUND_RULE
    if any(k in h for k in _PRODUCT_HINTS):
        return KnowledgeKind.PRODUCT_KNOWLEDGE
    return None


def _kind_from_headers(doc, default: KnowledgeKind) -> KnowledgeKind:
    """从最具体的一级标题（h3→h2→h1）推断类别，命中即返回。"""
    for key in ("h3", "h2", "h1"):
        kind = _heading_to_kind(doc.metadata.get(key) or "")
        if kind is not None:
            return kind
    return default


def split_knowledge(text: str) -> list[tuple[KnowledgeKind, str]]:
    """用 LangChain 切分器把 md 文本切为 (kind, content) 条目列表。"""
    md_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
    )
    item_splitter = RecursiveCharacterTextSplitter(
        separators=["\n\n", "\n", "。", "；", " ", ""],
        chunk_size=200,
        chunk_overlap=0,
    )

    entries: list[tuple[KnowledgeKind, str]] = []
    for doc in md_splitter.split_text(text):
        kind = _kind_from_headers(doc, KnowledgeKind.REFUND_RULE)
        for chunk in item_splitter.split_text(doc.page_content):
            content = chunk.strip()
            if content and not content.startswith("#"):
                entries.append((kind, content))
    return entries


async def _ingest(path: str) -> None:
    await init_db()
    text = Path(path).read_text(encoding="utf-8")
    entries = split_knowledge(text)
    if not entries:
        print("未解析到任何知识条目，请检查 Markdown 内容。")
        return

    embedder = get_embedder()
    contents = [content for _, content in entries]
    vectors = await asyncio.to_thread(embedder.embed, contents)

    async with async_session_factory() as session:
        kinds = {kind for kind, _ in entries}
        for kind in kinds:
            await session.execute(
                delete(KnowledgeEntry).where(KnowledgeEntry.kind == kind.value)
            )
        for (kind, content), vec in zip(entries, vectors, strict=True):
            session.add(KnowledgeEntry(kind=kind.value, content=content, embedding=vec))
        await session.commit()

    print(
        "已写入",
        len(entries),
        "条知识（",
        "、".join(sorted(k.value for k in kinds)),
        "）。",
    )


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else str(DEFAULT_MD)
    asyncio.run(_ingest(path))
