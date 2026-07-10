"""
Agent Loop — Think → Act → Observe 决策循环
----------------------------------------------
现代 AI Agent 的核心执行引擎。

工作流程:
    用户输入
      ↓
    ┌─ Think ──────────────────────────┐
    │   LLM 推理：分析任务，决定下一步动作  │
    └──────────┬───────────────────────┘
               ↓
       需要调用工具？
       /          \
     是            否
      ↓             ↓
    ┌─ Act ─┐    直接回复用户
    │ 执行工具 │       ↓
    └───┬───┘      [结束]
        ↓
    ┌─ Observe ─┐
    │ 处理工具结果 │
    └─────┬─────┘
          ↓
    回到 Think（携带工具结果继续推理）

特性:
- 支持原生 function-calling（OpenAI/Qwen-Max 等）
- 支持 prompt-based 工具调用（qwen-deep-research 等）
- 最大迭代次数保护
- 流式进度事件
- 完整的执行追踪
"""

import json
import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncGenerator, Optional

from app.llm.base import BaseLLMProvider, LLMMessage, LLMResponse
from app.tools.base import ToolResult
from app.tools.registry import ToolRegistry
from app.memory.conversation import ConversationMemory
from app.utils.logger import logger


# ============================================================
# 枚举和数据类
# ============================================================

class AgentLoopPhase(str, Enum):
    """Agent 循环阶段"""
    THINKING = "thinking"      # 正在推理
    ACTING = "acting"          # 正在执行工具
    OBSERVING = "observing"    # 正在处理工具结果
    RESPONDING = "responding"  # 正在生成最终回复
    DONE = "done"              # 循环结束
    ERROR = "error"            # 出错


@dataclass
class AgentLoopEvent:
    """Agent 循环产生的事件"""
    phase: AgentLoopPhase
    message: str = ""
    content_delta: str = ""          # 流式文本增量（THINKING/RESPONDING 阶段）
    tool_call: Optional[dict] = None  # 工具调用信息（ACTING 阶段）
    tool_result: Optional[ToolResult] = None  # 工具结果（OBSERVING 阶段）
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentLoopConfig:
    """Agent 循环配置"""
    max_iterations: int = 10           # 最大迭代次数（防止无限循环）
    max_tool_calls_per_turn: int = 3   # 每轮最大工具调用数
    temperature: float = 0.7
    max_tokens: int = 4096
    system_prompt: str = ""            # 自定义系统提示词


DEFAULT_SYSTEM_PROMPT = """你是一个智能 AI Agent，能够通过调用工具来完成用户的任务。

## 核心原则
1. 仔细分析用户需求，将复杂任务分解为可执行的步骤
2. 优先使用工具获取最新、最准确的信息
3. 每次工具调用后，分析结果并决定下一步
4. 最终给出清晰、结构化、有根据的回答
5. 引用来源时标注具体出处

## 工具调用格式
当需要调用工具时，严格遵守以下 JSON 格式（放在代码块中）:

```json
{"tool_call": {"name": "工具名", "arguments": {"参数名": "参数值"}}}
```

如果需要调用多个工具，输出多个独立的 JSON 块。

## 回复风格
- 使用中文回答
- 结构化呈现信息（使用标题、列表）
- 引用来源时使用 [来源: N] 格式
- 如果无法获取某些信息，诚实说明"""


# ============================================================
# Agent Loop
# ============================================================

