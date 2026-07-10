"""
Agent 核心逻辑测试
----------------
测试 QwenDeepResearchAgent 和 ResponseProcessor 的核心功能。
"""

import pytest
from types import SimpleNamespace

from app.agent.response_processor import ResponseProcessor, StreamEvent
from app.agent.qwen_research_agent import QwenDeepResearchAgent
from app.models.schemas import ProgressPhase, Citation


class TestResponseProcessor:
    """流式响应处理器测试"""

    def test_detect_planning_phase(self):
        """测试识别规划阶段"""
        processor = ResponseProcessor()
        phase = processor.detect_phase_from_text("我将从以下几个方面展开研究规划")
        assert phase == ProgressPhase.PLANNING

    def test_detect_searching_phase(self):
        """测试识别搜索阶段"""
        processor = ResponseProcessor()
        phase = processor.detect_phase_from_text("正在搜索相关的最新信息")
        assert phase == ProgressPhase.SEARCHING

    def test_detect_analyzing_phase(self):
        """测试识别分析阶段"""
        processor = ResponseProcessor()
        phase = processor.detect_phase_from_text("正在整合信息并进行分析")
        assert phase == ProgressPhase.ANALYZING

    def test_detect_generating_phase(self):
        """测试识别报告生成阶段"""
        processor = ResponseProcessor()
        phase = processor.detect_phase_from_text("以下是生成的研究报告")
        assert phase == ProgressPhase.GENERATING

    def test_detect_unknown_text(self):
        """测试无法识别的内容返回 None"""
        processor = ResponseProcessor()
        phase = processor.detect_phase_from_text("这是一个普通的文本")
        assert phase is None

    def test_extract_single_citation(self):
        """测试提取单个引用"""
        processor = ResponseProcessor()
        citations = processor.extract_citations("根据研究 [citation:1] 显示")
        assert len(citations) == 1
        assert citations[0].index == 1

    def test_extract_multiple_citations(self):
        """测试提取多个引用"""
        processor = ResponseProcessor()
        text = "有研究表明 [citation:1] 然而 [citation:3] 证实了"
        citations = processor.extract_citations(text)
        assert len(citations) == 2
        indices = [c.index for c in citations]
        assert 1 in indices
        assert 3 in indices

    def test_extract_comma_separated_citations(self):
        """测试提取逗号分隔的引用"""
        processor = ResponseProcessor()
        citations = processor.extract_citations("见 [citation:2,3,5]")
        assert len(citations) == 3
        indices = [c.index for c in citations]
        assert indices == [2, 3, 5]

    def test_extract_no_citations(self):
        """测试无引用的文本"""
        processor = ResponseProcessor()
        citations = processor.extract_citations("这是一段没有任何引用的文本")
        assert len(citations) == 0

    def test_parse_citation_details(self):
        """测试解析引用详细信息"""
        processor = ResponseProcessor()
        text = """
        [1] Deep Learning Review 2026 - https://arxiv.org/abs/2601.00001
        [2] AI Trends Report - https://example.com/report
        [3] Some Paper Title
        """
        details = processor.parse_citation_details(text)
        assert len(details) == 3
        assert details[0]["index"] == 1
        assert details[0]["url"] == "https://arxiv.org/abs/2601.00001"
        assert details[2]["url"] == ""


class TestStreamEvent:
    """流式事件测试"""

    def test_progress_event(self):
        """测试进度事件"""
        event = StreamEvent(
            event_type="progress",
            phase=ProgressPhase.SEARCHING,
            message="正在搜索中...",
        )
        assert event.event_type == "progress"
        assert event.phase == ProgressPhase.SEARCHING
        assert event.message == "正在搜索中..."

    def test_text_event(self):
        """测试文本事件"""
        event = StreamEvent(
            event_type="text",
            text_delta="这是一段增量文本",
        )
        assert event.event_type == "text"
        assert event.text_delta == "这是一段增量文本"

    def test_citation_event(self):
        """测试引用事件"""
        citation = Citation(index=1, title="测试来源", url="https://example.com")
        event = StreamEvent(
            event_type="citation",
            citation=citation,
        )
        assert event.event_type == "citation"
        assert event.citation.index == 1

    def test_error_event(self):
        """测试错误事件"""
        event = StreamEvent(
            event_type="error",
            message="API 调用超时",
        )
        assert event.event_type == "error"
        assert "超时" in event.message


