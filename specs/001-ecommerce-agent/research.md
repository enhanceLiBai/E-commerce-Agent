# Research: E-Commerce Agent 技术决策

**Feature**: 001-ecommerce-agent | **Date**: 2026-08-27

本文记录 Phase 0 的技术选型与决策。技术栈在宪法中已确定（LangGraph / FastAPI /
PostgreSQL / pgvector / Web 原生），此处补充实现层面的关键决策与备选方案。

## 决策清单

### 1. 代理编排 — LangGraph 状态图 + 条件路由
- **Decision**: 用 LangGraph StateGraph 实现：意图识别节点 → 条件路由 → 工具节点 →
  回复生成节点，支持多轮上下文。
- **Rationale**: 五类功能是明确的「意图 → 动作」映射，条件路由天然契合；LangGraph
  提供可观测、可恢复的状态机，满足宪法「可观测」要求。
- **Alternatives**: 纯 LangChain AgentExecutor（路由不够可控）；手写状态机（重复造轮子）。

### 2. 意图识别 — LLM 分类 + 工具路由
- **Decision**: 单个 LLM 节点做意图分类（recommend / order_query / refund /
  inventory / product_qa / fallback），映射到对应工具。
- **Rationale**: 五大意图边界清晰，分类准确率高；fallback 处理闲聊 / 转人工。
- **Alternatives**: 关键词规则（脆弱）；多模型级联（过度复杂）。

### 3. 流式输出 — SSE (Server-Sent Events)
- **Decision**: FastAPI StreamingResponse + SSE，前端用 EventSource 接收 token 流。
- **Rationale**: 单向服务器→客户端流，SSE 简单、原生支持、自动重连；Web 原生前端
  无额外依赖即可消费。
- **Alternatives**: WebSocket（双向，过重，无需）；长轮询（延迟高）。

### 4. RAG 检索 — pgvector + 余弦相似度
- **Decision**: 用 pgvector 存储知识/商品嵌入，HNSW 索引 + 余弦相似度检索 top-k。
- **Rationale**: 宪法规定向量库用 PostgreSQL + pgvector，统一存储、免运维独立向量库。
- **Alternatives**: 独立向量库（Chroma/Pinecone，违反宪法）；Elasticsearch（过重）。

### 5. 嵌入模型 — 本地 sentence-transformers（可配置）
- **Decision**: 默认本地 sentence-transformers（如 bge-m3），通过接口抽象可切换云端嵌入。
- **Rationale**: 商品/规则文本嵌入离线可用、数据不外泄，符合宪法安全原则；抽象层保留
  替换能力。
- **Alternatives**: OpenAI / Voyage 云嵌入（依赖外网、成本）；需在实现阶段确认具体模型。

### 6. 退款判断 — RAG 检索规则 + LLM 判断 + 生成申请
- **Decision**: 检索退款/退货规则（pgvector）→ LLM 结合订单状态与规则判断是否符合 →
  符合则写入退款申请（状态「待审核」），不调用任何资金接口。
- **Rationale**: 满足 spec FR-006「判断 + 申请、不自动执行资金」，符合宪法安全底线。
- **Alternatives**: 自动执行退款（违反 spec 与宪法）；纯规则引擎（规则多变，LLM 更灵活）。

### 7. 商品推荐 — 意图提取 + 语义检索
- **Decision**: 从当前对话提取意图（品类 / 预算 / 用途）→ pgvector 语义检索商品 → LLM
  生成推荐文案；仅用当前会话，不读历史。
- **Rationale**: 满足 spec FR-003/FR-004（推荐仅当前对话）；语义检索比关键词更贴合
  自然语言意图。
- **Alternatives**: 结构化 SQL 过滤（意图到字段映射脆弱）；用户画像推荐（违反 FR-004）。

### 8. 数据库访问 — SQLAlchemy 2.0 async + asyncpg
- **Decision**: SQLAlchemy 2.0 异步 ORM + asyncpg 驱动，FastAPI 全程 async。
- **Rationale**: 与 FastAPI 异步模型一致，避免阻塞事件循环；满足宪法性能要求。
- **Alternatives**: 同步 psycopg2（阻塞）；裸 asyncpg（样板多）。

### 9. 会话管理 — 轮次阈值 + 超限清空
- **Decision**: 会话与消息完整持久化到 PostgreSQL（不删除）；对话轮次计数，超过可配置
  阈值（默认较大）时仅清空内存中的对话上下文，数据库记录保留。
- **Rationale**: 满足 spec FR-009/FR-010；清空内存历史避免上下文膨胀与越权残留，同时
  保留完整审计记录。
- **Alternatives**: 物理删除消息（失去审计）；无限上下文（成本与越权风险）。

### 10. Agent 状态定义 — Pydantic BaseModel
- **Decision**: 用 Pydantic BaseModel 定义 LangGraph 的 AgentState（字段：user_id、
  messages、intent、current_order_no、current_product_id、turn_count）；intent 用
  `str, Enum` 约束五个意图 + fallback。
- **Rationale**: LangGraph 官方支持 Pydantic state；提供强类型 + 运行时字段校验，契合
  宪法代码质量原则；intent 枚举在进入图之前拦截非法值。
- **Alternatives**: TypedDict（更轻但无运行时校验）；纯 dict（无类型安全）。

### 11. 状态持久化 — PostgresSaver checkpoint
- **Decision**: LangGraph 状态持久化用 PostgresSaver，将 checkpoint 序列化进本地
  PostgreSQL。
- **Rationale**: 与「纯本地 demo」契合，无需引入独立存储；支持会话恢复与多轮上下文。
- **Alternatives**: MemorySaver（重启丢失，仅限单进程调试）。
