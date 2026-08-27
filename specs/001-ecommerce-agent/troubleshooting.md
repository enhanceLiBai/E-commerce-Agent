# Troubleshooting：踩坑记录

**Feature**: 001-ecommerce-agent | **Date**: 2026-08-27

本文件记录在本地开发、启动与验证过程中实际踩到并解决的问题，作为 `quickstart.md` 的补充。
每个坑按「现象 → 根因 → 解决」展开，便于快速定位。

---

## 坑 1：前端用 `file://` 打开时无法登录 / 所有请求失败

### 现象

- 后端已正常启动，`/api/login` 用 curl / Swagger 都能登录成功。
- 但浏览器直接双击 `frontend/index.html` 打开后，登录一直失败，控制台报网络错误或 404。

### 根因

`frontend/js/app.js` 里所有请求都用**相对路径**：

```js
fetch("/api/login", ...)   // file:// 下解析成 file:///api/login
fetch("/api/chat", ...)
```

`file://` 协议下，`/api/xxx` 会被解析成 `file:///api/xxx`，根本不会发到 `http://localhost:8000` 的后端。
即便用别的静态服务器（如 `python -m http.server 8080`）托管，相对路径也会指向 `localhost:8080` 而非后端 8000。

### 解决

在 `app.js` 顶部显式声明后端地址，所有请求用绝对 URL：

```js
const API_BASE = "http://localhost:8000";
// fetch(API_BASE + "/api/login", ...)
// fetch(API_BASE + "/api/chat", ...)
```

### 避免

独立静态前端时，API 地址必须显式指向后端 origin；或让 FastAPI 用 `StaticFiles` 托管前端，使前后端同源。

---

## 坑 2：DeepSeek V4 thinking mode 与结构化输出冲突（400）

### 现象

意图分类静默失败，对话只会回「抱歉，我没理解你的意思…」的兜底话术。
后端日志 / 冒烟测试报错：

```
openai.BadRequestError: 400
{'error': {'message': 'Thinking mode does not support this tool_choice', ...}}
```

### 根因

- 项目用的 `deepseek-v4-flash` / `deepseek-v4-pro` 模型**默认开启 thinking mode（思考模式）**。
- `with_structured_output()` 底层通过 function calling 实现，会**强制发送 `tool_choice`**（`"required"` / 指定函数名）。
- DeepSeek V4 的 thinking mode **拒绝任何显式 `tool_choice`**，二者不兼容，直接返回 400。
- `intents.py` 里 `classify_intent` 用 `except Exception` 兜底，把 400 吞掉降级为 `fallback`，因此表面上看不到报错、只有「没理解」。

### 解决

在 `src/agents/llm.py` 的 `get_chat_model()` 统一关闭 thinking（这是全项目唯一的 LLM 构造入口，意图分类 / 退款判断 / 商品问答都经过它）：

```python
kwargs: dict[str, object] = {
    "model": settings.deepseek_model,
    "temperature": temperature,
    "extra_body": {"thinking": {"type": "disabled"}},
}
```

### 注意

- 关闭 thinking 后，`temperature` / `top_p` 等采样参数**失效但不报错**（DeepSeek 文档明确 thinking 模式不支持这些参数）。
- 若未来想让文案生成真正利用采样，需单独拆一套「开启 thinking」的模型配置。

---

## 坑 3：照 `quickstart.md` 跑 `uvicorn src.main:app` 报 ModuleNotFoundError

### 现象

```
ModuleNotFoundError: No module named 'src'
```

### 根因

入口实际在 `backend/src/main.py`，而 `quickstart.md` 写的是 `uvicorn src.main:app --reload`，
**必须在 `backend/` 目录下执行**，否则 `src` 包不在 `sys.path` 上。

### 解决

```powershell
cd D:\E-commerce-Agent\backend
uvicorn src.main:app --reload --port 8000
```

> 种子脚本同理：`python -m scripts.seed` 也必须在 `backend/` 目录跑（它依赖读取同目录的 `.env`）。

---

## 坑 4：PowerShell 控制台中文乱码

### 现象

跑 `python -m scripts.seed` / `_smoke.py` 时，中文输出变成 `鎰忓浘鍒嗙被…`。

### 根因

Windows PowerShell 默认 GBK 解码，而 Python 输出的是 UTF-8。

### 解决

跑 Python 前设置：

```powershell
$env:PYTHONIOENCODING='utf-8'
```

> 经 `conda run` 经管道透传时仍可能出现乱码，这属于**显示层问题，不影响实际数据**（可从乱码中辨认出内容、或写文件确认）。

---

## 快速自查清单

跑不起来时按顺序检查：

- [ ] Docker 容器 `pgvector-demo` 在运行（`docker ps`），端口 5432 已映射。
- [ ] 数据库 `ecommerce` 已创建（`init_db` 只建表不建库）。
- [ ] 已执行 `python -m scripts.seed`（否则无商品 / 知识向量 / demo 账号，登录与推荐都会空）。
- [ ] `backend/.env` 已填 `DEEPSEEK_API_KEY` 与 `ZHIPUAI_API_KEY`。
- [ ] 启动后端时已 `cd` 到 `backend/` 目录。
- [ ] 前端打开方式正确（直接 `file://` 打开需依赖坑 1 的 `API_BASE` 修复；建议 `python -m http.server 8080`）。
- [ ] 浏览器 `Ctrl + F5` 强制刷新，清掉旧 `app.js` 缓存。
