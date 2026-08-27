---
description: "Task list for E-Commerce Agent（电商智能体）"
---

# Tasks: E-Commerce Agent（电商智能体）

**Input**: Design documents from `/specs/001-ecommerce-agent/`

**Prerequisites**: plan.md、spec.md、research.md、data-model.md、contracts/

**Tests**: 包含测试任务（宪法「测试标准」要求：核心逻辑 TDD、覆盖率 ≥80%、集成测试覆盖
LangGraph 链路 / DB / FastAPI 端点）。

**Organization**: 按用户故事分组，每个故事可独立实现与测试。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行（不同文件、无未完成依赖）
- **[Story]**: 所属用户故事（US1–US5）

## Path Conventions

- 后端：`backend/src/`、`backend/tests/`
- 前端：`frontend/`

---

## Phase 1: Setup（共享基础设施）

**Purpose**: 项目初始化与基础结构

- [x] T001 创建项目目录结构：`backend/src/{api,agents/tools,rag,models,services}`、`backend/tests/{unit,integration}`、`frontend/{css,js}`
- [x] T002 初始化 Python 项目：创建 `backend/pyproject.toml`，声明依赖（fastapi、uvicorn、langgraph、langchain、sqlalchemy[asyncio]、asyncpg、pgvector、pydantic、python-jose[cryptography]、passlib[bcrypt]、pytest、httpx）
- [x] T003 [P] 在 `backend/pyproject.toml` 配置 Ruff（lint + format），启用 type-check 规则
- [x] T004 [P] 创建 `backend/src/config.py`：读取环境变量（DATABASE_URL、DeepSeek Key、智谱嵌入配置、对话轮次阈值 `TURN_LIMIT` 默认 20）

---

## Phase 2: Foundational（阻塞前提）

**Purpose**: 所有用户故事依赖的核心基础设施，完成前不可开始任何故事

**⚠️ CRITICAL**: 本阶段完成前，任何用户故事不得开工

- [x] T005 建库脚本：`backend/src/database.py` 启用 pgvector 扩展（`CREATE EXTENSION IF NOT EXISTS vector`）——以 SQLAlchemy `create_all` + 原生 SQL 替代 Alembic（alembic 未安装）
- [x] T006 [P] 创建 `backend/src/models/base.py`（DeclarativeBase + async engine + session 依赖）
- [x] T007 [P] 创建 users 模型 `backend/src/models/user.py`（username unique、password_hash、长度校验）
- [x] T008 [P] 创建 products + inventory 模型 `backend/src/models/product.py`（products.embedding vector 列 + inventory 独立表）
- [x] T009 [P] 创建 orders + order_items 模型 `backend/src/models/order.py`（orders.order_no unique + status 枚举）
- [x] T010 [P] 创建 refund_applications 模型 `backend/src/models/refund.py`（status 枚举 pending/approved/rejected）
- [x] T011 [P] 创建 conversations + messages 模型 `backend/src/models/conversation.py`（role 枚举 + turn_count）
- [x] T012 [P] 创建 knowledge_entries 模型 `backend/src/models/knowledge.py`（kind 枚举 + vector 列 + HNSW 索引）
- [x] T013 建库索引：9 张表 + 全部索引（含 products.embedding、knowledge_entries.embedding 的 HNSW 索引）——在 `init_db()` 中以原生 SQL 创建
- [x] T014 [P] 创建 `backend/src/services/security.py`（bcrypt 密码哈希 + JWT 签发/校验）
- [x] T015 [P] 创建 `backend/src/api/deps.py`（`get_current_user` 依赖，解析 Bearer token）
- [x] T016 创建认证路由 `backend/src/api/routes_auth.py`（`POST /api/register`、`POST /api/login`）
- [x] T017 [P] 创建 LLM 客户端封装 `backend/src/agents/llm.py`（DeepSeek 调用，统一接口）
- [x] T018 [P] 创建嵌入模块 `backend/src/rag/embeddings.py`（智谱 embedding-2，抽象可切换）
- [x] T019 [P] 创建 `backend/src/agents/state.py`（AgentState Pydantic + Intent 枚举：recommend/order_query/refund/inventory/product_qa/fallback）
- [x] T020 创建 `backend/src/agents/intents.py`（LLM 意图分类，映射到 Intent 枚举）
- [x] T021 创建 `backend/src/agents/graph.py`（LangGraph 状态图骨架：intent 节点 → 条件路由 → 工具节点 → 回复节点，含 fallback 回复）
- [x] T022 [P] 创建 `backend/src/logging_config.py`（结构化日志 + 敏感信息脱敏，不记录密码/明文订单）
- [x] T023 创建 `backend/src/services/conversation.py`（会话管理：创建/更新会话、记录消息、turn_count 递增、超阈值返回「清空内存上下文」信号，DB 保留完整记录）
- [x] T024 创建对话路由 `backend/src/api/routes_chat.py`（`POST /api/chat` SSE 流式：token 事件 + done 事件，流式首字 ≤1s）
- [x] T025 创建 FastAPI 入口 `backend/src/main.py`（挂载全部路由 + 启动时建表/迁移）

