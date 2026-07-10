"""
可观测性模块测试
----------------
测试 TokenTracker 和 AgentTraceRecord。
"""

import time
import pytest

from app.utils.observability import (
    TokenTracker,
    TokenUsage,
    AgentTraceRecord,
    ToolCallRecord,
)


class TestTokenUsage:
    def test_creation(self):
        usage = TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150)
        assert usage.prompt_tokens == 100
        assert usage.completion_tokens == 50
        assert usage.total_tokens == 150

    def test_defaults(self):
        usage = TokenUsage()
        assert usage.prompt_tokens == 0
        assert usage.completion_tokens == 0

    def test_add(self):
        u1 = TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15)
        u2 = TokenUsage(prompt_tokens=20, completion_tokens=10, total_tokens=30)
        total = u1 + u2
        assert total.prompt_tokens == 30
        assert total.completion_tokens == 15
        assert total.total_tokens == 45


class TestTokenTracker:
    def test_initialization(self):
        tracker = TokenTracker()
        assert tracker.total_tokens == 0
        assert tracker.total_cost == 0.0

    def test_set_pricing(self):
        tracker = TokenTracker()
        tracker.set_pricing(0.01, 0.03)  # ¥0.01/1K input, ¥0.03/1K output

    def test_record(self):
        tracker = TokenTracker()
        tracker.set_pricing(0.01, 0.03)
        tracker.record(prompt_tokens=1000, completion_tokens=500)
        assert tracker.total_tokens == 1500
        assert tracker.total_cost > 0

    def test_multiple_records(self):
        tracker = TokenTracker()
        tracker.set_pricing(0.001, 0.004)
        tracker.record(100, 50)
        tracker.record(200, 100)
        assert tracker.total_tokens == 450
        stats = tracker.get_stats()
        assert stats["total_calls"] == 2
        assert stats["total_tokens"] == 450

    def test_estimate_tokens(self):
        tracker = TokenTracker()
        est = tracker.estimate_tokens("Hello World")
        assert est > 0
        # 11 chars / 3 ≈ 4
        assert 3 <= est <= 5

    def test_get_stats(self):
        tracker = TokenTracker()
        tracker.set_pricing(0.001, 0.004)
        tracker.record(100, 50)
        tracker.record(150, 75)
        stats = tracker.get_stats()
        assert stats["total_calls"] == 2
        assert stats["total_tokens"] == 375
        assert stats["avg_tokens_per_call"] == 187
        assert "¥" in stats["total_cost"]

    def test_reset(self):
        tracker = TokenTracker()
        tracker.record(100, 50)
        tracker.reset()
        assert tracker.total_tokens == 0
        assert tracker.total_cost == 0.0
        assert tracker.get_stats()["total_calls"] == 0


class TestAgentTraceRecord:
    def test_creation(self):
        trace = AgentTraceRecord(trace_id="test-001", user_input="Hello")
        assert trace.trace_id == "test-001"
        assert trace.user_input == "Hello"
        assert trace.status == "running"
        assert trace.iterations == 0

    def test_complete(self):
        trace = AgentTraceRecord(trace_id="test-001")
        trace.iterations = 3
        trace.complete()
        assert trace.status == "completed"
        assert trace.end_time is not None

    def test_fail(self):
        trace = AgentTraceRecord(trace_id="test-001")
        trace.fail("Something broke")
        assert trace.status == "failed"
        assert trace.end_time is not None

    def test_add_tokens(self):
        trace = AgentTraceRecord(trace_id="test-001")
        trace.add_tokens(prompt=100, completion=50)
        assert trace.total_tokens.prompt_tokens == 100
        assert trace.total_tokens.completion_tokens == 50

    def test_add_tool_call(self):
        trace = AgentTraceRecord(trace_id="test-001")
        trace.add_tool_call("calculator", success=True, duration_ms=15.5)
        trace.add_tool_call("web_search", success=False, duration_ms=500.0, error="Timeout")
        assert len(trace.tool_calls) == 2
        assert trace.tool_success_rate == 0.5

    def test_tool_success_rate_empty(self):
        trace = AgentTraceRecord(trace_id="test-001")
        assert trace.tool_success_rate == 1.0

    def test_elapsed_seconds(self):
        trace = AgentTraceRecord(trace_id="test-001")
        trace.complete()
        elapsed = trace.elapsed_seconds
        assert elapsed >= 0

    def test_to_dict(self):
        trace = AgentTraceRecord(trace_id="test-001", user_input="Test input")
        trace.iterations = 2
        trace.add_tokens(100, 50)
        trace.add_tool_call("calculator", success=True, duration_ms=10.0)
        trace.total_cost = 0.005
        trace.complete()
        d = trace.to_dict()
        assert d["trace_id"] == "test-001"
        assert d["status"] == "completed"
        assert d["iterations"] == 2
        assert d["tokens"]["total"] == 150
        assert d["tool_calls"] == 1
        assert "¥" in d["cost"]

    def test_to_dict_running(self):
        trace = AgentTraceRecord(trace_id="test-001")
        d = trace.to_dict()
        assert d["status"] == "running"
        assert d["elapsed_seconds"] >= 0


class TestToolCallRecord:
    def test_creation(self):
        record = ToolCallRecord(
            tool_name="web_search",
            success=True,
            duration_ms=125.5,
        )
        assert record.tool_name == "web_search"
        assert record.success is True
        assert record.duration_ms == 125.5
        assert record.error == ""

    def test_with_error(self):
        record = ToolCallRecord(
            tool_name="web_fetch",
            success=False,
            duration_ms=2000.0,
            error="Connection timeout",
        )
        assert record.success is False
        assert "timeout" in record.error.lower()