class ThinkActObserveLoop:
    """
    Think → Act → Observe Agent 决策循环。

    使用示例:
        loop = ThinkActObserveLoop(
            provider=llm_provider,
            tool_registry=tool_registry,
            memory=memory,
        )
        async for event in loop.run("帮我搜索最新的 AI 新闻"):
            print(event.phase, event.message)
    """

    # 从 LLM 响应中提取 JSON 工具调用的正则
    _TOOL_CALL_PATTERN = re.compile(
        r'\{"tool_call"\s*:\s*\{(?:[^{}]|\{[^{}]*\})*\}\}',
        re.DOTALL,
    )

    def __init__(
        self,
        provider: BaseLLMProvider,
        tool_registry: ToolRegistry,
        memory: Optional[ConversationMemory] = None,
        config: Optional[AgentLoopConfig] = None,
    ):
        self._provider = provider
        self._registry = tool_registry
        self._memory = memory if memory is not None else ConversationMemory()
        self._config = config if config is not None else AgentLoopConfig()

        # 执行追踪
        self._iteration_count: int = 0
        self._tool_calls_made: list[dict] = []
        self._total_tokens_used: int = 0
        self._start_time: float = 0

        # 设置 prompt
        sys_prompt = self._config.system_prompt or DEFAULT_SYSTEM_PROMPT
        if tool_registry.list_tools():
            tools_desc = tool_registry.get_tools_prompt()
            sys_prompt = f"{sys_prompt}\n\n{tools_desc}"
        self._memory.set_system(sys_prompt)

    # ── 主循环 ──────────────────────────────────────────────

    async def run(
        self,
        user_input: str,
    ) -> AsyncGenerator[AgentLoopEvent, None]:
        """
        执行 Agent 决策循环。

        参数:
            user_input: 用户输入

        Yields:
            AgentLoopEvent: 循环中的各类事件
        """
        self._iteration_count = 0
        self._tool_calls_made = []
        self._total_tokens_used = 0
        self._start_time = time.monotonic()

        # 添加用户消息到记忆
        self._memory.add_user(user_input)

        logger.info(f"Agent Loop 启动: '{user_input[:80]}...'")

        try:
            # 主循环
            for iteration in range(1, self._config.max_iterations + 1):
                self._iteration_count = iteration
                logger.debug(f"--- 迭代 {iteration}/{self._config.max_iterations} ---")

                # ── THINK：调用 LLM 推理 ──
                yield AgentLoopEvent(
                    phase=AgentLoopPhase.THINKING,
                    message=f"正在思考... (第 {iteration} 轮推理)",
                )

                response = await self._think()

                self._total_tokens_used += response.usage.get("total_tokens", 0)

                # 检查是否有工具调用
                tool_calls = await self._extract_tool_calls(response)

                if tool_calls:
                    # ── ACT：执行工具 ──
                    for tc in tool_calls[: self._config.max_tool_calls_per_turn]:
                        tool_name = tc.get("name", "")
                        arguments = tc.get("arguments", {})

                        yield AgentLoopEvent(
                            phase=AgentLoopPhase.ACTING,
                            message=f"调用工具: {tool_name}",
                            tool_call={"name": tool_name, "arguments": arguments},
                        )

                        result = await self._act(tool_name, arguments)
                        self._tool_calls_made.append({
                            "iteration": iteration,
                            "tool": tool_name,
                            "arguments": arguments,
                            "success": result.success,
                        })

                        # ── OBSERVE：记录结果 ──
                        yield AgentLoopEvent(
                            phase=AgentLoopPhase.OBSERVING,
                            message=f"工具 {tool_name} 返回: {'成功' if result.success else '失败'}",
                            tool_result=result,
                        )

                        # 将工具结果添加到记忆
                        result_text = json.dumps(result.data, ensure_ascii=False) if result.success else f"错误: {result.error}"
                        self._memory.add_tool_result(
                            tool_call_id=f"call_{iteration}_{tool_name}",
                            tool_name=tool_name,
                            content=result_text[:2000],
                        )
                else:
                    # ── RESPOND：没有工具调用，直接回复 ──
                    content = response.content

                    yield AgentLoopEvent(
                        phase=AgentLoopPhase.RESPONDING,
                        message="正在生成回复...",
                        content_delta=content,
                    )

                    # 将助手回复添加到记忆
                    self._memory.add_assistant(content)

                    yield AgentLoopEvent(
                        phase=AgentLoopPhase.DONE,
                        message=f"完成: {self._iteration_count} 轮推理, "
                                 f"{len(self._tool_calls_made)} 次工具调用, "
                                 f"耗时 {time.monotonic() - self._start_time:.1f}s",
                        metadata=self.get_stats(),
                    )
                    return

            # 达到最大迭代次数
            logger.warning(f"Agent Loop 达到最大迭代次数 {self._config.max_iterations}")
            final = await self._force_final_response()

            yield AgentLoopEvent(
                phase=AgentLoopPhase.DONE,
                message=f"完成（达到最大迭代次数）: {final[:100]}...",
                content_delta=final,
                metadata=self.get_stats(),
            )
            self._memory.add_assistant(final)

        except Exception as e:
            logger.error(f"Agent Loop 异常: {e}")
            yield AgentLoopEvent(
                phase=AgentLoopPhase.ERROR,
                message=f"执行出错: {str(e)}",
                metadata=self.get_stats(),
            )

    # ── 循环阶段方法 ────────────────────────────────────────

    async def _think(self) -> LLMResponse:
        """Think 阶段：调用 LLM 进行推理"""
        messages = self._memory.get_messages()
        tools = None
        if self._provider.supports_tool_calling():
            tools = self._registry.get_openai_functions()

        return await self._provider.chat(
            messages=messages,
            tools=tools,
            temperature=self._config.temperature,
            max_tokens=self._config.max_tokens,
        )

    async def _act(self, tool_name: str, arguments: dict) -> ToolResult:
        """Act 阶段：执行工具调用"""
        tool = self._registry.get(tool_name)
        if not tool:
            return ToolResult(success=False, error=f"未知工具: {tool_name}")

        try:
            return await tool.execute(**arguments)
        except Exception as e:
            logger.error(f"工具 {tool_name} 执行异常: {e}")
            return ToolResult(success=False, error=str(e))

    async def _extract_tool_calls(self, response: LLMResponse) -> list[dict]:
        """
        从 LLM 响应中提取工具调用。

        优先使用 response.tool_calls（原生 function-calling）。
        否则从文本内容中正则匹配 JSON 格式的工具调用。
        """
        # 方式 1：原生 function-calling
        if response.tool_calls:
            return [
                {"name": tc.name, "arguments": tc.arguments}
                for tc in response.tool_calls
            ]

        # 方式 2：从文本中提取
        content = response.content
        tool_calls = []
        for match in self._TOOL_CALL_PATTERN.finditer(content):
            try:
                parsed = json.loads(match.group())
                tc = parsed.get("tool_call", {})
                if tc.get("name") and self._registry.get(tc["name"]):
                    tool_calls.append({
                        "name": tc["name"],
                        "arguments": tc.get("arguments", {}),
                    })
            except json.JSONDecodeError:
                continue

        return tool_calls

    async def _force_final_response(self) -> str:
        """
        达到最大迭代次数后，强制生成最终回复。
        将已有的工具结果和对话历史总结后返回。
        """
        m = self._memory
        m.add_user(
            "你已经达到了最大执行轮数，请基于已有的信息和工具调用结果，"
            "给我一个最终的回答。不要继续调用工具。"
        )
        messages = m.get_messages()
        response = await self._provider.chat(
            messages=messages,
            temperature=0.5,
            max_tokens=self._config.max_tokens,
        )
        return response.content

    # ── 流式运行 ────────────────────────────────────────────

    async def run_stream(
        self,
        user_input: str,
    ) -> AsyncGenerator[AgentLoopEvent, None]:
        """
        流式执行 Agent 循环。

        与 run() 类似，但在 THINKING 和 RESPONDING 阶段
        以流式方式输出 content_delta。
        """
        self._iteration_count = 0
        self._tool_calls_made = []
        self._total_tokens_used = 0
        self._start_time = time.monotonic()

        self._memory.add_user(user_input)
        logger.info(f"Agent Loop (stream) 启动: '{user_input[:80]}...'")

        try:
            for iteration in range(1, self._config.max_iterations + 1):
                self._iteration_count = iteration

                yield AgentLoopEvent(
                    phase=AgentLoopPhase.THINKING,
                    message=f"正在思考... (第 {iteration} 轮推理)",
                )

                # 流式调用 LLM
                messages = self._memory.get_messages()
                tools = None
                if self._provider.supports_tool_calling():
                    tools = self._registry.get_openai_functions()

                full_content = ""
                async for chunk in self._provider.chat_stream(
                    messages=messages,
                    tools=tools,
                    temperature=self._config.temperature,
                    max_tokens=self._config.max_tokens,
                ):
                    full_content += chunk.content_delta
                    if chunk.usage:
                        self._total_tokens_used += chunk.usage.get("total_tokens", 0)
                    yield AgentLoopEvent(
                        phase=AgentLoopPhase.THINKING,
                        content_delta=chunk.content_delta,
                    )

                # 检查工具调用
                temp_response = LLMResponse(content=full_content)
                tool_calls = await self._extract_tool_calls(temp_response)

                if tool_calls:
                    for tc in tool_calls[: self._config.max_tool_calls_per_turn]:
                        yield AgentLoopEvent(
                            phase=AgentLoopPhase.ACTING,
                            message=f"调用工具: {tc.get('name')}",
                            tool_call=tc,
                        )
                        result = await self._act(tc["name"], tc.get("arguments", {}))
                        self._tool_calls_made.append({
                            "iteration": iteration,
                            "tool": tc["name"],
                            "arguments": tc.get("arguments", {}),
                            "success": result.success,
                        })
                        yield AgentLoopEvent(
                            phase=AgentLoopPhase.OBSERVING,
                            message=f"工具结果 ({tc['name']}): {'成功' if result.success else '失败'}",
                            tool_result=result,
                        )
                        result_text = json.dumps(result.data, ensure_ascii=False) if result.success else f"错误: {result.error}"
                        self._memory.add_tool_result(
                            tool_call_id=f"call_{iteration}_{tc['name']}",
                            tool_name=tc["name"],
                            content=result_text[:2000],
                        )
                else:
                    self._memory.add_assistant(full_content)
                    yield AgentLoopEvent(
                        phase=AgentLoopPhase.DONE,
                        message=f"完成: {self._iteration_count} 轮推理, "
                                 f"{len(self._tool_calls_made)} 次工具调用",
                        metadata=self.get_stats(),
                    )
                    return

            # 达到最大迭代次数
            final = await self._force_final_response()
            yield AgentLoopEvent(
                phase=AgentLoopPhase.DONE,
                message=f"完成（达到最大迭代次数）",
                content_delta=final,
                metadata=self.get_stats(),
            )
            self._memory.add_assistant(final)

        except Exception as e:
            logger.error(f"Agent Loop (stream) 异常: {e}")
            yield AgentLoopEvent(
                phase=AgentLoopPhase.ERROR,
                message=f"执行出错: {str(e)}",
                metadata=self.get_stats(),
            )

    # ── 统计 ────────────────────────────────────────────────

    def get_stats(self) -> dict[str, Any]:
        """获取循环的执行统计"""
        return {
            "iterations": self._iteration_count,
            "tool_calls_made": len(self._tool_calls_made),
            "tool_calls_detail": self._tool_calls_made,
            "total_tokens_used": self._total_tokens_used,
            "memory_messages": self._memory.total_messages,
            "elapsed_seconds": round(time.monotonic() - self._start_time, 2),
            "estimated_cost": self._provider.calculate_cost(
                prompt_tokens=int(self._total_tokens_used * 0.7),
                completion_tokens=int(self._total_tokens_used * 0.3),
            ),
        }

    def reset(self):
        """重置循环状态（保留记忆）"""
        self._iteration_count = 0
        self._tool_calls_made = []
        self._total_tokens_used = 0
        self._start_time = 0
