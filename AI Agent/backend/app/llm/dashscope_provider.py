"""
DashScope LLM Provider
----------------------
封装阿里云 DashScope API（包括 qwen-deep-research 及其他 Qwen 模型）。
支持流式和非流式调用，以及原生 function-calling（仅 qwen-plus/qwen-max 等模型）。
"""

import asyncio
import json
import re
from typing import Any, AsyncGenerator, Optional

import dashscope
from dashscope.common.error import DashScopeException
from http import HTTPStatus

from app.llm.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMResponse,
    LLMStreamChunk,
    LLMToolCall,
    LLMProviderType,
)
from app.utils.logger import logger


class DashScopeProvider(BaseLLMProvider):
    """
    阿里云 DashScope 提供者。

    支持模型:
    - qwen-deep-research: 深度研究模型（内置联网搜索，仅支持流式）
    - qwen-max / qwen-plus / qwen-turbo: 通用对话模型（支持 function-calling）
    """

    # 模型定价（元/1K tokens）
    _PRICING: dict[str, tuple[float, float]] = {
        "qwen-deep-research": (0.004, 0.012),
        "qwen-max": (0.02, 0.06),
        "qwen-plus": (0.002, 0.006),
        "qwen-turbo": (0.0008, 0.002),
        "default": (0.004, 0.012),
    }

    # 是否支持 function-calling
    _FUNCTION_CALLING_MODELS = {"qwen-max", "qwen-plus", "qwen-turbo"}

    def __init__(self, model: str = "qwen-plus", api_key: str = "", base_url: str = "", **kwargs):
        super().__init__(model=model, api_key=api_key, base_url=base_url, **kwargs)
        if base_url:
            dashscope.base_http_api_url = base_url

    @property
    def provider_type(self) -> LLMProviderType:
        return LLMProviderType.DASHSCOPE

    def supports_tool_calling(self) -> bool:
        base_model = self.model.split("-")[0] if "-" in self.model else self.model
        for fc_model in self._FUNCTION_CALLING_MODELS:
            if fc_model in self.model:
                return True
        return False

    def count_tokens(self, text: str) -> int:
        # 粗略估算：中文 ~1.5 chars/token, 英文 ~4 chars/token
        chinese_chars = len(re.findall(r"[一-鿿]", text))
        other_chars = len(text) - chinese_chars
        return int(chinese_chars / 1.5 + other_chars / 4)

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
        """
        非流式调用（通过聚合流式实现，因为 DashScope 主要使用流式 API）。
        """
        full_content = ""
        tool_calls_raw: list[dict] = []
        usage: dict[str, int] = {}

        async for chunk in self.chat_stream(
            messages=messages,
            tools=tools,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        ):
            full_content += chunk.content_delta
            if chunk.tool_call_delta:
                tool_calls_raw.append(chunk.tool_call_delta)
            if chunk.usage:
                usage = chunk.usage

        tool_calls = self._parse_tool_calls_from_deltas(tool_calls_raw) if tool_calls_raw else []

        return LLMResponse(
            content=full_content,
            model=self.model,
            finish_reason="tool_calls" if tool_calls else "stop",
            tool_calls=tool_calls,
            usage=usage,
        )

    async def chat_stream(
        self,
        messages: list[LLMMessage],
        tools: Optional[list[dict]] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        """
        流式调用 DashScope Generation API。
        """
        dashscope_messages = self._convert_messages(messages)

        # 如果有工具定义且模型支持，添加到请求
        extra_params: dict[str, Any] = {}
        if tools and self.supports_tool_calling():
            extra_params["tools"] = tools
            extra_params["tool_choice"] = "auto"

        try:
            loop = asyncio.get_event_loop()
            response_generator = await loop.run_in_executor(
                None,
                lambda: dashscope.Generation.call(
                    api_key=self.api_key,
                    model=self.model,
                    messages=dashscope_messages,
                    stream=True,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    result_format="message",
                    **extra_params,
                ),
            )

            for chunk in response_generator:
                if chunk.status_code == HTTPStatus.OK:
                    text = self._extract_content(chunk)
                    if text:
                        yield LLMStreamChunk(content_delta=text, raw_chunk=chunk)
                else:
                    err_msg = (
                        f"DashScope API 错误: status={chunk.status_code}, "
                        f"msg={getattr(chunk, 'message', 'unknown')}"
                    )
                    logger.error(err_msg)
                    raise RuntimeError(err_msg)

        except DashScopeException as e:
            logger.error(f"DashScope 调用异常: {e}")
            raise

    # ── 内部辅助 ────────────────────────────────────────────

    @staticmethod
    def _convert_messages(messages: list[LLMMessage]) -> list[dict[str, Any]]:
        """将 LLMMessage 转换为 DashScope API 格式"""
        result = []
        for msg in messages:
            item: dict[str, Any] = {"role": msg.role}
            content: Any = msg.content

            # DashScope 支持 content 为 string 或 list
            if msg.tool_calls:
                item["tool_calls"] = msg.tool_calls
            if msg.tool_call_id:
                item["tool_call_id"] = msg.tool_call_id
            if msg.name:
                item["name"] = msg.name

            item["content"] = content
            result.append(item)
        return result

    @staticmethod
    def _extract_content(chunk) -> str:
        """从 DashScope Generation 响应 chunk 中提取文本增量"""
        if not hasattr(chunk, "output") or not chunk.output:
            return ""

        output = chunk.output
        # 尝试获取 choices[0].message.content
        if hasattr(output, "choices") and output.choices:
            choice = output.choices[0]
            if hasattr(choice, "message") and choice.message:
                msg = choice.message
                if isinstance(msg, dict):
                    return msg.get("content", "") or ""
                return getattr(msg, "content", "") or ""
            if hasattr(choice, "delta") and choice.delta:
                delta = choice.delta
                if isinstance(delta, dict):
                    return delta.get("content", "") or ""
                return getattr(delta, "content", "") or ""

        # 尝试直接获取 content
        if isinstance(output, dict):
            text = output.get("text", "")
            if not text:
                message = output.get("message") or {}
                if isinstance(message, dict):
                    text = message.get("content", "") or ""
            return text or ""

        if hasattr(output, "text") and output.text:
            return output.text

        if hasattr(output, "message") and output.message:
            message = output.message
            if isinstance(message, dict):
                return message.get("content", "") or ""
            return getattr(message, "content", "") or ""

        return ""

    @staticmethod
    def _parse_tool_calls_from_deltas(deltas: list[dict]) -> list[LLMToolCall]:
        """从增量 tool_call 数据中解析完整的工具调用列表"""
        # 简化实现：按 index 合并
        calls_by_index: dict[int, dict] = {}
        for d in deltas:
            idx = d.get("index", 0)
            if idx not in calls_by_index:
                calls_by_index[idx] = {
                    "id": d.get("id", ""),
                    "name": "",
                    "arguments": "",
                }
            entry = calls_by_index[idx]
            if d.get("id"):
                entry["id"] = d["id"]
            if d.get("function", {}).get("name"):
                entry["name"] += d["function"]["name"]
            if d.get("function", {}).get("arguments"):
                entry["arguments"] += d["function"]["arguments"]

        result = []
        for entry in calls_by_index.values():
            try:
                arguments = json.loads(entry["arguments"]) if entry["arguments"] else {}
            except json.JSONDecodeError:
                arguments = {}
            result.append(LLMToolCall(
                id=entry["id"] or f"call_{len(result)}",
                name=entry["name"],
                arguments=arguments,
            ))
        return result
