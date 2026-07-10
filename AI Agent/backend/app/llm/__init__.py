"""
LLM Provider 模块
-----------------
大模型提供者抽象层。
通过统一的 BaseLLMProvider 接口屏蔽不同模型 API 的差异。
"""

from app.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    LLMStreamChunk,
    LLMToolCall,
    LLMProviderType,
)
from app.llm.dashscope_provider import DashScopeProvider
from app.llm.openai_provider import OpenAIProvider
from app.utils.logger import logger


def create_provider(
    provider_type: str = "dashscope",
    model: str = "",
    api_key: str = "",
    base_url: str = "",
    **kwargs,
) -> BaseLLMProvider:
    """
    LLM Provider 工厂函数。

    根据 provider_type 创建对应的提供者实例。

    示例:
        # DashScope (阿里云)
        provider = create_provider("dashscope", model="qwen-plus", api_key="sk-...")

        # OpenAI
        provider = create_provider("openai", model="gpt-4o", api_key="sk-...")

        # DeepSeek (OpenAI-compatible)
        provider = create_provider(
            "openai_compatible", model="deepseek-chat",
            api_key="sk-...", base_url="https://api.deepseek.com/v1"
        )
    """
    provider_type_lower = provider_type.lower()

    if provider_type_lower in ("dashscope", "dash", "qwen"):
        return DashScopeProvider(
            model=model or "qwen-plus",
            api_key=api_key,
            base_url=base_url,
            **kwargs,
        )

    if provider_type_lower in ("openai", "openai_compatible", "openai-compatible"):
        return OpenAIProvider(
            model=model or "gpt-4o-mini",
            api_key=api_key,
            base_url=base_url,
            **kwargs,
        )

    raise ValueError(
        f"不支持的 Provider 类型: '{provider_type}'。"
        f"可用类型: dashscope, openai, openai_compatible"
    )


__all__ = [
    "BaseLLMProvider",
    "LLMMessage",
    "LLMResponse",
    "LLMStreamChunk",
    "LLMToolCall",
    "LLMProviderType",
    "DashScopeProvider",
    "OpenAIProvider",
    "create_provider",
]
