# Data Model: E-Commerce Agent

**Feature**: 001-ecommerce-agent | **Date**: 2026-08-27

> 本项目为纯本地 demo：所有数据（用户、商品、订单、库存、会话、退款、知识）均存储在
> 本项目 PostgreSQL 中，不对接任何外部系统。

## 表清单

| 表 | 用途 |
|----|------|
| users | 登录用户（用户名 + 密码，支持注册） |
| products | 商品（含 embedding，用于语义推荐） |
| inventory | 库存（独立表，实时变动） |
| orders | 订单 |
| order_items | 订单项 |
| refund_applications | 退款申请（判断 + 申请，不执行资金） |
| conversations | 会话（轮次计数） |
| messages | 消息（完整持久化） |
| knowledge_entries | 向量知识（退款规则 + 商品知识） |

## 字段定义

### users

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| username | text | NOT NULL, UNIQUE, 长度 3–50 |
| password_hash | text | NOT NULL（明文不入库） |
| created_at | timestamptz | NOT NULL, DEFAULT now() |

### products

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| name | text | NOT NULL |
| description | text | |
| price | numeric(10,2) | NOT NULL, >= 0 |
| category | text | |
| embedding | vector(N) | 用于语义推荐，维度由嵌入模型决定 |
| created_at | timestamptz | NOT NULL |

### inventory

| 字段 | 类型 | 约束 |
|------|------|------|
| product_id | UUID | PK, FK → products |
| quantity | int | NOT NULL, >= 0 |
| updated_at | timestamptz | NOT NULL |

### orders

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| order_no | text | NOT NULL, UNIQUE（用户可读的业务单号） |
| user_id | UUID | NOT NULL, FK → users |
| status | text | NOT NULL，枚举见下 |
| total_amount | numeric(10,2) | NOT NULL, >= 0 |
| created_at | timestamptz | NOT NULL |

### order_items

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| order_id | UUID | NOT NULL, FK → orders |
| product_id | UUID | NOT NULL, FK → products |
| quantity | int | NOT NULL, > 0 |
| price | numeric(10,2) | NOT NULL, >= 0 |

### refund_applications

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| user_id | UUID | NOT NULL, FK → users |
| order_id | UUID | NOT NULL, FK → orders |
| status | text | NOT NULL, DEFAULT 'pending'，枚举见下 |
| rule_verdict | text | 规则判断结论与依据 |
| created_at | timestamptz | NOT NULL |

### conversations

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| user_id | UUID | NOT NULL, FK → users |
| turn_count | int | NOT NULL, DEFAULT 0 |
| created_at | timestamptz | NOT NULL |
| updated_at | timestamptz | NOT NULL |

### messages

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| conversation_id | UUID | NOT NULL, FK → conversations |
| role | text | NOT NULL，枚举 user / assistant |
| content | text | NOT NULL |
| created_at | timestamptz | NOT NULL |

### knowledge_entries

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| kind | text | NOT NULL，枚举 refund_rule / product_knowledge |
| content | text | NOT NULL |
| embedding | vector(N) | 用于 RAG 检索 |
| metadata | jsonb | 附加元数据（来源、版本） |
| created_at | timestamptz | NOT NULL |

## 字段校验枚举

| 字段 | 允许值 |
|------|--------|
| orders.status | pending_payment / paid / shipped / in_transit / delivered |
| refund_applications.status | pending / approved / rejected |
| messages.role | user / assistant |
| knowledge_entries.kind | refund_rule / product_knowledge |

## 状态转换

- `orders.status`：pending_payment → paid → shipped → in_transit → delivered
- `refund_applications.status`：pending → approved / rejected（审核驱动，智能体只写 pending）

## 会话清空语义（FR-009）

- `messages` 完整持久化到数据库，**不删除**（供审计与历史查询）。
- 内存中的对话上下文（LangGraph 状态里的 messages）在 `turn_count` 超过阈值后**仅从
  内存清空**。
- `conversations.turn_count` 记录轮次，超过阈值触发内存清空；数据库记录保留。

## 索引设计（满足宪法性能要求）

- `users.username`：UNIQUE 索引
- `orders.user_id`：B-tree 索引（按用户查订单）
- `orders.order_no`：UNIQUE 索引（按单号查询）
- `order_items.order_id`：B-tree 索引（消除订单项 N+1）
- `messages.conversation_id`：B-tree 索引（按会话查消息）
- `inventory.product_id`：PK（自然唯一）
- `products.embedding`：HNSW 索引（向量检索 ≤200ms）
- `knowledge_entries.embedding`：HNSW 索引（RAG 检索 ≤200ms）

## 校验规则（源自 spec FR）

- **FR-002 订单归属**：订单查询/退款 MUST 校验 `orders.user_id == 当前用户`。
- **FR-006 退款不执行资金**：`refund_applications` 仅记录申请，无资金字段。
- **FR-004 推荐范围**：商品推荐不读取任何用户历史行为数据。
- 密码 MUST 哈希存储（bcrypt/argon2），日志不得记录明文。
