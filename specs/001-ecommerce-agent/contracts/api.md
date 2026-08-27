# API Contracts: E-Commerce Agent

**Feature**: 001-ecommerce-agent | **Date**: 2026-08-27

> 本项目为纯本地 demo，所有接口读写本地 PostgreSQL，无外部依赖。

## 认证

- 注册与登录接口匿名访问；其余售后接口使用 JWT Bearer。
- 订单/退款/会话历史接口 MUST 校验资源归属（越权返回 403，不泄露资源存在性）。

## 认证接口

### POST /api/register — 注册

- 请求体：`{ "username": "string", "password": "string" }`
- 响应：`201 { "user_id": "uuid", "username": "string" }`
- 校验：username 唯一、长度 3–50；password 哈希存储。

### POST /api/login — 登录

- 请求体：`{ "username": "string", "password": "string" }`
- 响应：`{ "access_token": "jwt", "token_type": "bearer" }`
- 错误：401（用户名或密码错误，不区分提示）。

## 业务接口

### POST /api/chat — 对话（SSE 流式）

- 认证：JWT（可选；售后操作需登录）
- 请求体：`{ "conversation_id": "uuid?", "message": "string" }`
- 响应：`text/event-stream`
  - `event: token` → `data: {"delta": "..."}`
  - `event: done` → `data: {"conversation_id": "...", "intent": "..."}`
- 说明：流式首字 ≤ 1s（SC-007）。

### GET /api/orders — 当前用户订单列表

- 认证：JWT（必填）
- 响应：`[{ "order_no": "...", "status": "...", "total_amount": 0, "items": [...] }]`

### POST /api/refunds — 提交退款申请

- 认证：JWT（必填）
- 请求体：`{ "order_no": "string" }`
- 响应：`{ "refund_id": "uuid", "status": "pending", "verdict": "符合规则：未发货可撤回" }`
- 越权：403（不泄露订单是否存在）；不符合规则：返回 verdict，不生成申请。

### GET /api/products/{id}/inventory — 库存查询

- 认证：可选
- 响应：`{ "product_id": "uuid", "in_stock": true, "quantity": 12 }`

### GET /api/conversations/{id}/messages — 会话历史

- 认证：JWT（必填，会话归属当前用户）
- 响应：`[{ "role": "user", "content": "..." }, ...]`（数据库完整记录）
