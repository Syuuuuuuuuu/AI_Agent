"""
FastAPI 应用入口
----------------
AI Deep Research Agent 服务的 HTTP API 层。

提供以下端点：
- POST /api/research         提交调研任务
- GET  /api/research/{task_id}  查询任务状态/结果
- POST /api/research/{task_id}/clarify  回复模型反问
- GET  /api/research         列出最近任务
- POST /api/chat             通用 Agent 聊天（Think→Act→Observe 循环）
- POST /api/chat/stream      流式 Agent 聊天
- GET  /api/health           健康检查
"""

import json
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from app.models.schemas import (
    ResearchRequest,
    ResearchResponse,
    ClarifyReplyRequest,
    ClarifyResponse,
    TaskInfo,
    TaskStatus,
    HealthResponse,
    ErrorResponse,
    ChatRequest,
    ChatResponse,
    ToolCallDetail,
)
from app.services.task_manager import task_manager
from app.llm import create_provider
from app.tools import tool_registry, WebSearchTool, WebFetchTool, CalculatorTool
from app.agent.agent_loop import (
    ThinkActObserveLoop,
    AgentLoopEvent,
    AgentLoopPhase,
    AgentLoopConfig,
)
from app.memory.conversation import ConversationMemory
from app.utils.config import settings
from app.utils.logger import logger


# ============================================================
# 初始化全局 Agent 组件
# ============================================================

# 注册默认工具
if not tool_registry.list_tools():
    tool_registry.register(WebSearchTool())
    tool_registry.register(WebFetchTool())
    tool_registry.register(CalculatorTool())
    logger.info(f"已注册默认工具: {tool_registry.list_tools()}")

# 创建 LLM Provider（延迟初始化，首次调用时创建）
_llm_provider = None


def _get_llm_provider():
    """获取或初始化 LLM Provider"""
    global _llm_provider
    if _llm_provider is None:
        _llm_provider = create_provider(
            provider_type=settings.LLM_PROVIDER,
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL,
        )
        logger.info(
            f"LLM Provider 已初始化: type={_llm_provider.provider_type.value}, "
            f"model={_llm_provider.model}"
        )
    return _llm_provider


