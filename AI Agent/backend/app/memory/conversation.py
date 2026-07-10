"""
Conversation Memory — 对话记忆管理
-----------------------------------
管理 Agent 与用户的多轮对话历史。
支持 token 感知的自动截断，确保不超出模型上下文窗口。
"""

import time
from typing import Optional

from app.llm.base import LLMMessage
from app.utils.logger import logger


class ConversationMemory:
    """
    对话记忆管理器。

    功能:
    - 保存完整的对话历史（system/user/assistant/tool 消息）
    - Token 感知的自动截断（保留最近 N 条消息或最近 K tokens）
    - 可选的对话摘要功能（超长对话自动压缩前半部分）
    - 消息去重和清理

    使用示例:
        memory = ConversationMemory(max_tokens=8000)
        memory.add_system("你是一个有帮助的助手")
        memory.add_user("你好")
        memory.add_assistant("你好！有什么可以帮你的？")
        messages = memory.get_messages()  # 用于 LLM 调用
    """

    def __init__(
        self,
        max_messages: int = 100,
        max_tokens: int = 32_000,
        system_prompt: str = "",
    ):
        """
        参数:
            max_messages: 最大保留消息数（超出后被截断）
            max_tokens: 最大 token 预算（超出后自动截断旧消息）
            system_prompt: 系统提示词（始终保留在消息列表最前）
        """
        self.max_messages = max_messages
        self.max_tokens = max_tokens
        self._messages: list[LLMMessage] = []
        self._tokenizer: Optional[callable] = None  # 可注入外部 tokenizer
        self._summary: str = ""

        if system_prompt:
            self.set_system(system_prompt)

        # 统计
        self._total_messages_added: int = 0
        self._total_truncations: int = 0

    # ── 消息添加 ────────────────────────────────────────────

    def set_system(self, content: str):
        """设置或替换 system prompt（始终保留在最前）"""
        if self._messages and self._messages[0].role == "system":
            self._messages[0] = LLMMessage(role="system", content=content)
        else:
            self._messages.insert(0, LLMMessage(role="system", content=content))

    def add_user(self, content: str):
        """添加用户消息"""
        self._add(LLMMessage(role="user", content=content))

    def add_assistant(self, content: str, tool_calls: Optional[list[dict]] = None):
        """添加助手消息"""
        self._add(LLMMessage(role="assistant", content=content, tool_calls=tool_calls))

    def add_tool_result(self, tool_call_id: str, tool_name: str, content: str):
        """添加工具调用结果消息"""
        self._add(LLMMessage(
            role="tool",
            content=content,
            tool_call_id=tool_call_id,
            name=tool_name,
        ))

    def add_message(self, message: LLMMessage):
        """添加自定义消息"""
        self._add(message)

    # ── 消息读取 ────────────────────────────────────────────

    def get_messages(self, include_system: bool = True) -> list[LLMMessage]:
        """
        获取当前消息列表（用于 LLM 调用）。

        返回的是内部列表的副本，外部修改不影响记忆。
        """
        msgs = list(self._messages)
        if not include_system:
            msgs = [m for m in msgs if m.role != "system"]
        return msgs

    def get_last_n_messages(self, n: int, exclude_system: bool = True) -> list[LLMMessage]:
        """获取最近 N 条消息"""
        msgs = self._messages
        if exclude_system:
            msgs = [m for m in msgs if m.role != "system"]
        return msgs[-n:] if n > 0 else []

    def get_user_messages(self) -> list[LLMMessage]:
        """获取所有用户消息"""
        return [m for m in self._messages if m.role == "user"]

    def get_last_user_message(self) -> Optional[LLMMessage]:
        """获取最后一条用户消息"""
        for m in reversed(self._messages):
            if m.role == "user":
                return m
        return None

    # ── Token 管理与截断 ────────────────────────────────────

    def estimate_tokens(self) -> int:
        """估算当前消息列表的总 token 数"""
        total = 0
        for msg in self._messages:
            if msg is not None and msg.content is not None:
                total += self._count_tokens(msg.content)
        return total

    def set_tokenizer(self, tokenizer: callable):
        """
        注入外部 tokenizer 函数。

        tokenizer 签名为: (text: str) -> int
        """
        self._tokenizer = tokenizer

    def _count_tokens(self, text: str) -> int:
        """计算文本 token 数"""
        if self._tokenizer:
            return self._tokenizer(text)
        # 默认粗略估算
        return max(1, len(text) // 3)

    def _truncate_if_needed(self):
        """
        检查并截断超出预算的消息。

        策略：
        1. 永远保留 system prompt
        2. 从旧到新删除消息，直到 token 数在预算内
        3. 至少保留最后 4 条非 system 消息（防止清空上下文）
        """
        # 清理 None 消息（之前的截断残留）
        self._messages = [m for m in self._messages if m is not None]

        # 按消息数量截断
        non_system = [m for m in self._messages if m.role != "system"]
        while len(non_system) > self.max_messages:
            oldest = non_system.pop(0)
            if oldest in self._messages:
                self._messages.remove(oldest)
            self._total_truncations += 1

        # 按 token 数量截断
        while (
            self.estimate_tokens() > self.max_tokens
            and len([m for m in self._messages if m.role != "system"]) > 4
        ):
            # 找到第一个非 system 消息并删除
            for i, msg in enumerate(self._messages):
                if msg.role != "system":
                    self._messages.pop(i)
                    self._total_truncations += 1
                    break

        if self._total_truncations > 0:
            logger.debug(
                f"对话记忆截断: 累计移除 {self._total_truncations} 条旧消息, "
                f"剩余 {len(self._messages)} 条, "
                f"token 估算: {self.estimate_tokens()}"
            )

    # ── 摘要 ────────────────────────────────────────────────

    def get_summary(self) -> str:
        """获取对话摘要（如果有）"""
        return self._summary

    def set_summary(self, summary: str):
        """设置对话摘要（通常由 LLM 生成）"""
        self._summary = summary

    def to_compressed_context(self, max_summary_tokens: int = 2000) -> str:
        """
        将记忆压缩为文本上下文（用于不支持多轮消息格式的场景）。

        格式:
            [对话摘要]
            ---
            最近对话:
            User: ...
            Assistant: ...
        """
        parts = []
        if self._summary:
            parts.append(f"[对话历史摘要]\n{self._summary[:max_summary_tokens]}")
            parts.append("---")

        recent = self.get_last_n_messages(10)
        for msg in recent:
            role_label = {
                "user": "User",
                "assistant": "Assistant",
                "system": "System",
                "tool": f"Tool({msg.name})",
            }.get(msg.role, msg.role)
            parts.append(f"{role_label}: {msg.content[:500]}")

        return "\n\n".join(parts)

    # ── 清理与重置 ──────────────────────────────────────────

    def clear(self, keep_system: bool = True):
        """清空对话记忆"""
        if keep_system:
            system_msg = self._messages[0] if (self._messages and self._messages[0].role == "system") else None
            self._messages = [system_msg] if system_msg else []
        else:
            self._messages = []
        self._summary = ""
        logger.debug("对话记忆已清空")

    def reset(self):
        """完全重置记忆（包括统计）"""
        self._messages = []
        self._summary = ""
        self._total_messages_added = 0
        self._total_truncations = 0
        logger.debug("对话记忆已完全重置")

    # ── 属性 ────────────────────────────────────────────────

    @property
    def message_count(self) -> int:
        return len([m for m in self._messages if m.role != "system"])

    @property
    def total_messages(self) -> int:
        return len(self._messages)

    @property
    def stats(self) -> dict:
        return {
            "total_messages_added": self._total_messages_added,
            "current_messages": self.total_messages,
            "truncations": self._total_truncations,
            "estimated_tokens": self.estimate_tokens(),
            "has_summary": bool(self._summary),
        }

    def __len__(self) -> int:
        return len(self._messages)

    def __repr__(self) -> str:
        return (
            f"ConversationMemory(messages={self.total_messages}, "
            f"tokens≈{self.estimate_tokens()}, "
            f"truncations={self._total_truncations})"
        )

    # ── 内部 ────────────────────────────────────────────────

    def _add(self, message: LLMMessage):
        self._messages.append(message)
        self._total_messages_added += 1
        self._truncate_if_needed()
