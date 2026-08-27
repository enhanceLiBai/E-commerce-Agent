"""多轮对话诊断：验证上下文理解与回复自然度（真实 LLM + DB）。

用法（在 backend/ 目录）：
    python -m scripts._diagnose_dialog
"""

import asyncio

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select

from src.agents import tools  # noqa: F401  触发工具注册（副作用）
from src.agents.graph import build_graph
from src.agents.state import AgentState
from src.models import User
from src.models.base import async_session_factory
from src.services import conversation as conv_service

graph = build_graph()

# 每个场景是一个独立的「多轮对话」，覆盖上下文/指代/约束等角度
SCENARIOS: dict[str, list[str]] = {
    "指代消解": ["想买一双跑鞋", "有没有别的颜色的？"],
    "追问缩小范围": ["想买一副耳机", "有没有便宜一点的？"],
    "订单追问": ["我的订单到哪了？", "第二个订单的物流呢？"],
    "价格约束": ["想买 500 元以内的跑鞋"],
    "闲聊后切换话题": ["你好呀", "想买个保温杯"],
}


async def get_demo_id() -> str | None:
    async with async_session_factory() as session:
        user = await session.scalar(select(User).where(User.username == "demo"))
        return str(user.id) if user else None


async def run_scenario(name: str, turns: list[str], user_id: str) -> None:
    print(f"\n{'=' * 60}\n场景：{name}\n{'=' * 60}")
    async with async_session_factory() as session:
        conv = await conv_service.get_or_create_conversation(session, user_id)
        cid = conv.id
        for msg in turns:
            turn = await conv_service.add_user_message(session, cid, msg)
            await session.commit()
            history = await conv_service.load_context_messages(session, cid, turn)
            seed = [
                HumanMessage(content=c) if r == "user" else AIMessage(content=c)
                for r, c in history
            ]
            seed.append(HumanMessage(content=msg))
            state = AgentState(messages=seed, user_id=user_id)
            result = await graph.ainvoke(state)
            intent = result["intent"]
            reply = result["messages"][-1].content or ""
            print(f"\n  [用户] {msg}")
            print(f"  [意图] {intent.value}")
            print(f"  [回复] {reply[:200]}")
            await conv_service.add_assistant_message(session, cid, reply)
            await session.commit()


async def main() -> None:
    user_id = await get_demo_id()
    for name, turns in SCENARIOS.items():
        await run_scenario(name, turns, user_id)


if __name__ == "__main__":
    asyncio.run(main())
