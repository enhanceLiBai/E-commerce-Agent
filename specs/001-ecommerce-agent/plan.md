# Implementation Plan: E-Commerce Agent（电商智能体）

**Branch**: `001-ecommerce-agent` | **Date**: 2026-08-27 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-ecommerce-agent/spec.md`

## Summary

构建一个基于 LangGraph 的多步骤对话式电商智能体，提供五大能力：商品意图识别与推荐、
订单状态查询、订单撤回/退款（判断 + 申请）、库存查询、商品问答（RAG）。后端采用
FastAPI 提供 HTTP / SSE 流式接口，前端采用 Web 原生（无框架）实现流式对话。数据层使用
PostgreSQL 存储结构化业务数据，pgvector 扩展存储向量知识库（退款规则 + 商品知识）用于
RAG 检索。

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: FastAPI、LangGraph、langchain、SQLAlchemy 2.0（async）、
asyncpg、pgvector、pydantic v2、anthropic（LLM）

**Storage**: PostgreSQL 16 + pgvector 扩展

**Testing**: pytest + pytest-asyncio + httpx

**Target Platform**: Linux 服务器（后端）+ 现代浏览器（前端 Web 原生）

**Project Type**: web-service（前后端分离）

**Performance Goals**: FastAPI P95 ≤ 500ms；流式首字延迟 ≤ 1s；向量检索 P95 ≤ 200ms

**Constraints**: 订单越权防护 100%；退款只判断不执行资金；推荐仅基于当前会话

**Scale/Scope**: 单电商平台接入，中小规模（会话与知识库规模待 tasks 阶段细化）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 宪法原则 | 本方案如何遵守 |
|----------|----------------|
| I. 代码质量 | Python + Ruff + 完整 type hints；分层（api / agents / rag / services / models） |
| II. 测试标准 | pytest + pytest-asyncio；单元 + 集成（LangGraph 链路、DB、FastAPI 端点） |
| III. UX 一致性 | 统一话术模板 + SSE 流式输出 + 错误信息可操作 |
| IV. 性能要求 | 数据库索引 + 无 N+1 + 向量检索 ≤200ms + 流式首字 ≤1s |
| V. 安全与合规 | JWT 鉴权 + 订单归属校验（100%）+ 退款不自动执行 + 敏感信息不落日志 |
| 技术栈约束 | LangGraph + FastAPI + PostgreSQL + pgvector + Web 原生 全部遵守 |

**结果**：通过，无违反项。

## Project Structure

### Documentation (this feature)

```text
specs/001-ecommerce-agent/
├── plan.md              # 本文件
├── research.md          # Phase 0 输出（技术决策）
├── data-model.md        # Phase 1 输出（实体/表设计）
├── quickstart.md        # Phase 1 输出（验证指南）
├── contracts/           # Phase 1 输出（接口契约）
│   └── api.md
└── tasks.md             # Phase 2 输出（/speckit-tasks 生成，不由本命令创建）
```

### Source Code (repository root)

```text
backend/
├── src/
│   ├── main.py               # FastAPI 入口
│   ├── config.py             # 配置（DB、LLM、阈值）
│   ├── api/
│   │   ├── routes_chat.py    # 对话（SSE 流式）
│   │   ├── routes_orders.py  # 订单查询
│   │   ├── routes_refunds.py # 退款申请
│   │   ├── routes_inventory.py
│   │   └── deps.py           # 鉴权依赖（JWT + 归属校验）
│   ├── agents/
│   │   ├── graph.py          # LangGraph 状态图 + 路由
│   │   ├── intents.py        # 意图识别
│   │   ├── prompts.py        # 统一话术模板
│   │   └── tools/
│   │       ├── recommend.py
│   │       ├── orders.py
│   │       ├── refund.py
│   │       ├── inventory.py
│   │       └── product_qa.py
│   ├── rag/
│   │   ├── embeddings.py     # 嵌入（可配置）
│   │   └── retriever.py      # pgvector 检索
│   ├── models/               # SQLAlchemy 模型
│   └── services/             # 业务逻辑（订单/库存/退款）
└── tests/
    ├── unit/
    └── integration/

frontend/
├── index.html
├── css/style.css
└── js/app.js                 # EventSource 流式接收
```

**Structure Decision**: 采用「前后端分离」结构（检测到 frontend + backend）。
后端按 api / agents / rag / models / services 分层，符合宪法的架构分层约束；前端保持
Web 原生单页，无构建工具。

## Complexity Tracking

无——宪法检查全部通过，无需要辩护的复杂度违规。