**Checkpoint**: 基础设施就绪——用户故事可并行开工

---

## Phase 3: User Story 1 - 商品意图识别与推荐 (Priority: P1) 🎯 MVP

**Goal**: 用户以自然语言表达购买意图，智能体识别意图并返回相关商品推荐（仅当前会话）

**Independent Test**: 登录后发送「想买一双跑鞋」，应流式返回 ≥1 个相关商品（含名称、价格、库存状态）

### Implementation for User Story 1

- [x] T026 [P] [US1] 创建商品语义检索 `backend/src/rag/retriever.py`（pgvector 检索 `products.embedding` 的 top-k 相似商品）
- [x] T027 [US1] 创建推荐服务 `backend/src/services/recommend.py`（从当前对话提取品类/预算/用途 → 调用检索 → 组装推荐，不读用户历史）
- [x] T028 [US1] 创建 recommend 工具 `backend/src/agents/tools/recommend.py` 并注册到 `graph.py`
- [x] T029 [US1] 集成测试 `backend/tests/integration/test_recommend.py`（「想买跑鞋」→ 返回相关商品；意图不足 → 追问澄清）

**Checkpoint**: 用户故事 1 独立可用，MVP 达成

---

## Phase 4: User Story 2 - 订单状态查询 (Priority: P1)

**Goal**: 登录用户查询自己订单状态，严格校验归属，禁止越权

**Independent Test**: 登录后发送「我的订单到哪了」→ 返回订单状态；提供他人订单号 → 拒绝且不泄露信息

### Implementation for User Story 2

- [x] T030 [P] [US2] 创建订单服务 `backend/src/services/orders.py`（按 user_id 查询订单列表，含 order_items 无 N+1 预加载）
- [x] T031 [US2] 创建 orders 工具 `backend/src/agents/tools/orders.py` 并注册到 `graph.py`
- [x] T032 [US2] 创建订单路由 `backend/src/api/routes_orders.py`（`GET /api/orders`，仅返回当前用户订单）
- [x] T033 [US2] 集成测试 `backend/tests/integration/test_orders.py`（查询本人订单成功；查询他人订单号 → 403 且不泄露存在性；未登录 → 401）

**Checkpoint**: 用户故事 1 与 2 均独立可用

---

## Phase 5: User Story 3 - 订单撤回/退款（判断 + 申请）(Priority: P2)

**Goal**: 依据 RAG 退款规则判断订单能否退款，符合则生成申请，不执行资金操作

**Independent Test**: 对符合规则的订单申请退款 → 生成 pending 申请并返回依据；对不符合规则的订单 → 说明原因不生成申请

### Implementation for User Story 3

- [x] T034 [P] [US3] 创建退款判断服务 `backend/src/services/refund.py`（检索 knowledge_entries 退款规则 → 结合订单状态判断 → 写 refund_applications 为 pending，不调用资金接口）
- [x] T035 [US3] 创建 refund 工具 `backend/src/agents/tools/refund.py` 并注册到 `graph.py`
- [x] T036 [US3] 创建退款路由 `backend/src/api/routes_refunds.py`（`POST /api/refunds`，校验订单归属）
- [x] T037 [US3] 集成测试 `backend/tests/integration/test_refund.py`（符合规则生成申请；不符合规则拒绝且说明原因；越权 403）

**Checkpoint**: 用户故事 1、2、3 均独立可用

---

## Phase 6: User Story 4 - 库存查询 (Priority: P2)

**Goal**: 用户查询商品库存状态（有货/无货/缺货）

**Independent Test**: 发送「XX 商品还有货吗」→ 返回有货/缺货；商品不存在 → 提示未找到

### Implementation for User Story 4

- [x] T038 [P] [US4] 创建库存服务 `backend/src/services/inventory.py`（按 product_id 查询 inventory）
- [x] T039 [US4] 创建 inventory 工具 `backend/src/agents/tools/inventory.py` 并注册到 `graph.py`
- [x] T040 [US4] 创建库存路由 `backend/src/api/routes_inventory.py`（`GET /api/products/{id}/inventory`）
- [x] T041 [US4] 集成测试 `backend/tests/integration/test_inventory.py`（有货/缺货/商品不存在）

**Checkpoint**: 用户故事 1–4 均独立可用

---

## Phase 7: User Story 5 - 商品问答（RAG 知识检索）(Priority: P3)

**Goal**: 用户询问商品属性/政策问题，基于向量知识库检索回答，无答案时不编造

**Independent Test**: 发送「这款支持 7 天无理由退货吗」→ 检索知识库回答；无答案时诚实说明

