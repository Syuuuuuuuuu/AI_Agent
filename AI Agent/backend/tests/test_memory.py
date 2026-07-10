"""
Memory 模块测试
--------------
测试 ConversationMemory 和 ConversationSummarizer。
"""

import pytest

from app.memory.conversation import ConversationMemory
from app.memory.summary import ConversationSummarizer
from app.llm.base import LLMMessage


class TestConversationMemory:
    def test_initialization(self):
        mem = ConversationMemory(max_messages=20, max_tokens=8000)
        assert mem.max_messages == 20
        assert mem.max_tokens == 8000
        assert mem.total_messages == 0

    def test_initialization_with_system_prompt(self):
        mem = ConversationMemory(system_prompt="You are a helpful assistant.")
        assert mem.total_messages == 1
        assert mem._messages[0].role == "system"
        assert "helpful" in mem._messages[0].content

    def test_set_system_replaces_existing(self):
        mem = ConversationMemory(system_prompt="First prompt")
        mem.set_system("Second prompt")
        assert mem.total_messages == 1
        assert mem._messages[0].content == "Second prompt"

    def test_add_user_and_assistant(self):
        mem = ConversationMemory()
        mem.add_user("Hello")
        mem.add_assistant("Hi there!")
        assert mem.total_messages == 2
        assert mem.message_count == 2
        assert mem._messages[0].role == "user"
        assert mem._messages[1].role == "assistant"

    def test_add_tool_result(self):
        mem = ConversationMemory()
        mem.add_tool_result("call_1", "web_search", '{"results": []}')
        assert mem.total_messages == 1
        assert mem._messages[0].role == "tool"
        assert mem._messages[0].name == "web_search"
        assert mem._messages[0].tool_call_id == "call_1"

    def test_add_assistant_with_tool_calls(self):
        mem = ConversationMemory()
        tool_calls = [{"id": "call_1", "function": {"name": "web_search", "arguments": '{}}'}}]
        mem.add_assistant("Let me search.", tool_calls=tool_calls)
        assert mem._messages[0].tool_calls == tool_calls

    def test_get_messages_exclude_system(self):
        mem = ConversationMemory(system_prompt="System prompt")
        mem.add_user("Hello")
        msgs = mem.get_messages(include_system=False)
        assert len(msgs) == 1
        assert msgs[0].role == "user"

    def test_get_last_n_messages(self):
        mem = ConversationMemory()
        for i in range(5):
            mem.add_user(f"Message {i}")
            mem.add_assistant(f"Reply {i}")
        recent = mem.get_last_n_messages(4)
        assert len(recent) == 4

    def test_get_user_messages(self):
        mem = ConversationMemory()
        mem.add_user("Q1")
        mem.add_assistant("A1")
        mem.add_user("Q2")
        mem.add_assistant("A2")
        users = mem.get_user_messages()
        assert len(users) == 2
        assert all(m.role == "user" for m in users)

    def test_get_last_user_message(self):
        mem = ConversationMemory()
        mem.add_user("First")
        mem.add_assistant("Reply")
        mem.add_user("Last")
        last = mem.get_last_user_message()
        assert last is not None
        assert last.content == "Last"

    def test_get_last_user_message_empty(self):
        mem = ConversationMemory()
        assert mem.get_last_user_message() is None

    def test_clear_keeps_system(self):
        mem = ConversationMemory(system_prompt="Keep me")
        mem.add_user("Hello")
        mem.add_assistant("Hi")
        mem.clear(keep_system=True)
        assert mem.total_messages == 1
        assert mem._messages[0].role == "system"

    def test_clear_discards_system(self):
        mem = ConversationMemory(system_prompt="System")
        mem.add_user("Hello")
        mem.clear(keep_system=False)
        assert mem.total_messages == 0

    def test_reset(self):
        mem = ConversationMemory(system_prompt="System")
        mem.add_user("Hello")
        mem.reset()
        assert mem.total_messages == 0
        assert mem._total_messages_added == 0

    def test_estimate_tokens(self):
        mem = ConversationMemory()
        mem.add_user("Hello world")
        # Rough estimate: 11 chars / 3 ≈ 3-4 tokens
        assert mem.estimate_tokens() > 0

    def test_set_tokenizer(self):
        mem = ConversationMemory()
        mem.set_tokenizer(lambda text: len(text))  # 1 char = 1 token
        mem.add_user("Hello")
        # "Hello" = 5 chars + overhead
        assert mem.estimate_tokens() >= 5

    def test_truncation_by_max_messages(self):
        mem = ConversationMemory(max_messages=4, max_tokens=100000)
        for i in range(10):
            mem.add_user(f"Msg {i}")
            mem.add_assistant(f"Reply {i}")
        # Should have truncated to ~4 messages + system
        assert mem.total_messages <= 5

    def test_truncation_by_max_tokens(self):
        mem = ConversationMemory(max_messages=100, max_tokens=100)
        for i in range(20):
            mem.add_user(f"A somewhat long message number {i}")
            mem.add_assistant(f"A somewhat long reply number {i}")
        # Should be under token limit
        assert mem.estimate_tokens() <= 100 or mem.message_count <= 10

    def test_stats(self):
        mem = ConversationMemory(system_prompt="System")
        mem.add_user("Hello")
        mem.add_assistant("Hi")
        stats = mem.stats
        assert stats["current_messages"] == 3
        assert stats["estimated_tokens"] > 0
        assert not stats["has_summary"]

    def test_summary_set_get(self):
        mem = ConversationMemory()
        mem.set_summary("User asked about Python and async programming.")
        assert "Python" in mem.get_summary()

    def test_to_compressed_context(self):
        mem = ConversationMemory(system_prompt="You are helpful.")
        mem.set_summary("Previous conversation about Python.")
        mem.add_user("What about async?")
        mem.add_assistant("Async uses asyncio.")
        ctx = mem.to_compressed_context()
        assert "Python" in ctx
        assert "async" in ctx.lower()

    def test_add_message(self):
        mem = ConversationMemory()
        mem.add_message(LLMMessage(role="user", content="Custom"))
        assert mem.total_messages == 1

    def test_len(self):
        mem = ConversationMemory()
        mem.add_user("A")
        mem.add_user("B")
        assert len(mem) == 2

    def test_repr(self):
        mem = ConversationMemory()
        mem.add_user("Hello")
        r = repr(mem)
        assert "ConversationMemory" in r
        assert "messages=" in r


class TestConversationSummarizer:
    def test_fallback_summary(self):
        from unittest.mock import MagicMock
        # Create summarizer without provider (won't be used for fallback)
        summarizer = ConversationSummarizer(None)  # type: ignore
        msgs = [
            LLMMessage(role="user", content="What is Python?"),
            LLMMessage(role="assistant", content="Python is a programming language."),
        ]
        summary = summarizer._fallback_summary(msgs, 100)
        assert "Python" in summary
        assert "用户" in summary or "用户历史提问" in summary

    def test_format_messages(self):
        summarizer = ConversationSummarizer(None)  # type: ignore
        msgs = [
            LLMMessage(role="system", content="You are helpful."),
            LLMMessage(role="user", content="Hello"),
            LLMMessage(role="assistant", content="Hi"),
        ]
        formatted = summarizer._format_messages(msgs)
        assert "system" not in formatted.lower() or "You are helpful" not in formatted
        assert "Hello" in formatted
        assert "Hi" in formatted
