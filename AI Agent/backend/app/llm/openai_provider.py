"""
OpenAI-compatible LLM Provider
-------------------------------
封装 OpenAI Chat Completions API 及兼容接口。
支持 OpenAI、Azure OpenAI、DeepSeek、本地 vLLM 等所有 OpenAI 兼容服务。
"""

import json
from typing import Any, AsyncGenerator, Optional

from openai import AsyncOpenAI

from app.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    LLMStreamChunk,
    LLMToolCall,
    LLMProviderType,
)
from app.utils.logger import logger


class OpenAIProvider(BaseLLMProvider):
    """
    OpenAI 兼容提供者。

    支持:
    - OpenAI 官方: model="gpt-4o", base_url=""
    - Azure OpenAI: model="gpt-4o", base_url="https://xxx.openai.azure.com/"
    - DeepSeek: model="deepseek-chat", base_url="https://api.deepseek.com/v1"
    - 本地 vLLM/Ollama/TGI: model="...", base_url="http://localhost:8000/v1"
    """

    # 模型定价（元/1K tokens）— 参考值
    _PRICING: dict[str, tuple[float, float]] = {
        "gpt-4o": (0.0175, 0.07),
        "gpt-4o-mini": (0.001, 0.004),
        "gpt-4-turbo": (0.07, 0.21),
        "deepseek-chat": (0.001, 0.002),
        "deepseek-reasoner": (0.004, 0.012),
        "default": (0.001, 0.004),
    }

    def __init__(self, model: str = "gpt-4o-mini", api_key: str = "", base_url: str = "", **kwargs):
        super().__init__(model=model, api_key=api_key, base_url=base_url, **kwargs)
        client_kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url:
            client_kwargs["base_url"] = base_url
        self._client = AsyncOpenAI(**client_kwargs)

    @property
    def provider_type(self) -> LLMProviderType:
        if self.base_url:
            return LLMProviderType.OPENAI_COMPATIBLE
        return LLMProviderType.OPENAI

    def supports_tool_calling(self) -> bool:
        # DeepSeek 和大多数 OpenAI 兼容模型都支持
        return True

    def count_tokens(self, text: str) -> int:
        # 粗略估算
        return max(1, len(text) // 4)

    def get_cost_per_1k_tokens(self) -> tuple[float, float]:
        for key, price in self._PRICING.items():
            if key in self.model:
                return price
        return self._PRICING["default"]

    # ── 对话接口 ────────────────────────────────────────────

    async def chat(
        self,
        messages: list[LLMMessage],
        tools: Optional[list[dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> LLMResponse:
        openai_messages = self._convert_messages(messages)
        request_kwargs = self._build_request_kwargs(tools, temperature, max_tokens, **kwargs)

        response = await self._client.chat.completions.create(
            model=self.model,
            messages=openai_messages,
            **request_kwargs,
        )

        choice = response.choices[0]
        message = choice.message

        tool_calls = []
        if message.tool_calls:
            for tc in message.tool_calls:
                try:
                    args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    args = {}
                tool_calls.append(LLMToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments=args,
                ))

        usage = {}
        if response.usage:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

        return LLMResponse(
            content=message.content or "",
            model=response.model,
            finish_reason=choice.finish_reason or "stop",
            tool_calls=tool_calls,
            usage=usage,
            raw_response=response,
        )

    async def chat_stream(
        self,
        messages: list[LLMMessage],
        tools: Optional[list[dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        openai_messages = self._convert_messages(messages)
        request_kwargs = self._build_request_kwargs(tools, temperature, max_tokens, **kwargs)
        request_kwargs["stream"] = True

        stream = await self._client.chat.completions.create(
            model=self.model,
            messages=openai_messages,
            **request_kwargs,
        )

        async for chunk in stream:
            if not chunk.choices:
                continue
            choice = chunk.choices[0]

            finish = choice.finish_reason

            usage = None
            if hasattr(chunk, "usage") and chunk.usage:
                usage = {
                    "prompt_tokens": chunk.usage.prompt_tokens or 0,
                    "completion_tokens": chunk.usage.completion_tokens or 0,
                    "total_tokens": chunk.usage.total_tokens or 0,
                }

            if choice.delta:
                delta = choice.delta
                content = delta.content or ""
                tool_delta = None
                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        tool_delta = {
                            "index": tc.index,
                            "id": tc.id or "",
                            "function": {
                                "name": tc.function.name or "" if tc.function else "",
                                "arguments": tc.function.arguments or "" if tc.function else "",
                            },
                        }
                        break  # 单次只有一个

                yield LLMStreamChunk(
                    content_delta=content,
                    finish_reason=finish,
                    tool_call_delta=tool_delta,
                    usage=usage,
                    raw_chunk=chunk,
                )
            elif finish:
                yield LLMStreamChunk(
                    finish_reason=finish,
                    usage=usage,
                    raw_chunk=chunk,
                )

    # ── 内部辅助 ────────────────────────────────────────────

    def _build_request_kwargs(
        self,
        tools: Optional[list[dict]],
        temperature: float,
        max_tokens: int,
        **kwargs,
    ) -> dict[str, Any]:
        """构建 API 请求参数"""
        request_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            request_kwargs["tools"] = tools
            request_kwargs["tool_choice"] = "auto"
        # 合并额外参数
        allowed_extra = {"top_p", "frequency_penalty", "presence_penalty", "stop", "seed"}
        for key in allowed_extra:
            if key in kwargs:
                request_kwargs[key] = kwargs[key]
        return request_kwargs

    @staticmethod
    def _convert_messages(messages: list[LLMMessage]) -> list[dict[str, Any]]:
        """将 LLMMessage 转换为 OpenAI API 格式"""
        result = []
        for msg in messages:
            item: dict[str, Any] = {"role": msg.role, "content": msg.content}
            if msg.tool_calls:
                item["tool_calls"] = msg.tool_calls
            if msg.tool_call_id:
                item["tool_call_id"] = msg.tool_call_id
            if msg.name:
                item["name"] = msg.name
            result.append(item)
        return result
