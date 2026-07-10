"""
Chat API 端点测试
----------------
测试 /api/chat 和 /api/chat/stream 端点。
"""

import json
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, MagicMock

from app.main import app
from app.agent.agent_loop import AgentLoopEvent, AgentLoopPhase

client = TestClient(app)


class TestChatEndpoint:
    def test_chat_success(self):
        """测试 /api/chat 成功调用"""
        async def mock_run(self, user_input):
            yield AgentLoopEvent(phase=AgentLoopPhase.THINKING, message="Thinking...")
            yield AgentLoopEvent(
                phase=AgentLoopPhase.RESPONDING,
                content_delta="这是 Agent 的回复。",
            )
            yield AgentLoopEvent(
                phase=AgentLoopPhase.DONE,
                metadata={
                    "iterations": 1,
                    "tool_calls_made": 0,
                    "total_tokens_used": 50,
                    "elapsed_seconds": 0.5,
                    "estimated_cost": 0.0005,
                },
            )

        with patch("app.main.ThinkActObserveLoop.run", mock_run):
            with patch("app.main._get_llm_provider", return_value=MagicMock()):
                response = client.post(
                    "/api/chat",
                    json={"message": "你好，帮我搜索最新的 Python 新闻"},
                )
                assert response.status_code == 200
                data = response.json()
                assert "trace_id" in data
                assert data["message"] == "这是 Agent 的回复。"
                assert data["iterations"] == 1
                assert data["status"] == "completed"

    def test_chat_empty_message(self):
        """测试空消息返回 422"""
        response = client.post("/api/chat", json={"message": ""})
        assert response.status_code == 422

    def test_chat_message_too_long(self):
        """测试消息过长返回 422"""
        response = client.post("/api/chat", json={"message": "A" * 4001})
        assert response.status_code == 422

    def test_chat_with_custom_params(self):
        """测试自定义参数"""
        async def mock_run(self, user_input):
            yield AgentLoopEvent(
                phase=AgentLoopPhase.RESPONDING,
                content_delta="Custom response",
            )
            yield AgentLoopEvent(phase=AgentLoopPhase.DONE, metadata={})

        with patch("app.main.ThinkActObserveLoop.run", mock_run):
            with patch("app.main._get_llm_provider", return_value=MagicMock()):
                response = client.post(
                    "/api/chat",
                    json={
                        "message": "Test",
                        "system_prompt": "You are a research assistant.",
                        "max_iterations": 5,
                        "temperature": 0.3,
                        "enable_tools": False,
                    },
                )
                assert response.status_code == 200
                data = response.json()
                assert data["message"] == "Custom response"

    def test_chat_invalid_max_iterations(self):
        """测试无效的 max_iterations"""
        response = client.post(
            "/api/chat",
            json={"message": "Test", "max_iterations": 100},  # > 50
        )
        assert response.status_code == 422

    def test_chat_invalid_temperature(self):
        """测试无效的 temperature"""
        response = client.post(
            "/api/chat",
            json={"message": "Test", "temperature": 3.0},  # > 2.0
        )
        assert response.status_code == 422

    def test_chat_with_tool_call(self):
        """测试 Agent 执行工具调用"""
        async def mock_run(self, user_input):
            yield AgentLoopEvent(phase=AgentLoopPhase.THINKING, message="Thinking...")
            yield AgentLoopEvent(
                phase=AgentLoopPhase.ACTING,
                tool_call={"name": "calculator", "arguments": {"expression": "1+1"}},
            )
            yield AgentLoopEvent(
                phase=AgentLoopPhase.OBSERVING,
                tool_result=MagicMock(success=True, data={"result": 2}),
            )
            yield AgentLoopEvent(
                phase=AgentLoopPhase.RESPONDING,
                content_delta="1+1 等于 2",
            )
            yield AgentLoopEvent(
                phase=AgentLoopPhase.DONE,
                metadata={
                    "iterations": 2,
                    "tool_calls_made": 1,
                    "total_tokens_used": 100,
                    "elapsed_seconds": 1.0,
                    "estimated_cost": 0.001,
                },
            )

        with patch("app.main.ThinkActObserveLoop.run", mock_run):
            with patch("app.main._get_llm_provider", return_value=MagicMock()):
                response = client.post(
                    "/api/chat",
                    json={"message": "1+1 等于多少？"},
                )
                assert response.status_code == 200
                data = response.json()
                assert len(data["tool_calls"]) == 1
                assert data["tool_calls"][0]["tool_name"] == "calculator"

    def test_chat_error_handling(self):
        """测试异常处理"""
        async def mock_run_error(self, user_input):
            yield AgentLoopEvent(phase=AgentLoopPhase.ERROR, message="API 调用失败")
            return

        with patch("app.main.ThinkActObserveLoop.run", mock_run_error):
            with patch("app.main._get_llm_provider", return_value=MagicMock()):
                response = client.post(
                    "/api/chat",
                    json={"message": "Test"},
                )
                assert response.status_code == 200
                data = response.json()
                assert "失败" in data["message"] or "API" in data["message"]


class TestChatStreamEndpoint:
    def test_chat_stream_success(self):
        """测试 /api/chat/stream SSE 流式响应"""
        async def mock_run_stream(self, user_input):
            yield AgentLoopEvent(phase=AgentLoopPhase.THINKING, message="Thinking...", content_delta="Let me think")
            yield AgentLoopEvent(phase=AgentLoopPhase.THINKING, content_delta=" about this")
            yield AgentLoopEvent(
                phase=AgentLoopPhase.DONE,
                metadata={"iterations": 1, "tool_calls_made": 0},
            )

        with patch("app.main.ThinkActObserveLoop.run_stream", mock_run_stream):
            with patch("app.main._get_llm_provider", return_value=MagicMock()):
                response = client.post(
                    "/api/chat/stream",
                    json={"message": "Hello"},
                    headers={"Accept": "text/event-stream"},
                )
                assert response.status_code == 200
                assert "text/event-stream" in response.headers.get("content-type", "")

                # Parse SSE events
                body = response.text
                assert "data:" in body
                events = []
                for line in body.strip().split("\n\n"):
                    if line.startswith("data: "):
                        event_data = json.loads(line[6:])
                        events.append(event_data)

                assert len(events) >= 1
                assert events[0]["event_type"] == "thinking"

    def test_chat_stream_empty_message(self):
        """测试空消息"""
        response = client.post("/api/chat/stream", json={"message": ""})
        assert response.status_code == 422
