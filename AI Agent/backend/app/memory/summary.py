"""
Conversation Summarizer — 对话摘要生成器
-----------------------------------------
当对话历史超出 token 预算时，自动生成历史摘要，
使 Agent 在长对话中仍能保持上下文连贯。
"""

from app.llm.base import BaseLLMProvider, LLMMessage
from app.utils.logger import logger


SUMMARY_SYSTEM_PROMPT = """你是一个对话摘要助手。请将以下对话历史压缩为简洁的摘要。

摘要规则：
1. 保留关键事实、决策、数据和时间信息
2. 保留用户的核心需求和偏好
3. 保留已完成任务的结论和结果
4. 省略闲聊和过程性细节
5. 使用中文，不超过 500 字"""


class ConversationSummarizer:
    """
    对话摘要生成器。

    使用 LLM 将长对话压缩为简短摘要，
    使 Agent 在上下文窗口有限的情况下仍能记住关键信息。
    """

    def __init__(self, llm_provider: BaseLLMProvider):
        self._provider = llm_provider

    async def summarize(
        self,
        messages: list[LLMMessage],
        max_summary_chars: int = 500,
    ) -> str:
        """
        生成对话摘要。

        参数:
            messages: 需要总结的消息列表
            max_summary_chars: 摘要最大字符数

        返回:
            摘要文本
        """
        if not messages:
            return ""

        # 构建对话文本
        conversation_text = self._format_messages(messages)

        # 限制输入的对话文本长度（避免调用过大）
        if len(conversation_text) > 12000:
            conversation_text = conversation_text[-12000:]

        prompt = f"以下是一段对话历史，请生成摘要（不超过{max_summary_chars}字）：\n\n{conversation_text}"

        try:
            summary_messages = [
                LLMMessage(role="system", content=SUMMARY_SYSTEM_PROMPT),
                LLMMessage(role="user", content=prompt),
            ]
            response = await self._provider.chat(
                messages=summary_messages,
                temperature=0.3,
                max_tokens=max_summary_chars * 2,
            )
            summary = response.content.strip()
            logger.debug(f"对话摘要已生成: {len(summary)} 字符")
            return summary
        except Exception as e:
            logger.warning(f"摘要生成失败: {e}, 使用简单截断")
            return self._fallback_summary(messages, max_summary_chars)

    @staticmethod
    def _format_messages(messages: list[LLMMessage]) -> str:
        """将消息列表格式化为纯文本"""
        lines = []
        for msg in messages:
            role = msg.role
            if role == "system":
                continue
            label = {"user": "用户", "assistant": "助手", "tool": "工具结果"}.get(role, role)
            content = msg.content[:300]  # 截断每条消息
            lines.append(f"[{label}] {content}")
        return "\n\n".join(lines)

    @staticmethod
    def _fallback_summary(messages: list[LLMMessage], max_chars: int = 500) -> str:
        """
        降级摘要：直接取用户消息的前 N 个字符作为简单摘要。
        """
        user_inputs = [m.content for m in messages if m.role == "user"]
        combined = "；".join(user_inputs)
        if len(combined) > max_chars:
            combined = combined[:max_chars] + "..."
        return f"用户历史提问: {combined}" if combined else "(无用户输入)"