### Implementation for User Story 5

- [x] T042 [P] [US5] 扩展 `backend/src/rag/retriever.py` 支持检索 `knowledge_entries`（kind=product_knowledge）
- [x] T043 [US5] 创建 product_qa 工具 `backend/src/agents/tools/product_qa.py` 并注册到 `graph.py`
- [x] T044 [US5] 集成测试 `backend/tests/integration/test_product_qa.py`（知识库命中回答；无答案 → 诚实说明不编造）

**Checkpoint**: 全部 5 个用户故事独立可用

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: 跨故事收尾与体验完善

- [x] T045 [P] 创建会话历史路由 `backend/src/api/routes_conversations.py`（`GET /api/conversations/{id}/messages`，校验会话归属）
- [x] T046 [P] 创建前端 `frontend/index.html` + `frontend/css/style.css` + `frontend/js/app.js`（fetch + ReadableStream 消费 SSE 流式，登录/注册表单 + 对话界面）
- [x] T047 [P] 创建种子数据脚本 `backend/scripts/seed.py`（插入示例商品、库存、订单、退款规则与商品知识条目并生成 embedding）
- [x] T048 补充单元测试 `backend/tests/unit/`（意图分类、退款规则判断、会话清空逻辑等核心逻辑，覆盖率 ≥80%）——39 个测试全通过，总覆盖率 83%，关键路径（订单/退款/库存/安全）100%
- [ ] T049 运行 `quickstart.md` 全流程验证（5 个故事端到端 + 流式首字 ≤1s + 越权 100% 拦截）

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 无依赖，立即开始
- **Foundational (Phase 2)**: 依赖 Setup，阻塞所有用户故事
- **User Stories (Phase 3–7)**: 全部依赖 Foundational 完成；完成后可并行或按优先级顺序（P1→P2→P3）
- **Polish (Phase 8)**: 依赖目标故事完成

### User Story Dependencies

- **US1 (P1)**: Foundational 后即可开始，无跨故事依赖
- **US2 (P1)**: Foundational 后即可开始，独立于 US1
- **US3 (P2)**: 依赖 US2 的订单服务（复用订单归属校验）
- **US4 (P2)**: Foundational 后即可开始，独立
- **US5 (P3)**: 依赖 US1 的 retriever（扩展 knowledge_entries 检索）

### Within Each User Story

- 模型/服务 → 工具（注册到 graph）→ 端点 → 集成测试
- 核心逻辑遵循 TDD（先写测试确认失败，再实现）
- 故事完成后再进入下一个优先级

### Parallel Opportunities

- Phase 1 的 [P] 任务可并行
- Phase 2 的模型任务（T006–T012）可并行，安全模块（T014–T018）可并行
- Foundational 完成后，US1、US2、US4 可并行开工
- 每个故事内的 [P] 任务可并行

---

## Parallel Example: Foundational 模型层

```bash
# 9 张表的模型可并行创建：
Task: "创建 users 模型 backend/src/models/user.py"
Task: "创建 products + inventory 模型 backend/src/models/product.py"
Task: "创建 orders + order_items 模型 backend/src/models/order.py"
Task: "创建 refund_applications 模型 backend/src/models/refund.py"
Task: "创建 conversations + messages 模型 backend/src/models/conversation.py"
Task: "创建 knowledge_entries 模型 backend/src/models/knowledge.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. 完成 Phase 1（Setup）+ Phase 2（Foundational）
2. 完成 Phase 3（US1 商品推荐）
3. **STOP 验证**: 独立测试 US1（「想买跑鞋」→ 返回推荐）
4. 可演示 MVP

### Incremental Delivery

1. Setup + Foundational → 基础就绪
2. + US1 推荐 → 独立验证 → MVP 🎯
3. + US2 订单查询 → 独立验证（含越权）
4. + US3 退款 → 独立验证
5. + US4 库存 → 独立验证
6. + US5 商品问答 → 独立验证
7. + Polish（前端 UI + 种子数据 + 全流程验证）

### 关键约束提醒（宪法 + spec）

- 退款只判断 + 生成 pending 申请，**不执行资金操作**（FR-006）
- 订单归属校验，越权 100% 拒绝且不泄露（FR-002）
- 推荐仅当前会话，不读用户历史（FR-004）
- 会话超阈值清空内存上下文，DB 保留（FR-009）
- 密码哈希存储，日志不落明文（FR-011）

---

## Notes

- [P] 任务 = 不同文件、无依赖
- [Story] 标签映射到具体用户故事，便于追踪
- 每个用户故事可独立完成与测试
- 验证测试在实现前失败（TDD）
- 每个任务或逻辑组完成后提交
- 在任意 Checkpoint 停下可独立验证故事
- 避免：模糊任务、同文件冲突、破坏故事独立性的跨故事依赖