class TestQwenDeepResearchAgent:
    """DashScope 调用方式测试"""

    @pytest.mark.asyncio
    async def test_stream_call_uses_generation_api_with_model_name(self, monkeypatch):
        """qwen-deep-research 是模型名，必须通过 Generation.call 调用。"""
        import app.agent.qwen_research_agent as agent_module

        captured = {}

        def fake_generation_call(**kwargs):
            captured.update(kwargs)
            return iter([
                SimpleNamespace(
                    status_code=200,
                    output={
                        "message": {
                            "phase": "answer",
                            "content": "请确认研究范围",
                            "extra": {"deep_research": {}},
                            "status": "typing",
                        }
                    },
                )
            ])

        def fail_application_call(**kwargs):
            raise AssertionError("Application.call must not be used for qwen-deep-research")

        monkeypatch.setattr(agent_module.Application, "call", fail_application_call)
        monkeypatch.setattr(agent_module.dashscope.Generation, "call", fake_generation_call)
        monkeypatch.setattr(agent_module.settings, "DASHSCOPE_API_KEY", "sk-real-test-key")
        monkeypatch.setattr(
            agent_module.settings,
            "DASHSCOPE_BASE_HTTP_API_URL",
            "https://llm-test-workspace.cn-beijing.maas.aliyuncs.com/api/v1",
            raising=False,
        )
        monkeypatch.setattr(agent_module.settings, "DASHSCOPE_WORKSPACE_ID", "", raising=False)

        agent = QwenDeepResearchAgent()
        chunks = []

        async for chunk in agent._call_dashscope_stream_async(
            prompt="研究一下人工智能",
            system_prompt="你是研究助手",
        ):
            chunks.append(chunk)

        assert chunks == ["请确认研究范围"]
        assert captured["api_key"] == "sk-real-test-key"
        assert captured["model"] == "qwen-deep-research"
        assert captured["stream"] is True
        assert captured["messages"] == [
            {"role": "user", "content": "你是研究助手\n\n研究一下人工智能"}
        ]
        assert agent_module.dashscope.base_http_api_url == (
            "https://llm-test-workspace.cn-beijing.maas.aliyuncs.com/api/v1"
        )

    @pytest.mark.asyncio
    async def test_deep_research_uses_two_step_message_history(self, monkeypatch):
        """第二步深入研究必须传入 user/assistant/user 对话历史。"""
        import app.agent.qwen_research_agent as agent_module

        captured = {}

        async def fake_call(self, prompt=None, system_prompt="", messages=None):
            captured["prompt"] = prompt
            captured["system_prompt"] = system_prompt
            captured["messages"] = messages
            yield "## 摘要\n这是一份研究报告"

        monkeypatch.setattr(
            agent_module.QwenDeepResearchAgent,
            "_call_dashscope_stream_async",
            fake_call,
        )
        monkeypatch.setattr(agent_module.settings, "DASHSCOPE_API_KEY", "sk-real-test-key")
        monkeypatch.setattr(
            agent_module.settings,
            "DASHSCOPE_BASE_HTTP_API_URL",
            "https://llm-test-workspace.cn-beijing.maas.aliyuncs.com/api/v1",
            raising=False,
        )

        clarification = SimpleNamespace(question="你希望重点研究哪些场景？")
        agent = QwenDeepResearchAgent()
        events = []

        async for event in agent.deep_research_stream(
            topic="研究 AI Agent 工程落地趋势",
            focus_areas=["AI Agent", "RAG"],
            user_reply="聚焦企业内部知识助手和工具调用。",
            clarification=clarification,
            max_rounds=1,
        ):
            events.append(event.event_type)

        assert "done" in events
        assert captured["prompt"] is None
        assert captured["system_prompt"] == ""
        assert captured["messages"] == [
            {
                "role": "user",
                "content": "研究 AI Agent 工程落地趋势\n重点关注领域：AI Agent, RAG",
            },
            {
                "role": "assistant",
                "content": "你希望重点研究哪些场景？",
            },
            {
                "role": "user",
                "content": (
                    "聚焦企业内部知识助手和工具调用。\n\n"
                    "请执行深入研究并输出中文 Markdown 报告，"
                    "优先聚焦工程落地、技术栈、架构模式、部署成本、风险与参考来源。"
                ),
            },
        ]
