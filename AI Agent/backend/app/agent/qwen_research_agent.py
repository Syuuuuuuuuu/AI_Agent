"""
Qwen Deep Research Agent 核心
----------------------------
封装阿里云 DashScope Qwen-Deep-Research 模型的调用逻辑，
实现两步工作流：反问确认 → 深度研究。
"""

import asyncio
from typing import AsyncGenerator, Optional

import dashscope
from dashscope import Application
from dashscope.common.error import DashScopeException
from http import HTTPStatus

from app.agent.response_processor import ResponseProcessor, StreamEvent
from app.models.schemas import ClarificationInfo, ProgressPhase
from app.utils.config import settings
from app.utils.logger import logger


# ============================================================
# 系统提示词模板
# ============================================================

CLARIFICATION_PROMPT_TEMPLATE = """你是一位资深的科技领域研究分析师。用户提出了以下研究课题：

**课题**：{topic}
{focus_section}

请你仔细思考这个课题，然后：
1. 分析该课题可能涵盖的细分方向
2. 提出 2-3 个关键的反问，帮助明确研究的具体范围和深度
3. 给出建议的聚焦方向

请用友好、专业的方式进行回复，让用户感受到你在认真思考他们的需求。"""


DEEP_RESEARCH_SYSTEM_PROMPT = """你是一个专业的深度研究助手。请按照以下步骤完成研究任务：

1. **规划搜索策略**：分析课题，确定需要搜索的关键词和信息来源
2. **执行多轮搜索**：通过网络搜索获取最新、最全面的信息
3. **分析整合信息**：对比不同来源，提取关键发现，识别共识和分歧
4. **生成结构化报告**：以清晰的 Markdown 格式输出研究报告

报告结构要求：
- 摘要（3-5句话概括核心发现）
- 背景与现状
- 核心发现与分析（分维度展开）
- 代表性案例/数据
- 趋势展望
- 参考来源列表

重要规则：
- 请务必在报告中标注引用来源，使用 [citation:序号] 格式
- 对于事实性陈述，尽可能提供引用
- 报告末尾请列出所有引用来源的详细信息
- 语言风格：专业但不晦涩，结构清晰，便于阅读"""


