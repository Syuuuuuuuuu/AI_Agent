# AI Deep Research Agent

基于**阿里云 Qwen-Deep-Research 模型**的 AI Agent 服务，提供两条能力线：

- **Deep Research**：输入课题 → Agent 反问确认 → 多轮联网搜索 → 结构化报告（含引用来源）
- **Agent Chat**：通用 Think→Act→Observe 决策循环，支持工具调用（搜索/抓取/计算），可接入多种 LLM

**前后端分离架构**：Vue.js 3 前端 + FastAPI 后端，Docker Compose 一键部署。

---

## 目录

- [项目简介](#项目简介)
- [核心特性](#核心特性)
- [技术架构](#技术架构)
- [快速开始](#快速开始)
  - [环境要求](#环境要求)
  - [环境变量说明](#环境变量说明)
  - [Docker Compose 一键部署（推荐）](#docker-compose-一键部署推荐)
  - [本地开发运行](#本地开发运行)
- [API 文档](#api-文档)
  - [健康检查](#健康检查)
  - [创建调研任务](#创建调研任务)
  - [查询任务状态](#查询任务状态)
  - [回复模型反问](#回复模型反问)
  - [列出最近任务](#列出最近任务)
  - [Agent 聊天（非流式）](#agent-聊天非流式)
  - [Agent 聊天（流式 SSE）](#agent-聊天流式-sse)
- [设计与实现手记](#设计与实现手记)
  - [技术选型](#技术选型)
  - [核心实现](#核心实现)
  - [权衡与展望](#权衡与展望)
- [项目结构](#项目结构)
- [License](#license)

---

## 项目简介

在 AI 技术日新月异的今天，研究人员和开发者经常需要快速了解某个前沿领域的最新进展。传统的做法是手动搜索、阅读、整理大量资料，耗时费力。

**AI Deep Research Agent** 解决了这个痛点：

1. 你只需要提出一个研究课题
2. Agent 会**主动反问**，帮你明确研究方向
3. 确定方向后，Agent 自动执行**多轮联网搜索**
4. 最终生成一份**结构化的研究报告**，附带可追溯的引用来源

除了 Deep Research 专用工作流，项目还提供了一套**通用 AI Agent 基础设施**——Think→Act→Observe 决策循环、可扩展的工具注册机制、多 LLM Provider 抽象层、对话记忆管理和可观测性追踪。你可以通过 `/api/chat` 接口直接使用，或基于这套基础设施快速构建自己的 Agent 应用。

底层默认使用阿里云 DashScope 的 **qwen-deep-research** 模型（1M token 上下文窗口、32K 输出），同时支持接入 OpenAI / DeepSeek / 本地 vLLM 等任何兼容接口的 LLM。

---

## 核心特性

| 特性 | 说明 |
|------|------|
| 🔬 **Deep Research** | Qwen-Deep-Research 模型驱动，多轮联网搜索 + 深度推理 |
| 📝 **两步工作流** | 模型反问确认方向 → 深度调研生成报告 |
| 🤖 **Agent 决策循环** | Think→Act→Observe 显式循环，支持 prompt-based 和原生 function-calling 两种模式 |
| 🔧 **可扩展工具系统** | 内置 web_search / web_fetch / calculator，通过 ToolRegistry 按需注册新工具 |
| 🧠 **LLM Provider 抽象** | 统一接口屏蔽 API 差异，支持 DashScope / OpenAI / DeepSeek / 本地模型 |
| 💬 **通用 Chat API** | `/api/chat` 接收用户提问，Agent 自主决定调用哪些工具、何时回复 |
| 📊 **流式输出** | SSE 实时推送 Agent 思考过程、工具调用、最终回复 |
| 🔗 **引用来源** | 报告自动附带可追溯引用（[citation:N] 格式），前端点击高亮 |
| 📈 **可观测性** | Token 消耗追踪、费用估算、完整执行轨迹记录 |
| 🐳 **一键部署** | Docker Compose 启动前后端，无需手动配置数据库 |

---

## 技术架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                         用户浏览器                                  │
│                    http://localhost:80                              │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   前端容器 (Vue.js 3 + Nginx)                       │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │  Vue.js SPA  │  Nginx (静态文件 + API 代理)                   │ │
│  │  暗色主题 · 响应式 · 流式进度 · Markdown渲染                  │ │
│  └──────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                              │ /api/*
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   后端容器 (FastAPI + Python 3.13)                  │
│                                                                     │
│  ┌─────────────────── API Layer ───────────────────────────────┐   │
│  │  POST /research  │  GET /research/{id}  │  POST /api/chat   │   │
│  │  Deep Research    │  任务状态 & 结果      │  Agent Chat       │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                              │                                      │
│  ┌─────────────────── Agent Core ──────────────────────────────┐   │
│  │                                                             │   │
│  │  ThinkActObserveLoop           QwenDeepResearchAgent        │   │
│  │  ┌──────┐ ┌──────┐ ┌───────┐  ┌──────────┐ ┌──────────┐   │   │
│  │  │Think │→│ Act  │→│Observe│  │ Step 1   │→│ Step 2   │   │   │
│  │  │ 推理 │ │调工具│ │看结果 │  │ 反问确认  │ │ 深度研究  │   │   │
│  │  └──────┘ └──┬───┘ └───┬───┘  └──────────┘ └──────────┘   │   │
│  │              │          │                                   │   │
│  └──────────────┼──────────┼───────────────────────────────────┘   │
│                 │          │                                       │
│  ┌──────────────┼──────────┼───────────────────────────────────┐   │
│  │        Tools │    Memory│       LLM Providers               │   │
│  │  ┌──────────┐│ ┌───────┐│  ┌──────────┐ ┌──────────────┐   │   │
│  │  │web_search││ │Conv   ││  │DashScope │ │OpenAI/DeepSeek│  │   │
│  │  │web_fetch ││ │Memory ││  │Provider  │ │Provider       │  │   │
│  │  │calculator││ │       ││  └──────────┘ └──────────────┘   │   │
│  │  └──────────┘│ └───────┘│                                   │   │
│  └──────────────┴──────────┴───────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│              LLM APIs (DashScope / OpenAI / DeepSeek / vLLM)       │
│            qwen-deep-research · qwen-plus · gpt-4o · deepseek      │
└─────────────────────────────────────────────────────────────────────┘
```

### 两条工作流

```
Deep Research 工作流:
    POST /research → Agent 反问(Step 1) → 用户回复 → 多轮搜索 → Markdown 报告

Agent Chat 工作流:
    POST /api/chat → Think(推理) → Act(调工具) → Observe(处理结果) → 循环直到完成
```

---

## 快速开始

### 环境要求

- **Docker** & **Docker Compose** ≥ 2.0
- **阿里云 DashScope API Key**（[获取地址](https://dashscope.console.aliyun.com/apiKey)）
  - 注意：qwen-deep-research 目前仅支持**华北2（北京）地域**的 API Key
- **阿里云百炼 WorkspaceId**（华北2-北京地域业务空间 ID）
- **（可选）** OpenAI / DeepSeek 等其他 LLM 的 API Key，用于 Agent Chat

### 环境变量说明

在项目根目录创建 `.env` 文件（参考 `.env.example`），配置以下变量：

| 变量名 | 必填 | 说明 | 示例值 |
|--------|------|------|--------|
| `DASHSCOPE_API_KEY` | ✅ 是 | 阿里云 DashScope API Key（华北2-北京地域） | `sk-xxxxxxxxxxxxxxxx` |
| `DASHSCOPE_WORKSPACE_ID` | ✅ 是 | 阿里云百炼业务空间 ID（华北2-北京地域） | `your-workspace-id` |
| `DASHSCOPE_BASE_HTTP_API_URL` | 否 | 手动指定完整 DashScope API URL | `https://xxx.cn-beijing.maas.aliyuncs.com/api/v1` |
| `HOST` | 否 | 服务监听地址（默认 `0.0.0.0`） | `0.0.0.0` |
| `PORT` | 否 | 服务监听端口（默认 `8000`） | `8000` |
| `LOG_LEVEL` | 否 | 日志级别：`DEBUG`/`INFO`/`WARNING`/`ERROR` | `INFO` |
| `TASK_TTL` | 否 | 任务过期时间（秒，默认 3600） | `3600` |
| `LLM_PROVIDER` | 否 | Agent Chat 使用的 LLM 提供者（`dashscope`/`openai`/`openai_compatible`） | `openai` |
| `LLM_MODEL` | 否 | Agent Chat 使用的模型名 | `gpt-4o-mini` |
| `LLM_API_KEY` | 否 | Agent Chat 的 API Key（默认复用 `DASHSCOPE_API_KEY`） | `sk-...` |
| `LLM_BASE_URL` | 否 | Agent Chat 的 API Base URL（用于 OpenAI 兼容接口） | `https://api.deepseek.com/v1` |
| `AGENT_MAX_ITERATIONS` | 否 | Agent 最大推理轮数（默认 10） | `10` |

> **获取 API Key**：前往 [阿里云 DashScope 控制台](https://dashscope.console.aliyun.com/apiKey)。Deep Research 功能需要 qwen-deep-research 模型（仅华北2-北京地域）。Agent Chat 功能支持任意兼容接口的模型。

### Docker Compose 一键部署（推荐）

```bash
# 1. 克隆仓库
git clone <repo-url>
cd ai-deep-research-agent

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，至少填入 DASHSCOPE_API_KEY 和 DASHSCOPE_WORKSPACE_ID
# 如果要使用 Agent Chat，还需配置 LLM_PROVIDER / LLM_MODEL / LLM_API_KEY

# 3. 一键启动
docker compose up -d
```

启动后访问：
- **前端界面**：http://localhost
- **API 文档 (Swagger)**：http://localhost:8000/api/docs
- **健康检查**：http://localhost:8000/api/health

```bash
# 查看日志
docker compose logs -f

# 停止服务
docker compose down
```

### 本地开发运行

**后端**：

```bash
cd backend
uv sync
cp ../.env.example ../.env  # 编辑 .env 填入必需变量
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**前端**：

```bash
cd frontend
npm install
npm run dev
```

前端 Vite 开发服务器启动在 http://localhost:5173，自动代理 `/api` 到后端 8000 端口。

---

## API 文档

### 健康检查

```bash
curl -X GET http://localhost:8000/api/health
```

响应：
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "model": "qwen-deep-research"
}
```

---

### 创建调研任务

```bash
curl -X POST http://localhost:8000/api/research \
  -H "Content-Type: application/json" \
  -d '{
    "topic": "人工智能在2026年的前沿进展",
    "focus_areas": ["LLM", "多模态", "AI Agent"],
    "max_search_rounds": 5
  }'
```

响应：
```json
{
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "pending",
  "message": "任务已创建，Agent 正在分析课题..."
}
```

---

### 查询任务状态

```bash
curl -X GET http://localhost:8000/api/research/{task_id}
```

**awaiting_reply 状态**（等待用户确认方向）：
```json
{
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "topic": "人工智能在2026年的前沿进展",
  "status": "awaiting_reply",
  "progress": {
    "phase": "planning",
    "message": "等待用户确认研究方向",
    "detail": {
      "question": "您希望重点关注哪个具体领域？LLM架构创新、多模态融合、Agent应用落地，还是AI安全与对齐？"
    }
  },
  "clarification": {
    "question": "您希望重点关注哪个具体领域？LLM架构创新、多模态融合、Agent应用落地，还是AI安全与对齐？",
    "suggestions": [
      "LLM架构创新：MoE、状态空间模型等新型架构",
      "多模态融合：视觉-语言-行动的端到端模型",
      "AI Agent：工具使用、长程规划与自主决策"
    ]
  },
  "result": null,
  "created_at": "2026-07-09T10:30:00+00:00",
  "updated_at": "2026-07-09T10:30:15+00:00"
}
```

**completed 状态**（包含完整报告）：
```json
{
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "topic": "人工智能在2026年的前沿进展",
  "status": "completed",
  "progress": {
    "phase": "completed",
    "message": "研究完成：共执行 5 轮搜索，引用 12 个来源"
  },
  "result": {
    "report": "## 摘要\n\n2026年，人工智能领域呈现出...",
    "citations": [
      { "index": 1, "title": "Deep Learning Review 2026", "url": "https://arxiv.org/abs/2601.00001" }
    ],
    "search_rounds": 5,
    "created_at": "2026-07-09T10:30:00+00:00",
    "completed_at": "2026-07-09T10:32:30+00:00"
  },
  "created_at": "2026-07-09T10:30:00+00:00",
  "updated_at": "2026-07-09T10:32:30+00:00"
}
```

---

### 回复模型反问

```bash
curl -X POST http://localhost:8000/api/research/{task_id}/clarify \
  -H "Content-Type: application/json" \
  -d '{
    "reply": "我希望重点聚焦在LLM架构创新和AI Agent应用落地两个方面"
  }'
```

响应：
```json
{
  "task_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "researching",
  "message": "已收到聚焦方向，Agent 正在执行深度研究..."
}
```

---

### 列出最近任务

```bash
curl -X GET "http://localhost:8000/api/research?limit=10"
```

---

### Agent 聊天（非流式）

通用的 AI Agent 对话接口。Agent 通过 Think→Act→Observe 循环自动调用工具（搜索、抓取网页、计算），最终给出综合回复。

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "帮我搜索最新的 Python 3.13 新特性，并总结关键变化",
    "max_iterations": 5,
    "temperature": 0.7,
    "enable_tools": true
  }'
```

响应：
```json
{
  "trace_id": "a1b2c3d4",
  "message": "根据搜索结果，Python 3.13 的主要新特性包括...",
  "tool_calls": [
    {
      "tool_name": "web_search",
      "arguments": { "query": "Python 3.13 new features 2026" },
      "success": true,
      "result": "{\"results\": [{\"title\": \"...\", \"url\": \"...\", \"snippet\": \"...\"}], \"total\": 5}"
    }
  ],
  "iterations": 2,
  "tokens_used": 1250,
  "elapsed_seconds": 3.2,
  "estimated_cost": 0.0015,
  "status": "completed"
}
```

请求参数：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `message` | string | ✅ | 用户输入的消息或任务 |
| `system_prompt` | string | 否 | 自定义系统提示词（覆盖默认） |
| `max_iterations` | int | 否 | 最大推理轮数（1-50，默认 10） |
| `temperature` | float | 否 | LLM 温度（0.0-2.0，默认 0.7） |
| `enable_tools` | bool | 否 | 是否启用工具调用（默认 true） |

---

### Agent 聊天（流式 SSE）

通过 Server-Sent Events 实时推送 Agent 的思考过程、工具调用和回复。

```bash
curl -X POST http://localhost:8000/api/chat/stream \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{
    "message": "计算 (324 * 17) / (sqrt(256) + 3) 的结果，并搜索这个结果在数学中是否有特殊意义"
  }'
```

SSE 事件流示例：
```
data: {"event_type":"thinking","message":"正在思考... (第 1 轮推理)","content":"","tool_name":null}

data: {"event_type":"thinking","message":"","content":"我需要先计算这个表达式的值，然后搜索其数学意义。","tool_name":null}

data: {"event_type":"acting","message":"调用工具: calculator","content":"","tool_name":"calculator"}

data: {"event_type":"observing","message":"工具结果 (calculator): 成功","content":"","tool_name":null}

data: {"event_type":"thinking","message":"正在思考... (第 2 轮推理)","content":"","tool_name":null}

data: {"event_type":"done","message":"完成: 2 轮推理, 1 次工具调用","content":"最终计算结果为 289，在数学中...","tool_name":null}
```

事件类型：
- `thinking` — Agent 正在推理，`content` 携带流式文本
- `acting` — 正在调用工具，`tool_name` 指示工具名
- `observing` — 工具调用完成
- `done` — 执行完毕，`metadata` 包含统计信息
- `error` — 执行出错

---

## 设计与实现手记

### 技术选型

#### 后端：为什么选择 FastAPI？

| 考量维度 | 选择理由 |
|----------|----------|
| **异步原生支持** | 原生 `async/await`，LLM API 调用长达数十秒，异步模型避免阻塞事件循环 |
| **自动 API 文档** | Pydantic 类型注解驱动，零额外代码生成 Swagger / ReDoc |
| **Pydantic 集成** | 请求验证、序列化、错误响应自动生成 |
| **生态成熟** | CORS 中间件、SSE 支持（`StreamingResponse`）、生产级 ASGI 服务器 |

**对比方案**：
- **Flask**：同步模型为主，SSE 流式输出需额外线程池，类型安全弱
- **Django REST**：过重，无 ORM 需求的 API 服务不需要视图集/序列化器层

#### 前端：为什么选择 Vue.js 3？

| 考量维度 | 选择理由 |
|----------|----------|
| **响应式数据流** | Composition API + `ref`/`computed` 精准驱动 UI。任务状态轮询 → 自动更新视图，无手动 DOM 操作 |
| **单文件组件 (SFC)** | Template + Script + Style 合一，每个组件职责清晰 |
| **渐进式** | 无需 TypeScript 强制，marked.js 渲染 Markdown，Vite 极速热更新 |
| **部署简单** | `vite build` 产出纯静态文件，Nginx 直接 serve，多阶段 Docker 产物极小 |

#### 为什么前后端分离 + Nginx 反向代理？

```
浏览器 → Nginx (:80) → / → 静态文件 (Vue SPA)
                      → /api/* → proxy_pass → FastAPI (:8000)
```

1. **关注点分离**：前端专注 UI 交互，后端专注 Agent 逻辑和模型调用
2. **独立扩缩容**：前端是静态资源可上 CDN；后端按任务量水平扩展
3. **SSE 支持**：Nginx `proxy_buffering off` 确保流式响应不被缓冲
4. **开发体验**：Vite 热更新秒级生效；uvicorn `--reload` 自动重启

#### 为什么这样设计 API？

本项目 API 围绕两层不同的抽象设计：

**第一层：Deep Research 任务 API（`/api/research`）**

```
POST /api/research          → 立即返回 task_id（201 Created）
GET  /api/research/{id}     → 轮询任务状态和结果
POST /api/research/{id}/clarify → await_reply 阶段提交用户回复
```

采用 **异步任务 + 轮询** 模式而非 WebSocket。Qwen-Deep-Research 单次调用耗时数十秒到数分钟，WebSocket 长时间保持连接增加代理层管理负担，重连逻辑复杂。RESTful 轮询更简单可靠：前端 2s 轮询（研究进行中缩短至 0.8s），断开自动恢复。

Agent 的两步工作流（反问→研究）被映射为两个 RESTful 端点而非一个 `/chat` 端点。好处是：端点职责单一；前端可按状态枚举驱动 UI（`v-if="status === 'awaiting_reply'"`）；可在两阶段间插入人工审核。

**第二层：Agent Chat API（`/api/chat`）**

```
POST /api/chat         → Agent 执行 Think→Act→Observe 循环 → 返回最终回复
POST /api/chat/stream  → SSE 流式推送 Agent 执行全过程
```

这是一个通用的 AI Agent 接口，与 Deep Research 独立。它接收用户任意提问，Agent 自主决定是否调用工具、调用哪些工具、何时回复。支持参数化配置（model、temperature、max_iterations、enable_tools）。

**Pydantic 模型驱动的类型安全**：从 `ResearchRequest` 到 `ChatRequest`、`ChatResponse`，所有数据结构均为强类型的 Pydantic 模型，自动生成 Swagger 文档、请求校验、序列化/反序列化。

#### 为什么用内存存储而非数据库？

这是一个**刻意的设计决策**。详见 [权衡与展望](#权衡与展望)。

---

### 核心实现

#### 1. Agent 决策逻辑（一）：Deep Research 状态机

Deep Research Agent 是一个**严格单向流转的状态机**：

```
PENDING → CLARIFYING → AWAITING_REPLY → RESEARCHING → COMPLETED/FAILED
```

关键实现：
- `TaskManager.create_task()` 用 `asyncio.create_task()` 后台启动 Agent，不阻塞 HTTP 响应
- **CLARIFYING → AWAITING_REPLY**：Agent 主动暂停，等待外部输入。这是 Agent 自主决策的体现——判断信息不足，提出问题
- **AWAITING_REPLY → RESEARCHING**：用户回复通过 `/clarify` 端点触发，Agent 将原始课题 + 反问 + 用户回复拼接为 Qwen-Deep-Research 要求的 `user → assistant → user` 三步对话格式
- 兜底机制：如果用户不提供聚焦回复，Agent 使用 `"请根据你的专业判断确定研究重点"` 继续执行

#### 2. Agent 决策逻辑（二）：Think→Act→Observe 循环

通用 Agent Chat 采用**显式的 Agent 循环**——这是本项目"现代 Agent 基础设施"的核心：

```
用户输入
  ↓
┌─ Think ──────────────────────────┐
│   LLM 推理：分析任务，决定下一步   │
└──────────┬──────────────────────┘
           ↓
     需要调用工具？
     /          \
   是            否
    ↓             ↓
┌─ Act ─┐      直接回复用户
│ 执行工具 │         ↓
└───┬───┘        [结束]
    ↓
┌─ Observe ─┐
│ 处理工具结果 │
└─────┬─────┘
      ↓
  回到 Think（携带工具结果继续推理）
```

**双模式工具调用**：`ThinkActObserveLoop` 支持两种工具调用模式：

1. **原生 function-calling**：当 LLM 支持（如 OpenAI / qwen-plus），使用标准 `tools` 参数，Agent 从 `response.tool_calls` 中解析
2. **Prompt-based**：当 LLM 不支持原生 function-calling（如 qwen-deep-research），将工具描述注入 system prompt，正则提取 `{"tool_call": {...}}` JSON 块

**最大迭代保护**：配置 `max_iterations`（默认 10），防止 Agent 陷入无限工具调用循环。达到上限后强制生成最终回复。

#### 3. 工具系统（Tool Registry）

Project 的 Tool 系统由三层组成：

```
ToolRegistry (注册中心，全局单例)
  ├── WebSearchTool  → DuckDuckGo Lite API（无需 API Key）
  ├── WebFetchTool   → HTTP GET + HTML → 纯文本提取（内置 html.parser）
  └── CalculatorTool → 安全沙箱 eval（白名单函数 + 危险操作拦截）
```

每个工具实现 `BaseTool` 接口：

```python
class BaseTool(ABC):
    name: str           # 唯一名称
    description: str    # LLM 可理解的用途说明
    parameters: list    # 参数定义（名字、类型、是否必填、默认值）
    
    async def execute(**kwargs) -> ToolResult  # 执行工具逻辑
    
    def to_openai_function() -> dict           # 导出 function-calling 格式
    def to_prompt_description() -> str         # 导出纯文本描述
```

`to_openai_function()` 和 `to_prompt_description()` 分别服务于原生 function-calling 和 prompt-based 两种模式。新增工具只需实现 `BaseTool` 并注册到 `tool_registry`，无需修改 Agent 循环代码。

#### 4. LLM Provider 抽象层

屏蔽不同模型 API 的差异，对外暴露统一接口：

```
BaseLLMProvider (抽象基类)
  ├── chat(messages, tools, ...) → LLMResponse
  ├── chat_stream(messages, tools, ...) → AsyncGenerator[LLMStreamChunk]
  ├── supports_tool_calling() → bool
  ├── count_tokens(text) → int
  └── calculate_cost(prompt_tokens, completion_tokens) → float

DashScopeProvider    → 阿里云 qwen-deep-research / qwen-plus / qwen-max
OpenAIProvider       → OpenAI / DeepSeek / Azure / 本地 vLLM（任何 OpenAI 兼容接口）
```

`create_provider()` 工厂函数根据配置动态创建对应实例：

```python
# DashScope
provider = create_provider("dashscope", model="qwen-plus", api_key="sk-...")

# DeepSeek (OpenAI-compatible)
provider = create_provider("openai", model="deepseek-chat",
                           api_key="sk-...", base_url="https://api.deepseek.com/v1")
```

#### 5. 对话记忆管理（ConversationMemory）

```
ConversationMemory
  ├── 消息管理: add_user / add_assistant / add_tool_result
  ├── Token 感知: estimate_tokens → 自动截断旧消息
  ├── 截断策略: 保留 system prompt → 从旧到新删除 → 至少保留 4 条非 system 消息
  └── 摘要: ConversationSummarizer 使用 LLM 压缩长对话
```

`ConversationMemory` 同时支持多轮对话格式（传给 LLM）和压缩上下文格式（用于 prompt-based 工具调用）。截断策略确保在 token 预算内尽可能保留最近上下文。

#### 6. 流式响应的阶段检测

Qwen-Deep-Research 的流式输出没有显式 `phase` 字段。`ResponseProcessor` 通过**关键词驱动的阶段状态机**推断：

```python
PHASE_KEYWORDS = {
    PLANNING:   ["研究规划", "调研计划", "research plan"],
    SEARCHING:  ["正在搜索", "联网搜索", "searching"],
    ANALYZING:  ["分析中", "整合信息", "analyzing"],
    GENERATING: ["生成报告", "撰写", "generating"],
}
```

阶段**单向前进**（不倒退），只有检测到新阶段才发出 `progress` 事件——避免每个 token 触发 UI 更新。

#### 7. 引用提取的两步策略

1. **实时提取**：流式输出中正则匹配 `[citation:N]`，立即渲染为可点击引用标记
2. **终态解析**：报告完成后从末尾提取结构化引用 `[N] Title - URL`

前端用 `marked.js` 预处理：`[citation:1]` → `<sup><span class="citation-badge">[1]</span></sup>`，点击自动高亮侧边栏对应条目。

---

### 权衡与展望

#### 设计哲学：先跑通，再优化

这个项目的设计遵循 **"先解决核心价值，再逐步完善基础设施"** 的原则。在原型阶段，以下取舍是刻意的：

#### 当前局限性

| 局限 | 说明 | 为什么接受这个取舍 | 影响 |
|------|------|------|------|
| **内存存储** | 任务/Memory 数据仅存于进程内存（`dict` + `threading.Lock`） | 引入 PostgreSQL/Redis 会增加部署复杂度（额外容器、迁移脚本、连接池），与"Docker Compose 一键部署"目标冲突 | 进程重启丢失数据；无法水平扩展 |
| **无用户隔离** | 所有任务在同一命名空间，无用户系统 | 当前场景是"个人工具"或"内网团队共享" | 无法作为 SaaS 开放给多租户 |
| **无身份认证** | API 完全开放，无鉴权 | 部署在内网/本地，认证不是核心价值 | 公网暴露有安全风险 |
| **同步 SDK 桥接** | `dashscope.Generation.call` 是阻塞同步调用，通过 `run_in_executor()` 桥接 | DashScope 官方 SDK 无原生 async 接口。FastAPI 默认线程池 40 worker，原型阶段够用 | 极高并发（>100 QPS）下线程池成瓶颈 |
| **关键词阶段检测** | `ResponseProcessor` 通过关键词推断模型阶段 | 模型不输出结构化阶段信息。误判仅影响前端进度动画，不影响报告质量 | 某些边缘情况可能漏过阶段切换 |
| **HTML 解析精度** | WebFetchTool 使用内置 `html.parser`，非专业爬虫引擎 | 避免引入 BeautifulSoup/lxml 加重依赖。内置解析器能覆盖 80% 的网页场景 | 复杂 JS 渲染页面无法提取内容 |

#### 百万级用户的架构演进

**1. 存储层：从内存到分层持久化**

```
现在: 内存 dict + threading.Lock（每 5 分钟清理过期任务）
  ↓
第一阶段: Redis Cluster + PostgreSQL
  →  Redis 存任务热状态（status/progress，TTL 自动过期）
  →  PostgreSQL 存报告和引用（全文索引，支持搜索历史报告）
  →  SQLAlchemy ORM + Alembic 管理 schema 迁移
  ↓
第二阶段: OSS/S3 冷存储
  →  超过 30 天未访问的报告转存对象存储，DB 仅保留 URL 指针
```

**2. 计算层：从单进程到事件驱动分布式**

```
现在: FastAPI 单进程 asyncio + 线程池桥接 SDK
  ↓
第一阶段: 多 Worker + 任务队列
  →  Gunicorn + Uvicorn workers 处理 HTTP
  →  Celery / ARQ 管理异步 Agent 任务，Worker 崩溃可被重新调度
  ↓
第二阶段: Kubernetes 弹性伸缩 + 消息队列
  →  HPA 根据队列深度 + CPU 自动扩缩 Pod
  →  RocketMQ / Kafka 保证任务不丢失
  →  Ingress 按 tenant_id 路由，多租户隔离
  ↓
第三阶段: GPU Worker 池自建推理
  →  vLLM / TGI 部署自有推理，降低第三方 API 延迟和成本
  →  Traffic Splitting 实现模型热切换
```

**3. 前端层：从单体 SPA 到微前端**

```
现在: 单个 Nginx 容器 serve Vue.js SPA
  ↓
第一阶段: CDN 分发（CloudFront / 阿里云 CDN），content-hash 长期缓存
  ↓
第二阶段: 微前端（报告查看 / 任务管理 / 数据看板 独立部署，Module Federation 集成）
```

**4. 可靠性与容灾**

```
现在: 单 region 单模型
  ↓
多模型 + 多 region 容灾:
  主：DashScope 北京 → 备：备用 region → 降级：开源模型自建推理
  ↓
熔断与降级:
  →  模型 API 超时/错误率超过阈值 → 自动熔断，返回缓存的报告
  →  搜索 API 不可用 → 降级为纯文本回答，前端提示"未联网"
```

**5. 安全与多租户**

```
现在: 无认证
  ↓
  →  OAuth 2.0 / JWT 认证（GitHub / Google / 企业 SSO）
  →  API Gateway（Kong / APISIX）统一鉴权 + 限流 + 审计
  →  数据库行级安全策略 (RLS) 按 tenant_id 隔离
  →  API Key 配额管理（免费层 / Pro 层）
```

> **成本参考**：第一阶段（Redis + PostgreSQL + Celery）增加 ~30% 部署复杂度，支持 1,000+ DAU；第二阶段（Kubernetes + 消息队列）适合 10 万+ DAU，需专职 SRE；第三阶段（GPU 池自建推理）在日调用量 >100 万次时具备经济性。

---

## 项目结构

```
ai-deep-research-agent/
│
├── backend/                              # Python FastAPI 后端
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                       # FastAPI 入口 + 全部 API 端点
│   │   ├── agent/
│   │   │   ├── __init__.py
│   │   │   ├── qwen_research_agent.py    # Deep Research Agent（两步工作流）
│   │   │   ├── response_processor.py     # 流式响应解析 + 阶段检测
│   │   │   └── agent_loop.py             # Think→Act→Observe 通用 Agent 循环
│   │   ├── tools/
│   │   │   ├── __init__.py
│   │   │   ├── base.py                   # BaseTool 抽象类 + ToolResult
│   │   │   ├── registry.py               # ToolRegistry 注册中心
│   │   │   ├── web_search.py             # 网络搜索工具 (DuckDuckGo)
│   │   │   ├── web_fetch.py              # 网页抓取工具 (HTML→Text)
│   │   │   └── calculator.py             # 安全计算器工具
│   │   ├── llm/
│   │   │   ├── __init__.py               # create_provider() 工厂函数
│   │   │   ├── base.py                   # BaseLLMProvider 抽象基类
│   │   │   ├── dashscope_provider.py     # DashScope (Qwen 系列)
│   │   │   └── openai_provider.py        # OpenAI / DeepSeek / vLLM 兼容
│   │   ├── memory/
│   │   │   ├── __init__.py
│   │   │   ├── conversation.py           # ConversationMemory（token 感知截断）
│   │   │   └── summary.py                # ConversationSummarizer（LLM 压缩）
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── schemas.py                # Pydantic 请求/响应模型
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   └── task_manager.py           # 任务生命周期管理
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── config.py                 # 环境配置
│   │       ├── logger.py                 # 日志（loguru）
│   │       └── observability.py          # Token 追踪 + 成本估算 + 执行轨迹
│   ├── tests/
│   │   ├── test_api.py                   # Research API 测试
│   │   ├── test_chat_api.py              # Chat API 测试
│   │   ├── test_agent.py                 # Agent 核心测试
│   │   ├── test_agent_loop.py            # Agent 循环测试
│   │   ├── test_tools.py                 # 工具模块测试
│   │   ├── test_memory.py                # 记忆管理测试
│   │   ├── test_observability.py         # 可观测性测试
│   │   ├── test_config.py                # 配置测试
│   │   └── test_task_manager.py          # 任务管理器测试
│   ├── docker/
│   │   └── Dockerfile
│   ├── pyproject.toml
│   └── uv.lock
│
├── frontend/                             # Vue.js 3 前端
│   ├── src/
│   │   ├── main.js                       # Vue 入口
│   │   ├── App.vue                       # 根组件 + 全局状态管理
│   │   ├── router.js
│   │   ├── api/
│   │   │   └── index.js                  # API 请求封装
│   │   ├── views/
│   │   │   └── HomeView.vue              # 主页面
│   │   ├── components/
│   │   │   ├── ResearchForm.vue          # 调研课题表单
│   │   │   ├── ClarificationBox.vue      # 反问确认卡片
│   │   │   ├── ProgressTracker.vue       # 进度步骤指示器
│   │   │   ├── ReportViewer.vue          # Markdown 报告渲染
│   │   │   ├── CitationPanel.vue         # 引用来源侧边栏
│   │   │   ├── TaskHistory.vue           # 历史任务列表
│   │   │   ├── StatusBanner.vue          # 状态横幅
│   │   │   ├── ExampleTopics.vue         # 示例课题
│   │   │   └── ToastMessage.vue          # Toast 通知
│   │   └── assets/
│   │       └── main.css                  # 全局样式
│   ├── index.html
│   ├── vite.config.js
│   ├── Dockerfile                        # 多阶段构建（build + nginx）
│   ├── nginx.conf                        # Nginx 配置（SPA + API代理 + SSE）
│   └── package.json
│
├── docker-compose.yml                    # 一键部署编排
├── .env.example                          # 环境变量模板
└── README.md                             # 项目文档
```

---

## License

MIT License

---

> 如果这个项目对你有帮助，欢迎给个 ⭐ Star！
