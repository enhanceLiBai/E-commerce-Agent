"""商品问答集成测试（US5）：知识库命中回答、无答案诚实说明（mock LLM）。"""

import asyncio

from langchain_core.messages import AIMessage, HumanMessage

from src.agents.state import AgentState
from src.agents.tools import product_qa as product_qa_module
from src.models import KnowledgeEntry
from src.models.base import async_session_factory
from src.models.enums import KnowledgeKind


class _FakeLLM:
    """返回固定回复的假 LLM，避免依赖 DeepSeek API。"""

    def __init__(self, reply: str) -> None:
        self._reply = reply

    async def ainvoke(self, messages):
        return AIMessage(content=self._reply)


async def _seed_knowledge(embedding: list[float]) -> None:
    async with async_session_factory() as session:
        session.add(
            KnowledgeEntry(
                kind=KnowledgeKind.PRODUCT_KNOWLEDGE.value,
                content="本店所有商品支持 7 天无理由退货。",
                embedding=embedding,
            )
        )
        await session.commit()


def test_product_qa_answers_when_hit(monkeypatch, embedding_vector: list[float]) -> None:
    """知识库命中时应基于检索结果回答。"""
    asyncio.run(_seed_knowledge(embedding_vector))
    monkeypatch.setattr(
        product_qa_module,
        "get_chat_model",
        lambda temperature=0.2: _FakeLLM("这款支持 7 天无理由退货。"),
    )

    async def run() -> dict:
        state = AgentState(
            messages=[HumanMessage(content="这款支持 7 天无理由退货吗")], user_id="u1"
        )
        return await product_qa_module.product_qa_tool(state)

    result = asyncio.run(run())
    assert result["tool_result"] == "这款支持 7 天无理由退货。"


def test_product_qa_honest_when_no_hit() -> None:
    """知识库无答案时应诚实说明，不编造（clean_tables 已保证空库）。"""

    async def run() -> dict:
        state = AgentState(
            messages=[HumanMessage(content="这款支持 7 天无理由退货吗")], user_id="u1"
        )
        return await product_qa_module.product_qa_tool(state)

    result = asyncio.run(run())
    assert "没有找到相关信息" in result["tool_result"]
