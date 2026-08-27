"""LangGraph 状态图：意图识别 → 条件路由 → 工具 → 回复。

每个意图对应一个独立工具节点（可观测），通过 ``register_tool`` 注册实现；
回复节点把工具产出透传为最终回复，未命中则走统一兜底话术。
"""

from collections.abc import Awaitable, Callable
from typing import Any

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from .intents import classify_intent
from .llm import get_chat_model
from .prompts import FALLBACK_REPLY, REPLY_SYSTEM
from .state import AgentState, Intent

ToolHandler = Callable[[AgentState], Awaitable[dict[str, Any]]]
_TOOL_HANDLERS: dict[Intent, ToolHandler] = {}


def register_tool(intent: Intent) -> Callable[[ToolHandler], ToolHandler]:
    """装饰器：把工具处理函数注册到指定意图。"""

    def decorator(fn: ToolHandler) -> ToolHandler:
        _TOOL_HANDLERS[intent] = fn
        return fn

    return decorator


async def _classify_node(state: AgentState) -> dict[str, Any]:
    """意图识别节点：结合完整对话历史分类，并做指代消解（产出 query）。"""
    result = await classify_intent(state.messages)
    return {"intent": result.intent, "query": result.query}


def _make_tool_node(intent: Intent) -> Callable[[AgentState], Awaitable[dict[str, Any]]]:
    """为指定意图构造工具节点（闭包绑定 intent）。"""

    async def node(state: AgentState) -> dict[str, Any]:
        handler = _TOOL_HANDLERS.get(intent)
        if handler is None:
            return {"tool_result": None}
        return await handler(state)

    return node


async def _generate_reply(
    messages: list[AnyMessage],
    tool_result: str | None,
    config: RunnableConfig,
) -> AIMessage:
    """用 LLM 结合对话历史生成自然回复；tool_result 为 None 时做友好兜底。

    LLM 调用透传 ``config``，使 LangGraph 的 ``stream_mode="messages"`` 能捕获
    token 级流式输出；失败或空结果时兜底，保证对话不中断。
    """
    try:
        llm = get_chat_model(temperature=0.3)
        if tool_result:
            prompt = (
                "以下是查询到的数据，请基于它和上面的对话历史，"
                f"生成对用户最后的自然回复：\n{tool_result}"
            )
        else:
            prompt = (
                "当前没有工具查询结果（用户消息无法归类或为闲聊），"
                "请友好、自然地回应用户，并引导其说明购物需求。"
            )
        reply = await llm.ainvoke(
            [SystemMessage(content=REPLY_SYSTEM), *messages, HumanMessage(content=prompt)],
            config=config,
        )
        content = reply.content if isinstance(reply.content, str) else str(reply.content or "")
        if content:
            # 返回 LLM 原始 AIMessage（保留 id），LangGraph 据此与流式 token 去重
            return reply if isinstance(reply.content, str) else AIMessage(content=content)
    except Exception:  # noqa: BLE001 - 回复生成失败不中断对话
        pass
    return AIMessage(content=tool_result or FALLBACK_REPLY)


async def _reply_node(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    """回复节点：结合上下文与工具结果，用 LLM 生成自然回复（支持流式）。"""
    message = await _generate_reply(state.messages, state.tool_result, config)
    return {"messages": [message]}


def _route_by_intent(state: AgentState) -> str:
    """条件路由：按意图路由到对应工具节点。"""
    return state.intent.value


def build_graph():
    """构建并编译状态图。"""
    builder = StateGraph(AgentState)
    builder.add_node("classify", _classify_node)
    for intent in Intent:
        builder.add_node(intent.value, _make_tool_node(intent))
    builder.add_node("reply", _reply_node)

    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        _route_by_intent,
        {intent.value: intent.value for intent in Intent},
    )
    for intent in Intent:
        builder.add_edge(intent.value, "reply")
    builder.add_edge("reply", END)

    return builder.compile()
