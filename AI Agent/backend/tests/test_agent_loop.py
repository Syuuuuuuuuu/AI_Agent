"""
Agent Loop 测试
--------------
测试 ThinkActObserveLoop 的决策逻辑和工具调用。
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.agent_loop import (
    ThinkActObserveLoop,
    AgentLoopEvent,
    AgentLoopPhase,
    AgentLoopConfig,
    DEFAULT_SYSTEM_PROMPT,
)
from app.llm.base import LLMMessage, LLMResponse, LLMToolCall
from app.tools.registry import ToolRegistry
from app.tools.calculator import CalculatorTool
from app.memory.conversation import ConversationMemory


class TestAgentLoopConfig:
    def test_default_values(self):
        config = AgentLoopConfig()
        assert config.max_iterations == 10
        assert config.max_tool_calls_per_turn == 3
        assert config.temperature == 0.7
        assert config.system_prompt == ""

    def test_custom_values(self):
        config = AgentLoopConfig(
            max_iterations=5,
            temperature=0.3,
            system_prompt="Custom prompt",
        )
        assert config.max_iterations == 5
        assert config.temperature == 0.3
        assert config.system_prompt == "Custom prompt"


class TestAgentLoopEvent:
    def test_thinking_event(self):
        event = AgentLoopEvent(
            phase=AgentLoopPhase.THINKING,
            message="Thinking...",
        )
        assert event.phase == AgentLoopPhase.THINKING
        assert event.content_delta == ""

    def test_acting_event(self):
        event = AgentLoopEvent(
            phase=AgentLoopPhase.ACTING,
            tool_call={"name": "calculator", "arguments": {"expression": "1+1"}},
        )
        assert event.phase == AgentLoopPhase.ACTING
        assert event.tool_call["name"] == "calculator"

    def test_done_event_with_metadata(self):
        event = AgentLoopEvent(
            phase=AgentLoopPhase.DONE,
            metadata={"iterations": 3, "cost": 0.01},
        )
        assert event.metadata["iterations"] == 3


class TestThinkActObserveLoop:
    """测试 Agent 循环的核心逻辑"""

    @pytest.fixture
    def mock_provider(self):
        """创建一个 mock LLM provider"""
        provider = MagicMock()
        provider.supports_tool_calling = MagicMock(return_value=False)
        provider.chat = AsyncMock()
        provider.chat_stream = AsyncMock()
        provider.calculate_cost = MagicMock(return_value=0.001)
        return provider

    @pytest.fixture
    def tool_registry(self):
        """创建一个带有 calculator 工具的空注册表"""
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        return registry

    @pytest.fixture
    def memory(self):
        return ConversationMemory()

    def test_loop_creation(self, mock_provider, tool_registry, memory):
        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
        )
        assert loop._provider is mock_provider
        assert loop._registry is tool_registry
        # Memory object is the same (modified in place by set_system)
        assert loop._memory is memory
        # Should have at least a system prompt
        assert memory.total_messages >= 1

    @pytest.mark.asyncio
    async def test_run_without_tool_calls(self, mock_provider, tool_registry, memory):
        """Agent 直接回复，不调用工具"""
        mock_provider.chat.return_value = LLMResponse(
            content="你好！有什么可以帮助你的？",
            model="test-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )

        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
        )

        events = []
        async for event in loop.run("你好"):
            events.append(event)

        # Should have: THINKING, RESPONDING, DONE
        phases = [e.phase for e in events]
        assert AgentLoopPhase.THINKING in phases
        assert AgentLoopPhase.DONE in phases

        # Check final event
        done_event = events[-1]
        assert done_event.phase == AgentLoopPhase.DONE
        assert done_event.metadata["tool_calls_made"] == 0

        # Memory should have user + assistant
        assert memory.message_count == 2

    @pytest.mark.asyncio
    async def test_run_with_tool_call_in_text(self, mock_provider, tool_registry, memory):
        """Agent 通过文本格式调用工具"""
        tool_call_json = (
            '根据你的问题，让我先计算一下。\n\n'
            '```json\n'
            '{"tool_call": {"name": "calculator", "arguments": {"expression": "2 + 3 * 4"}}}\n'
            '```'
        )
        mock_provider.chat.side_effect = [
            # First call: agent outputs tool call
            LLMResponse(
                content=tool_call_json,
                model="test-model",
                usage={"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
            ),
            # Second call: agent gives final answer
            LLMResponse(
                content="计算结果为 14。",
                model="test-model",
                usage={"prompt_tokens": 30, "completion_tokens": 5, "total_tokens": 35},
            ),
        ]

        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
            config=AgentLoopConfig(max_iterations=5),
        )

        events = []
        async for event in loop.run("2 + 3 * 4 等于多少？"):
            events.append(event)

        phases = [e.phase for e in events]
        assert AgentLoopPhase.ACTING in phases
        assert AgentLoopPhase.OBSERVING in phases
        assert AgentLoopPhase.DONE in phases

        stats = loop.get_stats()
        assert stats["tool_calls_made"] == 1
        assert stats["iterations"] >= 1

    @pytest.mark.asyncio
    async def test_run_with_native_tool_calls(self, mock_provider, tool_registry, memory):
        """Agent 使用原生 function-calling"""
        mock_provider.supports_tool_calling.return_value = True
        mock_provider.chat.return_value = LLMResponse(
            content="",
            model="test-model",
            tool_calls=[
                LLMToolCall(
                    id="call_1",
                    name="calculator",
                    arguments={"expression": "5 * 10"},
                )
            ],
            usage={"prompt_tokens": 15, "completion_tokens": 8, "total_tokens": 23},
        )

        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
        )

        # Override _think to return tool call then final answer
        original_think = loop._think
        call_count = [0]

        async def mock_think():
            call_count[0] += 1
            if call_count[0] == 1:
                return mock_provider.chat.return_value
            else:
                return LLMResponse(
                    content="结果是 50",
                    model="test-model",
                    usage={"prompt_tokens": 20, "completion_tokens": 3, "total_tokens": 23},
                )

        loop._think = mock_think

        events = []
        async for event in loop.run("5 * 10 等于多少？"):
            events.append(event)

        phases = [e.phase for e in events]
        assert AgentLoopPhase.ACTING in phases
        assert AgentLoopPhase.OBSERVING in phases

    @pytest.mark.asyncio
    async def test_max_iterations_force_stop(self, mock_provider, tool_registry, memory):
        """达到最大迭代次数后强制停止"""
        # Always return tool call, so it will loop forever
        tool_call_json = '{"tool_call": {"name": "calculator", "arguments": {"expression": "1+1"}}}'
        mock_provider.chat.return_value = LLMResponse(
            content=tool_call_json,
            model="test-model",
            usage={"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
        )

        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
            config=AgentLoopConfig(max_iterations=3),
        )

        events = []
        async for event in loop.run("test"):
            events.append(event)

        done = events[-1]
        assert done.phase == AgentLoopPhase.DONE
        # Should have hit max iterations
        assert loop._iteration_count == 3

    @pytest.mark.asyncio
    async def test_run_stream(self, mock_provider, tool_registry, memory):
        """测试流式运行"""
        from app.llm.base import LLMStreamChunk

        async def async_chunks(**kwargs):
            yield LLMStreamChunk(content_delta="Hello")
            yield LLMStreamChunk(content_delta=" World")
            yield LLMStreamChunk(usage={"total_tokens": 20})

        # Use side_effect to return a fresh async generator each call
        mock_provider.chat_stream = async_chunks

        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
        )

        events = []
        async for event in loop.run_stream("Test"):
            events.append(event)

        # Should have thinking events with text deltas, then done
        text_events = [e for e in events if e.content_delta]
        assert len(text_events) >= 2
        done_events = [e for e in events if e.phase == AgentLoopPhase.DONE]
        assert len(done_events) == 1

    @pytest.mark.asyncio
    async def test_error_handling(self, mock_provider, tool_registry, memory):
        """测试异常处理"""
        mock_provider.chat.side_effect = RuntimeError("Simulated API error")

        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
        )

        events = []
        async for event in loop.run("test"):
            events.append(event)

        error_events = [e for e in events if e.phase == AgentLoopPhase.ERROR]
        assert len(error_events) == 1
        assert "Simulated API error" in error_events[0].message

    def test_get_stats_initial(self, mock_provider, tool_registry, memory):
        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
        )
        stats = loop.get_stats()
        assert stats["iterations"] == 0
        assert stats["tool_calls_made"] == 0

    def test_reset(self, mock_provider, tool_registry, memory):
        loop = ThinkActObserveLoop(
            provider=mock_provider,
            tool_registry=tool_registry,
            memory=memory,
        )
        loop._iteration_count = 5
        loop._tool_calls_made = [{"tool": "test"}]
        loop.reset()
        assert loop._iteration_count == 0
        assert len(loop._tool_calls_made) == 0
