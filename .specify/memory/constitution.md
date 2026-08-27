<!--
Sync Impact Report
==================
Version change: 1.0.0 → 1.1.0 (added frontend tech stack constraint)
Modified principles: none
Added sections:
  - 技术栈与架构约束: added 前端（Web 原生）条目
Removed sections: none
Follow-up TODOs: none
-->

# E-Commerce Agent（电商智能体）Constitution

## Core Principles

### I. 代码质量 (Code Quality)

所有代码 MUST 遵循统一风格与结构约束，确保可读、可维护、可评审：

- 全项目使用 Python，遵循 PEP 8，统一由 Ruff 负责 lint 与格式化；提交前 MUST 通过 lint 检查。
- 每个函数、类、模块 MUST 职责单一（SRP）；复杂逻辑 MUST 附带文档字符串与注释，
  说明「为什么」而非「做什么」。
- 所有公共 API MUST 标注完整类型（Python type hints）；禁止引入未使用的依赖与死代码。
- 命名 MUST 表达意图，禁止无意义缩写；魔法数字 MUST 提取为具名常量。

理由：电商智能体横跨订单、支付、库存、推荐等多个领域，代码质量直接决定缺陷率与迭代速度。

### II. 测试标准 (Testing Standards)

测试是交付的硬性门槛，而非可选动作：

- 核心业务逻辑 MUST 采用测试驱动开发（TDD）：先写测试 → 确认失败 → 再实现 → 重构。
- 单元测试覆盖率 MUST ≥ 80%；订单、支付、库存等关键路径覆盖率 MUST ≥ 90%。
- 集成测试 MUST 覆盖：LangGraph 工具调用链路、PostgreSQL 读写、pgvector 向量检索、
  FastAPI 端点。
- 每个 PR MUST 通过 CI 中的全部测试与覆盖率门禁，未通过禁止合并。
- 测试 MUST 可独立运行、可重复（不依赖执行顺序）；外部依赖 MUST mock 或使用测试容器。

### III. 用户体验一致性 (UX Consistency)

所有面向用户的输出 MUST 保持一致、可预测、可操作：

- 对话、商品推荐、错误提示等交互 MUST 使用统一话术模板与格式（术语、语气、结构一致）。
- 错误信息 MUST 可操作：明确说明发生了什么、为什么、以及用户下一步可以做什么。
- 前端交互 MUST 满足 WCAG 2.1 AA 无障碍标准；所有文本 MUST 可被屏幕阅读器正确读取。
- UI 组件 MUST 复用统一设计系统，禁止散落的自定义样式与不一致的交互模式。

理由：一致性降低用户认知成本，提升对智能体的信任与留存。

### IV. 性能要求 (Performance Requirements)

性能是硬性指标，纳入质量门禁：

- FastAPI 接口 P95 延迟 MUST ≤ 500ms；流式响应首字延迟 MUST ≤ 1s。
- 向量检索（pgvector）P95 延迟 MUST ≤ 200ms。
- 数据库查询 MUST 命中索引，禁止全表扫描；MUST 消除 N+1 查询。
- 性能关键路径 MUST 建立基准测试（benchmark），回归退化不得超过基线 10%。
- 所有外部 I/O（数据库、检索、模型调用）MUST 具备超时与重试策略，避免级联阻塞。

### V. 安全与合规 (Security & Compliance)

电商场景下安全与合规是不可协商的底线：

- 所有用户输入 MUST 校验与净化（防注入、XSS、提示注入）。
- 密码、支付信息、个人隐私数据（PII）MUST 加密存储，日志中禁止出现明文敏感信息。
- 所有 API MUST 鉴权（JWT / OAuth2），并遵循最小权限原则。
- 数据处理 MUST 遵守适用的隐私与数据保护法规；第三方数据使用 MUST 获得授权。

## 技术栈与架构约束 (Technology & Architecture Constraints)

- **代理框架**：LangGraph —— 用于构建、编排与观测多步骤智能体（状态图、工具调用、可恢复）。
- **后端框架**：FastAPI —— 提供异步 HTTP 服务与自动 OpenAPI 文档。
- **前端**：Web 原生（HTML / CSS / JavaScript，不引入前端框架），回复以流式方式呈现。
- **关系数据库**：PostgreSQL —— 存储结构化业务数据（商品、订单、用户、会话等）。
- **向量知识库**：PostgreSQL + pgvector —— 统一使用同一 PostgreSQL 实例存储向量与知识，
  避免引入独立向量数据库。
- **架构分层**：MUST 保持 API 层 / Agent 层 / 数据访问层清晰解耦；Agent 逻辑 MUST 不依赖
  HTTP 传输层，便于复用与测试。
- 引入新的框架或依赖 MUST 经过评审；选择时 SHOULD 优先成熟、受维护的组件。

## 开发工作流与质量门禁 (Development Workflow & Quality Gates)

- 所有变更 MUST 通过 feature branch + Pull Request 提交，且至少 1 名 reviewer 批准后方可合并。
- CI 质量门禁 MUST 依次执行：lint → 类型检查 → 单元测试 → 集成测试 → 覆盖率报告。
- 提交信息 MUST 遵循 Conventional Commits 规范（feat / fix / refactor / test / docs 等）。
- 复杂变更（新功能、架构调整）MUST 先产出规格说明（spec）并获得确认，再进入实现。

## Governance

- 本宪法优先级高于所有其他开发实践与惯例；冲突时以本宪法为准。
- 修订 MUST 满足：文档化变更理由 → 评审与批准 → 对破坏性变更提供迁移计划。
- 版本 MUST 遵循语义化版本（MAJOR.MINOR.PATCH）：原则删除/重定义升 MAJOR，新增原则升 MINOR，
  措辞修正升 PATCH。
- 每个 PR 与评审 MUST 核验是否符合本宪法；复杂度 MUST 有明确理由。

**Version**: 1.1.0 | **Ratified**: 2026-08-27 | **Last Amended**: 2026-08-27