def _create_agent_loop(
    system_prompt: str = "",
    max_iterations: int | None = None,
    temperature: float | None = None,
    enable_tools: bool = True,
) -> ThinkActObserveLoop:
    """创建一个新的 Agent 循环实例"""
    config = AgentLoopConfig(
        max_iterations=max_iterations or settings.AGENT_MAX_ITERATIONS,
        temperature=temperature or settings.AGENT_TEMPERATURE,
        max_tokens=settings.AGENT_MAX_TOKENS,
        system_prompt=system_prompt,
    )
    provider = _get_llm_provider()
    memory = ConversationMemory()
    registry = tool_registry if enable_tools else None

    # 如果禁用工具，创建一个空注册表
    if not enable_tools:
        from app.tools.registry import ToolRegistry
        registry = ToolRegistry()

    return ThinkActObserveLoop(
        provider=provider,
        tool_registry=registry,
        memory=memory,
        config=config,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("=" * 60)
    logger.info("AI Deep Research Agent 服务启动")
    logger.info(f"模型: {settings.MODEL_NAME}")
    logger.info(f"地址: http://{settings.HOST}:{settings.PORT}")
    logger.info(f"API Key 已配置: {settings.is_configured}")
    logger.info("=" * 60)
    yield
    logger.info("AI Deep Research Agent 服务关闭")


# FastAPI 应用实例
app = FastAPI(
    title="AI Deep Research Agent",
    description=(
        "基于阿里云 Qwen-Deep-Research 模型的 AI 前沿深度调研 Agent 服务。"
        "支持自动多轮联网搜索、信息整合和结构化报告生成。"
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# 异常处理
# ============================================================

@app.exception_handler(ValueError)
async def value_error_handler(request, exc: ValueError):
    """处理参数验证错误"""
    return JSONResponse(
        status_code=400,
        content=ErrorResponse(
            error="Bad Request",
            message=str(exc),
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc: Exception):
    """处理通用异常"""
    logger.error(f"未处理的异常: {exc}")
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal Server Error",
            message="服务内部错误，请稍后重试",
        ).model_dump(),
    )


# ============================================================
# API 端点
# ============================================================

@app.get("/api/health", response_model=HealthResponse, tags=["系统"])
async def health_check():
    """
    健康检查接口

    返回服务运行状态和基本配置信息。
    """
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        model=settings.MODEL_NAME,
    )


@app.post(
    "/api/research",
    response_model=ResearchResponse,
    status_code=201,
    tags=["调研"],
    summary="提交调研任务",
    description=(
        "提交一个新的 AI 前沿课题调研任务。\n\n"
        "工作流程：\n"
        "1. 模型会先反问确认研究方向（status: awaiting_reply）\n"
        "2. 用户通过 /research/{task_id}/clarify 回复聚焦方向\n"
        "3. 模型执行多轮联网搜索和深度分析\n"
        "4. 生成结构化研究报告（status: completed）\n\n"
        "可通过 GET /research/{task_id} 查询任务状态和结果。"
    ),
)
async def create_research(request: ResearchRequest):
    """
    创建调研任务

    - **topic**: 调研课题（AI/科技领域）
    - **focus_areas**: 可选的重点关注领域
    - **max_search_rounds**: 最大搜索轮数（1-10，默认5）
    """
    if not settings.is_configured:
        raise HTTPException(
            status_code=503,
            detail=(
                "服务未配置 DashScope API Key 或华北2北京地域 WorkspaceId，"
                "请联系管理员"
            ),
        )

    try:
        task_id = task_manager.create_task(request)
        return ResearchResponse(
            task_id=task_id,
            status=TaskStatus.PENDING,
            message="任务已创建，Agent 正在分析课题...",
        )
    except Exception as e:
        logger.error(f"创建任务失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(
    "/api/research/{task_id}",
    response_model=TaskInfo,
    tags=["调研"],
    summary="查询任务状态",
    description="根据任务ID查询调研任务的当前状态、进度和结果。",
)
async def get_research_task(task_id: str):
    """
    查询调研任务

    - **task_id**: 创建任务时返回的任务ID
    """
    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    return task


@app.post(
    "/api/research/{task_id}/clarify",
    response_model=ClarifyResponse,
    tags=["调研"],
    summary="回复模型反问",
    description=(
        "在模型反问确认阶段，用户通过此接口回复聚焦方向。\n\n"
        "此接口仅在任务状态为 `awaiting_reply` 时可调用。\n"
        "提交回复后，Agent 将进入深度研究阶段。"
    ),
)
async def reply_clarification(task_id: str, request: ClarifyReplyRequest):
    """
    回复模型的反问

    - **task_id**: 任务ID
    - **reply**: 针对模型反问的聚焦方向回答
    """
    try:
        await task_manager.reply_clarification(task_id, request)
        return ClarifyResponse(
            task_id=task_id,
            status=TaskStatus.RESEARCHING,
            message="已收到聚焦方向，Agent 正在执行深度研究...",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get(
    "/api/research",
    response_model=list[TaskInfo],
    tags=["调研"],
    summary="列出最近任务",
    description="返回最近创建的调研任务列表（最多20条）。",
)
async def list_research_tasks(
    limit: int = Query(default=20, ge=1, le=50, description="返回数量上限"),
):
    """
    列出最近的任务

    - **limit**: 返回数量上限（1-50，默认20）
    """
    return task_manager.list_tasks(limit=limit)


# ============================================================
# Agent Chat 端点（Think→Act→Observe 循环）
# ============================================================

@app.post(
    "/api/chat",
    response_model=ChatResponse,
    tags=["Agent Chat"],
    summary="Agent 聊天（非流式）",
    description=(
        "通用的 AI Agent 聊天接口。Agent 会自动进行 Think→Act→Observe 决策循环，"
        "在需要时调用工具（网络搜索、网页抓取、计算器等），最终给出综合回复。\n\n"
        "与 /api/research 的区别：此接口使用显式的 Agent 循环 + 工具调用框架，"
        "不依赖特定模型的内部能力，可以接入任何 LLM。"
    ),
)
async def agent_chat(request: ChatRequest):
    """
    Agent 聊天（非流式）

    - **message**: 用户输入的消息或任务
    - **system_prompt**: 可选的自定义系统提示词
    - **max_iterations**: Agent 最大推理轮数
    - **enable_tools**: 是否启用工具调用
    """
    trace_id = str(uuid.uuid4())[:8]

    try:
        agent_loop = _create_agent_loop(
            system_prompt=request.system_prompt or "",
            max_iterations=request.max_iterations,
            temperature=request.temperature,
            enable_tools=request.enable_tools if request.enable_tools is not None else True,
        )

        final_message = ""
        tool_calls_made: list[ToolCallDetail] = []
        stats = {}

        async for event in agent_loop.run(request.message):
            if event.phase == AgentLoopPhase.RESPONDING:
                final_message = event.content_delta
            elif event.phase == AgentLoopPhase.ACTING and event.tool_call:
                tool_calls_made.append(ToolCallDetail(
                    tool_name=event.tool_call.get("name", "unknown"),
                    arguments=event.tool_call.get("arguments", {}),
                    success=True,
                ))
            elif event.phase == AgentLoopPhase.OBSERVING and event.tool_result:
                if tool_calls_made and not event.tool_result.success:
                    tool_calls_made[-1].success = False
                    tool_calls_made[-1].result = event.tool_result.error
                elif tool_calls_made:
                    result_data = event.tool_result.data
                    result_str = json.dumps(result_data, ensure_ascii=False)[:200] if result_data else ""
                    tool_calls_made[-1].result = result_str
            elif event.phase == AgentLoopPhase.DONE:
                stats = event.metadata
                if event.content_delta and not final_message:
                    final_message = event.content_delta
            elif event.phase == AgentLoopPhase.ERROR:
                final_message = event.message
                break

        return ChatResponse(
            trace_id=trace_id,
            message=final_message or "Agent 未生成回复",
            tool_calls=tool_calls_made,
            iterations=stats.get("iterations", agent_loop._iteration_count),
            tokens_used=stats.get("total_tokens_used", 0),
            elapsed_seconds=stats.get("elapsed_seconds", 0),
            estimated_cost=stats.get("estimated_cost", 0),
            status=stats.get("status", "completed"),
        )

    except Exception as e:
        logger.error(f"/api/chat 异常 [{trace_id}]: {e}")
        raise HTTPException(status_code=500, detail=f"Agent 执行失败: {str(e)}")


@app.post(
    "/api/chat/stream",
    tags=["Agent Chat"],
    summary="Agent 聊天（流式 SSE）",
    description=(
        "流式版本的 Agent 聊天接口，通过 Server-Sent Events 实时推送"
        "Agent 的思考过程、工具调用和最终回复。"
    ),
)
async def agent_chat_stream(request: ChatRequest):
    """
    Agent 聊天（流式 SSE）

    通过 text/event-stream 格式实时推送 Agent 执行过程中的各类事件。

    事件类型:
    - thinking: Agent 正在推理
    - acting: Agent 正在调用工具
    - observing: 工具执行结果
    - text: 流式文本输出
    - done: 执行完成
    - error: 执行出错
    """
    trace_id = str(uuid.uuid4())[:8]

    async def event_generator():
        try:
            agent_loop = _create_agent_loop(
                system_prompt=request.system_prompt or "",
                max_iterations=request.max_iterations,
                temperature=request.temperature,
                enable_tools=request.enable_tools if request.enable_tools is not None else True,
            )

            async for event in agent_loop.run_stream(request.message):
                event_data = {
                    "event_type": event.phase.value,
                    "message": event.message,
                    "content": event.content_delta,
                    "tool_name": event.tool_call.get("name") if event.tool_call else None,
                    "tool_result": (
                        {"success": event.tool_result.success, "data": str(event.tool_result.data)[:200]}
                        if event.tool_result else None
                    ),
                    "metadata": event.metadata if event.phase == AgentLoopPhase.DONE else None,
                    "trace_id": trace_id,
                }
                yield f"data: {json.dumps(event_data, ensure_ascii=False)}\n\n"

        except Exception as e:
            logger.error(f"/api/chat/stream 异常 [{trace_id}]: {e}")
            error_data = {
                "event_type": "error",
                "message": str(e),
                "trace_id": trace_id,
            }
            yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
