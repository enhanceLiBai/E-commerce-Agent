"""意图分类单元测试：LLM 成功映射、非结构化兜底、异常兜底。"""

import asyncio

from langchain_core.messages import HumanMessage

from src.agents import intents as intents_module
from src.agents.intents import IntentResult
from src.agents.state import Intent


class _FakeStructured:
    """返回固定结构化结果的假 LLM。"""

    def __init__(self, result) -> None:
        self._result = result

    async def ainvoke(self, messages):
        return self._result


class _RaisingStructured:
    """模拟 LLM 调用抛异常。"""

    async def ainvoke(self, messages):
        raise RuntimeError("llm down")


class _FakeModel:
    def __init__(self, result) -> None:
        self._result = result

    def with_structured_output(self, schema):
        return _FakeStructured(self._result)


class _RaisingModel:
    def with_structured_output(self, schema):
        return _RaisingStructured()


def test_classify_intent_maps_result(monkeypatch) -> None:
    result = IntentResult(intent=Intent.RECOMMEND)
    monkeypatch.setattr(
        intents_module, "get_chat_model", lambda temperature=0.0: _FakeModel(result)
    )
    result = asyncio.run(intents_module.classify_intent([HumanMessage(content="想买跑鞋")]))
    assert result.intent is Intent.RECOMMEND


def test_classify_intent_falls_back_on_non_structured(monkeypatch) -> None:
    """LLM 返回非结构化结果时应兜底 fallback。"""
    monkeypatch.setattr(
        intents_module, "get_chat_model", lambda temperature=0.0: _FakeModel(None)
    )
    result = asyncio.run(intents_module.classify_intent([HumanMessage(content="你好")]))
    assert result.intent is Intent.FALLBACK


def test_classify_intent_falls_back_on_error(monkeypatch) -> None:
    """LLM 调用异常时应兜底 fallback，不中断链路。"""
    monkeypatch.setattr(
        intents_module, "get_chat_model", lambda temperature=0.0: _RaisingModel()
    )
    result = asyncio.run(intents_module.classify_intent([HumanMessage(content="你好")]))
    assert result.intent is Intent.FALLBACK
