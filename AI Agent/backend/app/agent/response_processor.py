"""
流式响应处理器
--------------
解析 Qwen-Deep-Research 模型的流式输出，
识别 phase/status 变化，提取研究进度和引用信息。
"""

import re
import json
from typing import AsyncGenerator, Optional
from dataclasses import dataclass, field

from app.models.schemas import ProgressPhase, Citation
from app.utils.logger import logger


@dataclass
class StreamEvent:
    """流式事件"""
    event_type: str  # "progress", "text", "citation", "error", "done"
    phase: Optional[ProgressPhase] = None
    message: str = ""
    text_delta: str = ""
    citation: Optional[Citation] = None
    raw_data: dict = field(default_factory=dict)


class ResponseProcessor:
    """
    Qwen-Deep-Research 流式响应处理器

    解析模型返回的 SSE 流，识别以下关键信号：
    - 研究阶段切换（planning → searching → analyzing → generating）
    - 引用来源（[citation:N] 标记）
    - 报告正文内容
    """

    # 引用标记的正则模式: [citation:1], [citation:2,3] 等
    CITATION_PATTERN = re.compile(r'\[citation:(\d+(?:,\d+)*)\]')

    # 阶段识别关键词映射
    PHASE_KEYWORDS = {
        ProgressPhase.PLANNING: [
            "研究规划", "调研计划", "搜索计划", "research plan",
            "我将从", "计划从", "拟定", "首先", "第一步",
        ],
        ProgressPhase.SEARCHING: [
            "正在搜索", "搜索中", "联网搜索", "searching",
            "查找", "检索", "获取信息", "调用搜索",
        ],
        ProgressPhase.ANALYZING: [
            "分析中", "整合信息", "analyzing", "综合",
            "对比分析", "归纳", "梳理", "总结发现",
        ],
        ProgressPhase.GENERATING: [
            "生成报告", "撰写", "编写", "generating",
            "整理报告", "输出报告", "以下是", "报告如下",
        ],
    }

    def __init__(self):
        self._current_phase: Optional[ProgressPhase] = None
        self._citations: list[Citation] = []
        self._citation_index: int = 0
        self._text_buffer: str = ""

    def detect_phase_from_text(self, text: str) -> Optional[ProgressPhase]:
        """
        从文本内容检测当前研究阶段。

        通过关键词匹配识别模型当前处于哪个研究阶段。
        返回检测到的阶段，如果无法判断则返回 None。
        """
        for phase, keywords in self.PHASE_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    return phase
        return None

    def extract_citations(self, text: str) -> list[Citation]:
        """
        从文本中提取引用来源信息。

        解析 [citation:N] 格式的引用标记，
        返回提取到的引用列表。
        """
        citations = []
        matches = self.CITATION_PATTERN.findall(text)
        for match in matches:
            indices = [int(i.strip()) for i in match.split(",")]
            for idx in indices:
                if not any(c.index == idx for c in citations):
                    citations.append(Citation(
                        index=idx,
                        title=f"来源 {idx}",
                        url="",
                        snippet="",
                    ))
        return citations

    async def process_stream(
        self,
        response_stream
    ) -> AsyncGenerator[StreamEvent, None]:
        """
        处理 DashScope 的流式响应，生成 StreamEvent 序列。

        逐条解析 SSE 消息，识别阶段变化、引用和正文内容。
        """
        self._current_phase = None
        self._citations = []
        full_text = ""

        try:
            async for chunk in response_stream:
                if not hasattr(chunk, 'output'):
                    continue

                output = chunk.output

                # 获取 choices 中的文本增量
                if hasattr(output, 'choices') and output.choices:
                    choice = output.choices[0]
                    delta = choice.message.content if hasattr(choice.message, 'content') else ""
                else:
                    delta = ""

                if not delta:
                    continue

                full_text += delta
                self._text_buffer += delta

                # 检测阶段变化
                detected_phase = self.detect_phase_from_text(delta)
                if detected_phase and detected_phase != self._current_phase:
                    self._current_phase = detected_phase
                    yield StreamEvent(
                        event_type="progress",
                        phase=detected_phase,
                        message=f"进入阶段: {detected_phase.value}",
                    )

                # 提取引用
                new_citations = self.extract_citations(delta)
                for citation in new_citations:
                    yield StreamEvent(
                        event_type="citation",
                        citation=citation,
                    )

                # 输出文本增量
                yield StreamEvent(
                    event_type="text",
                    phase=self._current_phase,
                    text_delta=delta,
                )

            # 流结束
            # 从全文提取所有引用
            all_citations = self.extract_citations(full_text)
            self._citations = all_citations

            yield StreamEvent(
                event_type="done",
                message="研究完成",
                raw_data={
                    "full_text_length": len(full_text),
                    "citation_count": len(all_citations),
                }
            )

        except Exception as e:
            logger.error(f"流式处理异常: {e}")
            yield StreamEvent(
                event_type="error",
                message=str(e),
            )

    async def process_single_chunk(self, chunk_text: str):
        """处理单个文本块，生成 StreamEvent"""
        # 检测阶段变化
        detected_phase = self.detect_phase_from_text(chunk_text)
        if detected_phase and detected_phase != self._current_phase:
            self._current_phase = detected_phase
            yield StreamEvent(
                event_type="progress",
                phase=detected_phase,
                message=f"进入阶段: {detected_phase.value}",
            )

        # 提取引用
        new_citations = self.extract_citations(chunk_text)
        for citation in new_citations:
            yield StreamEvent(
                event_type="citation",
                citation=citation,
            )

        # 输出文本增量
        yield StreamEvent(
            event_type="text",
            phase=self._current_phase,
            text_delta=chunk_text,
        )

    @staticmethod
    def parse_citation_details(text: str) -> list[dict]:
        """
        从报告文本末尾解析详细的引用信息。

        Qwen-Deep-Research 通常在报告末尾附上带标题和 URL 的引用列表。
        此方法尝试解析这些结构化引用。
        """
        citations = []
        # 匹配引用格式: [1] Title - URL
        ref_pattern = re.compile(
            r'\[(\d+)\]\s*(.+?)(?:\s*[-–—]\s*(https?://[^\s]+))?\s*$',
            re.MULTILINE
        )
        for match in ref_pattern.finditer(text):
            citations.append({
                "index": int(match.group(1)),
                "title": match.group(2).strip(),
                "url": match.group(3) or "",
            })
        return citations
