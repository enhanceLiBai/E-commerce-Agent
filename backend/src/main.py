"""FastAPI 应用入口。"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import (
    routes_auth,
    routes_chat,
    routes_conversations,
    routes_inventory,
    routes_orders,
    routes_refunds,
)
from .database import init_db
from .logging_config import setup_logging


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    await init_db()
    yield


app = FastAPI(title="E-Commerce Agent", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_auth.router)
app.include_router(routes_chat.router)
app.include_router(routes_orders.router)
app.include_router(routes_refunds.router)
app.include_router(routes_inventory.router)
app.include_router(routes_conversations.router)

# 托管前端静态页面：访问根路径 / 即进入前端界面。
# 必须挂在所有 /api 路由之后作为 catch-all 兜底，避免拦截 API 请求。
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