class QwenDeepResearchAgent:
    """
    基于阿里云 Qwen-Deep-Research 模型的 AI Agent

    实现两步工作流：
    Step 1 (反问确认): 模型分析课题 → 提出聚焦问题 → 等待用户回复
    Step 2 (深度研究): 接收用户聚焦方向 → 多轮联网搜索 → 生成结构化报告

    特性：
    - 自动联网搜索（模型内置搜索能力）
    - 引用来源标注 [citation:N]
    - 结构化报告输出
    - 流式进度反馈
    """

    def __init__(self):
        self._validate_config()
        self._processor = ResponseProcessor()

    def _validate_config(self):
        """验证配置是否完整"""
        if not settings.is_configured:
            raise ValueError(
                "DashScope 配置不完整。"
                "请在 .env 文件或环境变量中设置有效的 DASHSCOPE_API_KEY，"
                "并配置 DASHSCOPE_WORKSPACE_ID 或 DASHSCOPE_BASE_HTTP_API_URL。"
            )

    async def ask_clarification(
        self,
        topic: str,
        focus_areas: Optional[list[str]] = None,
    ) -> Optional[ClarificationInfo]:
        """
        Step 1: 反问确认

        模型分析用户的调研课题，提出聚焦问题帮助用户
        明确研究方向，提升研究报告的针对性和深度。

        参数:
            topic: 调研课题
            focus_areas: 用户初步指定的重点关注领域

        返回:
            ClarificationInfo 包含反问问题和建议方向
            如果模型选择直接回答则返回 None
        """
        try:
            focus_section = ""
            if focus_areas:
                areas = ", ".join(focus_areas)
                focus_section = f"用户初步关注的领域：{areas}"

            prompt = CLARIFICATION_PROMPT_TEMPLATE.format(
                topic=topic,
                focus_section=focus_section,
            )

            logger.info(f"发送反问确认请求: {topic}")
            logger.debug(f"反问提示词: {prompt}")

            # 调用 DashScope Application API
            # 使用 qwen-deep-research 模型进行反问确认
            response = await self._call_dashscope_async(
                prompt=prompt,
                system_prompt="你是一位专业的科技研究分析师，擅长帮助用户明确研究方向。",
            )

            if not response:
                return None

            # 解析模型回复，提取反问和建议
            question, suggestions = self._parse_clarification_response(response)

            logger.info(f"模型反问: {question[:100]}...")
            return ClarificationInfo(
                question=question,
                suggestions=suggestions,
            )

        except DashScopeException as e:
            logger.error(f"DashScope API 异常 (反问阶段): {e}")
            raise
        except Exception as e:
            logger.error(f"反问确认阶段异常: {e}")
            raise

    async def deep_research_stream(
        self,
        topic: str,
        focus_areas: Optional[list[str]] = None,
        user_reply: str = "",
        clarification=None,
        max_rounds: int = 5,
    ) -> AsyncGenerator[StreamEvent, None]:
        """
        Step 2: 深度研究（流式输出）

        接收用户的聚焦回复后，执行完整的多轮联网搜索研究，
        通过 SSE 流式返回研究进度和报告内容。

        参数:
            topic: 原始调研课题
            focus_areas: 重点关注领域
            user_reply: 用户对模型反问的回复
            clarification: 模型的反问信息
            max_rounds: 最大搜索轮数

        Yields:
            StreamEvent: 流式事件（进度/文本/引用/完成/错误）
        """
        try:
            # 构建 Qwen-Deep-Research 官方两步工作流要求的对话历史：
            # user 原始问题 -> assistant 模型反问 -> user 用户聚焦回复。
            research_messages = self._build_research_messages(
                topic=topic,
                focus_areas=focus_areas,
                user_reply=user_reply,
                clarification=clarification,
            )

            logger.info(f"开始深度研究: {topic}")
            logger.debug(f"研究对话消息数: {len(research_messages)}")

            # 通知：规划阶段
            yield StreamEvent(
                event_type="progress",
                phase=ProgressPhase.PLANNING,
                message=f"已确定研究方向，规划搜索策略中...",
            )

            # 通知：搜索阶段
            yield StreamEvent(
                event_type="progress",
                phase=ProgressPhase.SEARCHING,
                message="正在执行多轮联网搜索...",
            )

            # 调用 DashScope 流式 API
            search_rounds = 0
            report_text = ""

            async for chunk_text in self._call_dashscope_stream_async(
                messages=research_messages,
            ):
                report_text += chunk_text

                # 通过 ResponseProcessor 处理每个文本块
                async for event in self._processor.process_single_chunk(chunk_text):
                    if event.event_type == "progress" and event.phase == ProgressPhase.SEARCHING:
                        search_rounds += 1
                    yield event

            # 从全局文本中提取最终引用
            all_citations = self._processor.extract_citations(report_text)

            # 通知完成
            yield StreamEvent(
                event_type="done",
                message="研究报告生成完成",
                raw_data={
                    "full_text_length": len(report_text),
                    "citation_count": len(all_citations),
                    "search_rounds": max(search_rounds, 1),
                }
            )

        except DashScopeException as e:
            logger.error(f"DashScope API 异常 (深度研究): {e}")
            yield StreamEvent(event_type="error", message=f"API 调用失败: {str(e)}")
        except Exception as e:
            logger.error(f"深度研究阶段异常: {e}")
            yield StreamEvent(event_type="error", message=f"研究过程出错: {str(e)}")

    # ============================================================
    # 内部方法
    # ============================================================

    def _build_research_messages(
        self,
        topic: str,
        focus_areas: Optional[list[str]],
        user_reply: str,
        clarification,
    ) -> list[dict[str, str]]:
        """构建 Qwen-Deep-Research 第二步需要的对话历史。"""
        original_request = topic
        if focus_areas:
            original_request += f"\n重点关注领域：{', '.join(focus_areas)}"

        assistant_question = ""
        if clarification and hasattr(clarification, "question"):
            assistant_question = clarification.question

        focused_reply = user_reply or "请根据你的专业判断确定研究重点。"
        focused_reply += (
            "\n\n请执行深入研究并输出中文 Markdown 报告，"
            "优先聚焦工程落地、技术栈、架构模式、部署成本、风险与参考来源。"
        )

        return [
            {"role": "user", "content": original_request},
            {"role": "assistant", "content": assistant_question},
            {"role": "user", "content": focused_reply},
        ]

    def _parse_clarification_response(self, response: str) -> tuple[str, list[str]]:
        """
        解析模型的反问响应。

        提取反问问题和建议的聚焦方向。
        返回 (question, suggestions) 元组。
        """
        question = response.strip()
        suggestions = []

        # 尝试从响应中提取建议方向
        lines = response.split("\n")
        suggestion_keywords = ["建议", "方向", "推荐", "关注", "可选", "例如"]

        for i, line in enumerate(lines):
            line_stripped = line.strip()
            # 检查是否包含建议关键词
            if any(kw in line_stripped for kw in suggestion_keywords):
                # 提取该行及后续列表项
                suggestions.append(line_stripped.lstrip("0123456789.、- "))

                # 检查后续行是否有列表项
                for j in range(i + 1, min(i + 6, len(lines))):
                    next_line = lines[j].strip()
                    if next_line and (
                        next_line[0] in "0123456789-" or
                        next_line.startswith("- ") or
                        next_line.startswith("* ")
                    ):
                        suggestions.append(next_line.lstrip("0123456789.、-* "))

        # 如果没有提取到明确建议，使用整个回复作为问题
        if not question:
            question = response.strip()

        # 限制建议数量
        suggestions = suggestions[:5]

        return question, suggestions

    async def _call_dashscope_async(
        self,
        prompt: str,
        system_prompt: str = "",
    ) -> Optional[str]:
        """
        异步调用 DashScope API（非流式）。

        使用 qwen-deep-research 模型进行单次问答。
        注意：官方 SDK 主要支持流式输出，此方法通过
        聚合流式响应来模拟非流式调用。
        """
        full_response = ""
        try:
            async for chunk_text in self._call_dashscope_stream_async(
                prompt=prompt,
                system_prompt=system_prompt,
            ):
                full_response += chunk_text
            return full_response if full_response else None
        except Exception:
            raise

    async def _call_dashscope_stream_async(
        self,
        prompt: str = None,
        system_prompt: str = "",
        messages: list[dict[str, str]] = None,
    ):
        """
        异步流式调用 DashScope API。

        使用 Generation.call 通过 qwen-deep-research 模型
        进行多轮联网搜索和报告生成。

        注意：
        - qwen-deep-research 模型只支持流式输出 (stream=True)
        - 必须使用华北2（北京）地域的 API Key
        - 模型上下文: 1M tokens，最大输出: 32,768 tokens
        """
        try:
            # 使用 DashScope 模型 API 调用 qwen-deep-research。
            # qwen-deep-research 是模型名，不是百炼应用 app_id。
            dashscope.base_http_api_url = settings.dashscope_base_http_api_url

            if messages is None:
                # Qwen-Deep-Research 官方接口使用 messages。第一步反问确认是单轮 user 消息。
                full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
                messages = [{"role": "user", "content": full_prompt}]

            # 在同步线程池中运行阻塞的 SDK 调用
            loop = asyncio.get_event_loop()

            # 使用 run_in_executor 将阻塞 SDK 调用转为异步
            response_generator = await loop.run_in_executor(
                None,
                lambda: dashscope.Generation.call(
                    api_key=settings.DASHSCOPE_API_KEY,
                    model=settings.MODEL_NAME,
                    messages=messages,
                    stream=True,
                )
            )

            # 处理流式响应
            for chunk in response_generator:
                if chunk.status_code == HTTPStatus.OK:
                    text = self._extract_stream_content(chunk)
                    if text:
                        yield text
                else:
                    error_msg = (
                        f"DashScope API 错误: "
                        f"status_code={chunk.status_code}, "
                        f"message={getattr(chunk, 'message', 'Unknown')}"
                    )
                    logger.error(error_msg)
                    raise RuntimeError(error_msg)

        except DashScopeException:
            raise
        except Exception as e:
            logger.error(f"DashScope 流式调用异常: {e}")
            raise

    @staticmethod
    def _extract_stream_content(chunk) -> str:
        """从 DashScope Generation 流式响应中提取文本增量。"""
        if not hasattr(chunk, "output") or not chunk.output:
            return ""

        output = chunk.output
        if isinstance(output, dict):
            message = output.get("message") or {}
            if isinstance(message, dict):
                return message.get("content", "") or ""
            text = output.get("text", "")
            return text or ""

        if hasattr(output, "message") and output.message:
            message = output.message
            if isinstance(message, dict):
                return message.get("content", "") or ""
            if hasattr(message, "content"):
                return message.content or ""

        if hasattr(output, "text") and output.text:
            return output.text

        return ""
