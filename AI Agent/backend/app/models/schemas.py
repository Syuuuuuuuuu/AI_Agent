"""
Pydantic 请求/响应模型
----------------------
定义所有 API 接口的输入输出数据结构。
"""

from enum import Enum
from typing import Optional, Any
from pydantic import BaseModel, Field


# ============================================================
# 枚举类型
# ============================================================

class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"              # 等待处理
    CLARIFYING = "clarifying"        # 正在反问确认（Step 1）
    AWAITING_REPLY = "awaiting_reply"  # 等待用户回复聚焦方向
    RESEARCHING = "researching"      # 正在深度研究（Step 2）
    COMPLETED = "completed"          # 研究完成
    FAILED = "failed"                # 研究失败


class ProgressPhase(str, Enum):
    """研究进度阶段枚举"""
    PLANNING = "planning"             # 研究规划阶段
    SEARCHING = "searching"           # 联网搜索阶段
    ANALYZING = "analyzing"           # 信息分析阶段
    GENERATING = "generating"         # 报告生成阶段
    COMPLETED = "completed"           # 全部完成


# ============================================================
# 请求模型
# ============================================================

class ResearchRequest(BaseModel):
    """调研任务请求"""
    topic: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="调研课题（AI/科技领域的前沿话题）",
        examples=["人工智能在2026年的前沿进展"]
    )
    focus_areas: Optional[list[str]] = Field(
        default=None,
        max_length=5,
        description="可选的重点关注领域列表",
        examples=[["LLM", "多模态", "AI Agent"]]
    )
    max_search_rounds: Optional[int] = Field(
        default=5,
        ge=1,
        le=10,
        description="最大搜索轮数（1-10）"
    )


class ClarifyReplyRequest(BaseModel):
    """用户对模型反问的回复"""
    reply: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="针对模型反问的聚焦回答",
        examples=["我希望重点关注LLM和多模态领域的最新进展"]
    )


# ============================================================
# 响应模型
# ============================================================

class ClarificationInfo(BaseModel):
    """模型反问信息"""
    question: str = Field(..., description="模型的反问内容")
    suggestions: list[str] = Field(
        default_factory=list,
        description="建议的聚焦方向列表"
    )


class Citation(BaseModel):
    """引用来源"""
    index: int = Field(..., description="引用编号")
    title: str = Field("", description="来源标题")
    url: str = Field("", description="来源URL")
    snippet: str = Field("", description="来源摘要")


class ResearchProgress(BaseModel):
    """研究进度信息"""
    phase: ProgressPhase = Field(..., description="当前阶段")
    message: str = Field("", description="进度描述")
    detail: Optional[dict[str, Any]] = Field(default=None, description="阶段详情")


class ResearchResult(BaseModel):
    """研究成果"""
    task_id: str = Field(..., description="任务唯一标识")
    topic: str = Field(..., description="调研课题")
    report: str = Field(..., description="结构化调研报告（Markdown格式）")
    citations: list[Citation] = Field(
        default_factory=list,
        description="引用来源列表"
    )
    search_rounds: int = Field(default=0, description="实际执行的搜索轮数")
    created_at: str = Field("", description="任务创建时间（ISO格式）")
    completed_at: Optional[str] = Field(default=None, description="任务完成时间")


class TaskInfo(BaseModel):
    """任务基本信息"""
    task_id: str = Field(..., description="任务ID")
    topic: str = Field(..., description="调研课题")
    status: TaskStatus = Field(..., description="任务状态")
    progress: Optional[ResearchProgress] = Field(default=None, description="当前进度")
    clarification: Optional[ClarificationInfo] = Field(
        default=None,
        description="反问信息（仅在awaiting_reply状态）"
    )
    result: Optional[ResearchResult] = Field(default=None, description="研究结果")
    error_message: Optional[str] = Field(default=None, description="错误信息（仅在failed状态）")
    created_at: str = Field("", description="创建时间")
    updated_at: str = Field("", description="最后更新时间")


class ResearchResponse(BaseModel):
    """创建调研任务的响应"""
    task_id: str = Field(..., description="任务ID")
    status: TaskStatus = Field(..., description="当前状态")
    message: str = Field(..., description="状态描述消息")


class ClarifyResponse(BaseModel):
    """回复反问后的响应"""
    task_id: str = Field(..., description="任务ID")
    status: TaskStatus = Field(..., description="新状态")
    message: str = Field(..., description="状态描述")


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = Field(default="healthy", description="服务状态")
    version: str = Field(default="0.1.0", description="服务版本")
    model: str = Field(default="qwen-deep-research", description="使用的模型")


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str = Field(..., description="错误类型")
    message: str = Field(..., description="错误详情")
    task_id: Optional[str] = Field(default=None, description="相关任务ID")


# ============================================================
# Agent Chat 模型（新 Agent Loop 使用）
# ============================================================

class ChatRequest(BaseModel):
    """Agent 聊天请求"""
    message: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="用户输入的消息/任务",
        examples=["帮我搜索最新的 Python 3.13 新特性"]
    )
    system_prompt: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="自定义系统提示词（覆盖默认）",
    )
    max_iterations: Optional[int] = Field(
        default=None,
        ge=1,
        le=50,
        description="Agent 最大推理轮数（1-50）"
    )
    temperature: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=2.0,
        description="LLM 温度参数"
    )
    enable_tools: Optional[bool] = Field(
        default=True,
        description="是否启用工具调用（web_search, web_fetch, calculator）"
    )


class ToolCallDetail(BaseModel):
    """工具调用详情"""
    tool_name: str = Field(..., description="工具名称")
    arguments: dict = Field(default_factory=dict, description="调用参数")
    success: bool = Field(..., description="是否成功")
    result: Optional[str] = Field(default=None, description="工具返回结果摘要")


class ChatResponse(BaseModel):
    """Agent 聊天响应"""
    trace_id: str = Field(..., description="执行追踪 ID")
    message: str = Field(..., description="Agent 的最终回复")
    tool_calls: list[ToolCallDetail] = Field(
        default_factory=list,
        description="执行过程中调用的工具列表"
    )
    iterations: int = Field(default=0, description="实际执行的推理轮数")
    tokens_used: int = Field(default=0, description="消耗的 token 总数")
    elapsed_seconds: float = Field(default=0.0, description="执行耗时（秒）")
    estimated_cost: float = Field(default=0.0, description="预估费用（元）")
    status: str = Field(default="completed", description="执行状态")


class ChatStreamEvent(BaseModel):
    """Agent 聊天流式事件"""
    event_type: str = Field(..., description="事件类型: thinking/acting/observing/text/done/error")
    message: str = Field(default="", description="事件描述")
    content: str = Field(default="", description="文本内容（text 事件）")
    tool_name: Optional[str] = Field(default=None, description="工具名称（acting 事件）")
    metadata: Optional[dict] = Field(default=None, description="附加元数据")
