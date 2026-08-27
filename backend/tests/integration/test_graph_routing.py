"""图链路集成测试：意图路由到工具节点并生成回复（mock LLM 与工具，无需 DB）。"""

import asyncio

from langchain_core.messages import AIMessage, HumanMessage

from src.agents import graph
from src.agents.intents import IntentResult
from src.agents.state import AgentState, Intent


def _field(result, key):
    return result.get(key) if isinstance(result, dict) else getattr(result, key)


def test_graph_routes_recommend(monkeypatch) -> None:
    """分类为 recommend 时，应路由到 recommend 工具并生成回复。"""

    async def fake_classify(messages) -> IntentResult:
        return IntentResult(intent=Intent.RECOMMEND, query="想买跑鞋")

    monkeypatch.setattr(graph, "classify_intent", fake_classify)

    class _FakeReplyLLM:
        async def ainvoke(self, messages):
            return AIMessage(content="推荐结果示例")

    # 回复节点用 LLM 生成自然回复，此处 mock 掉以保持确定性
    monkeypatch.setattr(graph, "get_chat_model", lambda temperature=0.3: _FakeReplyLLM())

    captured: list[Intent] = []

    async def mock_handler(state: AgentState) -> dict:
        captured.append(state.intent)
        return {"tool_result": "推荐结果示例"}

    original = graph._TOOL_HANDLERS.get(Intent.RECOMMEND)
    graph._TOOL_HANDLERS[Intent.RECOMMEND] = mock_handler
    try:

        async def run():
            g = graph.build_graph()
            state = AgentState(messages=[HumanMessage(content="想买跑鞋")], user_id="u1")
            return await g.ainvoke(state)

        result = asyncio.run(run())
    finally:
        if original is None:
            graph._TOOL_HANDLERS.pop(Intent.RECOMMEND, None)
        else:
            graph._TOOL_HANDLERS[Intent.RECOMMEND] = original

    assert captured == [Intent.RECOMMEND]
    assert _field(result, "messages")[-1].content == "推荐结果示例"


def test_graph_fallback_when_unhandled(monkeypatch) -> None:
    """分类为 fallback 时，应生成友好兜底回复。"""

    async def fake_classify(messages) -> IntentResult:
        return IntentResult(intent=Intent.FALLBACK, query="")

    monkeypatch.setattr(graph, "classify_intent", fake_classify)

    class _FakeReplyLLM:
        async def ainvoke(self, messages):
            return AIMessage(content="你好，有什么可以帮你？")

    monkeypatch.setattr(graph, "get_chat_model", lambda temperature=0.3: _FakeReplyLLM())

    async def run():
        g = graph.build_graph()
        state = AgentState(messages=[HumanMessage(content="你好")], user_id="u1")
        return await g.ainvoke(state)

    result = asyncio.run(run())
    assert _field(result, "messages")[-1].content
