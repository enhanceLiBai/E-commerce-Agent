# Quickstart: E-Commerce Agent 端到端验证

**Feature**: 001-ecommerce-agent | **Date**: 2026-08-27

本文给出验证五大能力端到端工作的运行步骤，不含完整实现代码。实现细节见 tasks.md。

## 前置条件

- Python 3.11+
- PostgreSQL 16（含 pgvector 扩展）
- Anthropic API Key（LLM）
- 嵌入模型依赖（本地 sentence-transformers 或云嵌入，见 research.md 决策 5）

## 初始化

1. 创建数据库并启用扩展：`CREATE EXTENSION IF NOT EXISTS vector;`
2. 建表：按 data-model.md 的本地表结构创建。
3. 导入知识：将退款规则与商品知识写入 knowledge_entries 并生成 embedding。
4. 配置环境变量：数据库连接、LLM key、嵌入配置、对话轮次阈值。

## 启动

1. 后端：`uvicorn src.main:app --reload`
2. 前端：浏览器打开 `frontend/index.html`（静态服务）

## 验证场景

按 spec 的 5 个 User Story 逐一验证：

1. **商品推荐（P1）**：登录后发送「想买一双跑鞋」→ 应流式返回 ≥1 个相关商品。
2. **订单查询（P1）**：登录后发送「我的订单到哪了」→ 返回当前用户订单状态；发送他人
   订单号 → 应被拒绝且无信息泄露。
3. **退款申请（P2）**：对符合规则的订单发送「我要退款」→ 生成 pending 申请并返回依据；
   对不符合规则的订单 → 说明原因不生成申请。
4. **库存查询（P2）**：发送「XX 商品还有货吗」→ 返回有货/缺货。
5. **商品问答（P3）**：发送「这款支持 7 天无理由退货吗」→ 从知识库检索并回答；无答案时
   诚实说明不编造。

## 关键指标核对

- 流式首字 ≤ 1s（SC-007）
- 退款规则判断准确率 ≥ 95%（SC-003）
- 越权请求 100% 被拒（SC-004）
