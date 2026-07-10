"""
LLM Provider 抽象基类
---------------------
定义大模型提供者的统一接口。
支持流式/非流式调用，以及 OpenAI function-calling 格式的工具调用。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncGenerator, Optional


class LLMProviderType(str, Enum):
    """支持的 LLM 提供者类型"""
    DASHSCOPE = "dashscope"
    OPENAI = "openai"
    OPENAI_COMPATIBLE = "openai_compatible"  # 兼容 OpenAI API 的第三方


@dataclass
class LLMMessage:
    """统一的对话消息格式"""
    role: str  # "system", "user", "assistant", "tool"
    content: str
    name: Optional[str] = None  # tool name (role="tool" 时)
    tool_call_id: Optional[str] = None  # tool call id (role="tool" 时)
    tool_calls: Optional[list[dict]] = None  # assistant 的工具调用


@dataclass
class LLMToolCall:
    """工具调用请求（从 LLM 响应中解析）"""
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    """非流式 LLM 响应"""
    content: str
    model: str = ""
    finish_reason: str = "stop"  # stop, length, tool_calls
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)  # {"prompt_tokens": N, "completion_tokens": M, "total_tokens": T}
    raw_response: Any = None


@dataclass
class LLMStreamChunk:
    """流式响应的单个 chunk"""
    content_delta: str = ""
    finish_reason: Optional[str] = None
    tool_call_delta: Optional[dict] = None
    usage: Optional[dict[str, int]] = None
    raw_chunk: Any = None


class BaseLLMProvider(ABC):
    """
    LLM 提供者抽象基类。

    封装不同模型 API 的差异，对外暴露统一接口。
    子类只需实现底层的 API 调用逻辑。
    """

    def __init__(self, model: str, api_key: str, base_url: str = "", **kwargs):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.extra_config = kwargs

    @property
    @abstractmethod
    def provider_type(self) -> LLMProviderType:
        """返回提供者类型"""
        ...

    @abstractmethod
    async def chat(
        self,
        messages: list[LLMMessage],
        tools: Optional[list[dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> LLMResponse:
        """
        非流式对话调用。
        返回完整的 LLMResponse。
        """
        ...

    @abstractmethod
    async def chat_stream(
        self,
        messages: list[LLMMessage],
        tools: Optional[list[dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        """
        流式对话调用。
        逐个 yield LLMStreamChunk。
        """
        ...

    @abstractmethod
    def supports_tool_calling(self) -> bool:
        """当前模型是否支持原生 function-calling"""
        ...

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """估算文本的 token 数量"""
        ...

    @abstractmethod
    def get_cost_per_1k_tokens(self) -> tuple[float, float]:
        """
        返回 (input_cost_per_1k, output_cost_per_1k)
        单位：人民币元
        """
        ...

    def calculate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """计算一次调用的费用"""
        input_cost, output_cost = self.get_cost_per_1k_tokens()
        return (prompt_tokens / 1000 * input_cost) + (completion_tokens / 1000 * output_cost)
