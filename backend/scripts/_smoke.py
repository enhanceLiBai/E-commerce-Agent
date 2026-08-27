"""冒烟验证：真实 DB + 真实 LLM/嵌入，验证登录、订单、库存、对话链路。

用法（在 backend/ 目录）：
    python -m scripts._smoke
"""

import asyncio
import json

import httpx
from httpx import ASGITransport
from sqlalchemy import select

from src.main import app
from src.models import Product
from src.models.base import async_session_factory


def _parse_sse(body: str) -> tuple[str, str]:
    """解析 SSE 响应，返回 (完整回复文本, done 事件的 intent)。"""
    tokens: list[str] = []
    intent = ""
    for frame in body.split("\n\n"):
        if not frame.strip():
            continue
        event = ""
        data = ""
        for line in frame.split("\n"):
            if line.startswith("event: "):
                event = line[len("event: "):]
            elif line.startswith("data: "):
                data = line[len("data: "):]
        if event == "token":
            tokens.append(json.loads(data).get("delta", ""))
        elif event == "done":
            intent = json.loads(data).get("intent", "")
    return "".join(tokens), intent


async def main() -> None:
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. 登录
        r = await client.post("/api/login", json={"username": "demo", "password": "demo1234"})
        assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
        token = r.json()["access_token"]
        print("[1] login OK, token len =", len(token))

        headers = {"Authorization": f"Bearer {token}"}

        # 2. 订单查询
        r = await client.get("/api/orders", headers=headers)
        assert r.status_code == 200, f"orders failed: {r.status_code} {r.text}"
        orders = r.json()
        print("[2] orders OK:", [o["order_no"] for o in orders])
        assert len(orders) == 2

        # 3. 库存查询
        async with async_session_factory() as session:
            pid = (await session.execute(select(Product.id).limit(1))).scalar_one()
        r = await client.get(f"/api/products/{pid}/inventory")
        assert r.status_code == 200, f"inventory failed: {r.status_code}"
        print("[3] inventory OK:", r.json())

        # 4. 对话（真实 LLM + 检索，SSE 流式）
        r = await client.post("/api/chat", json={"message": "想买一双跑鞋"})
        assert r.status_code == 200, f"chat failed: {r.status_code}"
        reply, intent = _parse_sse(r.text)
        print("[4] chat OK, intent =", intent)
        print("     reply:", reply[:200])
        assert intent != "", "done event missing intent"
        assert reply != "", "empty reply"


asyncio.run(main())
print("SMOKE TEST PASSED")
