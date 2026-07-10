"""
Agent 可观测性模块
------------------
Token 使用量追踪、成本估算、Agent 执行追踪。
帮助监控和优化 Agent 的运行成本与性能。
"""

import time
from dataclasses import dataclass, field
from typing import Optional

from app.utils.logger import logger


@dataclass
class TokenUsage:
    """单次调用的 token 使用量"""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
        )


@dataclass
class ToolCallRecord:
    """单次工具调用记录"""
    tool_name: str
    success: bool
    duration_ms: float
    error: str = ""


@dataclass
class AgentTraceRecord:
    """
    Agent 执行追踪记录。

    记录一次 Agent 循环的完整执行过程，
    包括每轮迭代的 token 消耗、工具调用和耗时。
    """
    trace_id: str
    user_input: str = ""
    start_time: float = field(default_factory=time.monotonic)
    end_time: Optional[float] = None

    iterations: int = 0
    total_tokens: TokenUsage = field(default_factory=TokenUsage)
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    total_cost: float = 0.0
    status: str = "running"  # running, completed, failed

    def complete(self):
        self.end_time = time.monotonic()
        self.status = "completed"

    def fail(self, error: str = ""):
        self.end_time = time.monotonic()
        self.status = "failed"
        if error:
            logger.error(f"Agent trace [{self.trace_id}] 失败: {error}")

    def add_tokens(self, prompt: int, completion: int):
        self.total_tokens.prompt_tokens += prompt
        self.total_tokens.completion_tokens += completion
        self.total_tokens.total_tokens += prompt + completion

    def add_tool_call(self, tool_name: str, success: bool, duration_ms: float, error: str = ""):
        self.tool_calls.append(ToolCallRecord(
            tool_name=tool_name,
            success=success,
            duration_ms=duration_ms,
            error=error,
        ))

    @property
    def elapsed_seconds(self) -> float:
        end = self.end_time or time.monotonic()
        return round(end - self.start_time, 3)

    @property
    def tool_success_rate(self) -> float:
        if not self.tool_calls:
            return 1.0
        successful = sum(1 for tc in self.tool_calls if tc.success)
        return successful / len(self.tool_calls)

    def to_dict(self) -> dict:
        return {
            "trace_id": self.trace_id,
            "user_input": self.user_input[:100],
            "status": self.status,
            "iterations": self.iterations,
            "tokens": {
                "prompt": self.total_tokens.prompt_tokens,
                "completion": self.total_tokens.completion_tokens,
                "total": self.total_tokens.total_tokens,
            },
            "tool_calls": len(self.tool_calls),
            "tool_success_rate": f"{self.tool_success_rate:.1%}",
            "cost": f"¥{self.total_cost:.4f}",
            "elapsed_seconds": self.elapsed_seconds,
        }


class TokenTracker:
    """
    Token 使用量追踪器。

    聚合多次调用的 token 消耗，提供成本和速率估算。
    """

    def __init__(self):
        self._usage_history: list[tuple[float, TokenUsage]] = []
        self._cumulative = TokenUsage()
        self._total_cost: float = 0.0
        self._cost_per_1k: tuple[float, float] = (0.001, 0.004)

    def set_pricing(self, input_per_1k: float, output_per_1k: float):
        """设置模型定价（元/1K tokens）"""
        self._cost_per_1k = (input_per_1k, output_per_1k)

    def record(self, prompt_tokens: int, completion_tokens: int):
        """
        记录一次调用的 token 使用量。

        参数:
            prompt_tokens: 输入 token 数
            completion_tokens: 输出 token 数
        """
        usage = TokenUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        )
        self._usage_history.append((time.monotonic(), usage))
        self._cumulative += usage

        # 计算费用
        input_cost, output_cost = self._cost_per_1k
        call_cost = (
            prompt_tokens / 1000 * input_cost
            + completion_tokens / 1000 * output_cost
        )
        self._total_cost += call_cost

        logger.debug(
            f"Token 记录: prompt={prompt_tokens}, "
            f"completion={completion_tokens}, "
            f"cost=¥{call_cost:.4f}"
        )

    def estimate_tokens(self, text: str) -> int:
        """估算文本的 token 数量"""
        return max(1, len(text) // 3)

    @property
    def total_tokens(self) -> int:
        return self._cumulative.total_tokens

    @property
    def total_cost(self) -> float:
        return self._total_cost

    def get_stats(self) -> dict:
        """获取统计摘要"""
        call_count = len(self._usage_history)
        avg_tokens = self._cumulative.total_tokens / max(call_count, 1)
        return {
            "total_calls": call_count,
            "total_tokens": self._cumulative.total_tokens,
            "prompt_tokens": self._cumulative.prompt_tokens,
            "completion_tokens": self._cumulative.completion_tokens,
            "avg_tokens_per_call": int(avg_tokens),
            "total_cost": f"¥{self._total_cost:.4f}",
        }

    def reset(self):
        self._usage_history.clear()
        self._cumulative = TokenUsage()
        self._total_cost = 0.0


# 全局追踪器
token_tracker = TokenTracker()
