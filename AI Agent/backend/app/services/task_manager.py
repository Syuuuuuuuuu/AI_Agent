"""
任务生命周期管理器
------------------
负责调研任务的全生命周期管理：
- 任务创建与状态追踪
- 异步执行 Agent 调研流程
- 任务查询与过期清理
"""

import uuid
import asyncio
import threading
from datetime import datetime, timezone, timedelta
from typing import Optional

from app.models.schemas import (
    TaskStatus, ProgressPhase, TaskInfo,
    ResearchRequest, ClarifyReplyRequest,
    ResearchResult, ResearchProgress,
    ClarificationInfo, Citation,
)
from app.agent.qwen_research_agent import QwenDeepResearchAgent
from app.agent.response_processor import ResponseProcessor
from app.utils.config import settings
from app.utils.logger import logger


class TaskManager:
    """
    任务管理器

    线程安全的内存存储，管理所有调研任务的生命周期。
    支持异步 Agent 执行和状态实时更新。
    """

    def __init__(self):
        self._tasks: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._agent: Optional[QwenDeepResearchAgent] = None
        self._processor = ResponseProcessor()

        # 启动过期清理定时器
        self._start_cleanup_timer()

    def _get_agent(self) -> QwenDeepResearchAgent:
        """获取或初始化Agent实例（延迟初始化）"""
        if self._agent is None:
            self._agent = QwenDeepResearchAgent()
        return self._agent

    def _start_cleanup_timer(self):
        """启动过期任务清理的定时器"""
        def cleanup_loop():
            while True:
                threading.Event().wait(300)  # 每5分钟清理一次
                self._cleanup_expired_tasks()

        cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True)
        cleanup_thread.start()

    def _cleanup_expired_tasks(self):
        """清理过期的任务"""
        now = datetime.now(timezone.utc)
        with self._lock:
            expired_ids = []
            for task_id, task_data in self._tasks.items():
                updated = task_data.get("updated_at")
                if updated:
                    age = (now - updated).total_seconds()
                    if age > settings.TASK_TTL:
                        expired_ids.append(task_id)

            for task_id in expired_ids:
                del self._tasks[task_id]
                logger.info(f"清理过期任务: {task_id}")

    def create_task(self, request: ResearchRequest) -> str:
        """
        创建新的调研任务。

        初始化任务数据结构，并异步启动 Agent 调研流程。
        返回任务ID。
        """
        task_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        task_data = {
            "task_id": task_id,
            "topic": request.topic,
            "focus_areas": request.focus_areas or [],
            "max_search_rounds": request.max_search_rounds or settings.MAX_SEARCH_ROUNDS,
            "status": TaskStatus.PENDING,
            "progress": ResearchProgress(
                phase=ProgressPhase.PLANNING,
                message="任务已创建，准备开始研究",
            ),
            "clarification": None,
            "result": None,
            "error_message": None,
            "created_at": now,
            "updated_at": now,
        }

        with self._lock:
            self._tasks[task_id] = task_data

        # 异步启动调研流程
        asyncio.create_task(self._execute_research(task_id))

        logger.info(f"任务已创建: {task_id}, 课题: {request.topic}")
        return task_id

    async def _execute_research(self, task_id: str):
        """
        执行调研任务的核心流程。

        Step 1: 模型反问确认研究方向
        Step 2: 收集用户回复后 → 执行深度研究 → 生成报告
        """
        try:
            task = self._get_task(task_id)
            if not task:
                return

            topic = task["topic"]
            focus_areas = task.get("focus_areas", [])
            max_rounds = task.get("max_search_rounds", settings.MAX_SEARCH_ROUNDS)

            # ============================================
            # Step 1: 反问确认
            # ============================================
            self._update_task(task_id, status=TaskStatus.CLARIFYING)
            self._update_progress(
                task_id,
                phase=ProgressPhase.PLANNING,
                message="正在分析课题，生成研究方向确认问题...",
            )

            agent = self._get_agent()
            clarification = await agent.ask_clarification(topic, focus_areas)

            if clarification:
                self._update_task(
                    task_id,
                    status=TaskStatus.AWAITING_REPLY,
                    clarification=clarification,
                )
                self._update_progress(
                    task_id,
                    phase=ProgressPhase.PLANNING,
                    message="等待用户确认研究方向",
                    detail={"question": clarification.question},
                )
                return  # 等待用户回复

            # 如果模型没有反问（罕见情况），直接进行研究
            logger.info(f"模型未反问，直接进入深度研究: {task_id}")
            await self._perform_deep_research(task_id, topic, focus_areas, max_rounds)

        except Exception as e:
            logger.error(f"任务执行异常 [{task_id}]: {e}")
            self._update_task(
                task_id,
                status=TaskStatus.FAILED,
                error_message=str(e),
            )

    async def reply_clarification(
        self,
        task_id: str,
        reply_request: ClarifyReplyRequest,
    ):
        """
        处理用户对模型反问的回复。

        收到用户聚焦方向后，进入 Step 2 执行深度研究。
        """
        task = self._get_task(task_id)
        if not task:
            raise ValueError(f"任务不存在: {task_id}")

        if task["status"] != TaskStatus.AWAITING_REPLY:
            raise ValueError(
                f"任务状态不正确: {task['status']}，"
                f"期望状态: {TaskStatus.AWAITING_REPLY}"
            )

        # 异步启动深度研究
        asyncio.create_task(
            self._perform_deep_research_with_reply(task_id, reply_request.reply)
        )

    async def _perform_deep_research_with_reply(
        self,
        task_id: str,
        user_reply: str,
    ):
        """携带用户回复执行深度研究"""
        task = self._get_task(task_id)
        if not task:
            return

        topic = task["topic"]
        focus_areas = task.get("focus_areas", [])
        max_rounds = task.get("max_search_rounds", settings.MAX_SEARCH_ROUNDS)
        clarification = task.get("clarification")

        await self._perform_deep_research(
            task_id, topic, focus_areas, max_rounds,
            user_reply=user_reply,
            clarification=clarification,
        )

    async def _perform_deep_research(
        self,
        task_id: str,
        topic: str,
        focus_areas: list[str],
        max_rounds: int,
        user_reply: str = "",
        clarification=None,
    ):
        """
        执行深度研究并生成报告（Agent Step 2）。

        调用 Qwen-Deep-Research 模型，支持多轮联网搜索和
        结构化报告生成。通过流式处理实时更新进度。
        """
        try:
            task = self._get_task(task_id)
            if not task:
                logger.warning(f"深度研究任务不存在: {task_id}")
                return
            task_created_at = task["created_at"]

            self._update_task(task_id, status=TaskStatus.RESEARCHING)
            self._update_progress(
                task_id,
                phase=ProgressPhase.SEARCHING,
                message="开始联网搜索...",
            )

            agent = self._get_agent()

            # 累积完整报告文本
            full_report = ""
            citations: list[Citation] = []
            search_rounds = 0

            # 流式执行深度研究
            async for event in agent.deep_research_stream(
                topic=topic,
                focus_areas=focus_areas,
                user_reply=user_reply,
                clarification=clarification,
                max_rounds=max_rounds,
            ):
                if event.event_type == "progress":
                    self._update_progress(
                        task_id,
                        phase=event.phase,
                        message=event.message,
                    )

                elif event.event_type == "text":
                    full_report += event.text_delta

                elif event.event_type == "citation":
                    citations.append(event.citation)

                elif event.event_type == "done":
                    search_rounds = event.raw_data.get("search_rounds", max_rounds)

                elif event.event_type == "error":
                    raise Exception(event.message)

            # 从报告文本中解析详细的引用信息
            detailed_citations = self._processor.parse_citation_details(full_report)
            if detailed_citations:
                citations = [
                    Citation(
                        index=c["index"],
                        title=c["title"],
                        url=c["url"],
                        snippet=c.get("snippet", ""),
                    )
                    for c in detailed_citations
                ]

            # 构建研究结果
            now = datetime.now(timezone.utc)
            result = ResearchResult(
                task_id=task_id,
                topic=topic,
                report=full_report.strip(),
                citations=citations,
                search_rounds=search_rounds,
                created_at=task_created_at.isoformat(),
                completed_at=now.isoformat(),
            )

            self._update_task(
                task_id,
                status=TaskStatus.COMPLETED,
                result=result,
            )
            self._update_progress(
                task_id,
                phase=ProgressPhase.COMPLETED,
                message=f"研究完成：共执行 {search_rounds} 轮搜索，"
                         f"引用 {len(citations)} 个来源",
            )

            logger.info(
                f"任务完成: {task_id}, "
                f"搜索轮数: {search_rounds}, "
                f"引用数: {len(citations)}, "
                f"报告长度: {len(full_report)} 字符"
            )

        except Exception as e:
            logger.error(f"深度研究异常 [{task_id}]: {e}")
            self._update_task(
                task_id,
                status=TaskStatus.FAILED,
                error_message=str(e),
            )

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        """获取任务完整信息"""
        task_data = self._get_task(task_id)
        if not task_data:
            return None

        return TaskInfo(
            task_id=task_data["task_id"],
            topic=task_data["topic"],
            status=task_data["status"],
            progress=task_data.get("progress"),
            clarification=task_data.get("clarification"),
            result=task_data.get("result"),
            error_message=task_data.get("error_message"),
            created_at=task_data["created_at"].isoformat(),
            updated_at=task_data["updated_at"].isoformat(),
        )

    def list_tasks(self, limit: int = 20) -> list[TaskInfo]:
        """列出最近的任务"""
        with self._lock:
            tasks = sorted(
                self._tasks.values(),
                key=lambda t: t["created_at"],
                reverse=True,
            )[:limit]
        return [
            TaskInfo(
                task_id=t["task_id"],
                topic=t["topic"],
                status=t["status"],
                progress=t.get("progress"),
                clarification=t.get("clarification"),
                result=t.get("result"),
                error_message=t.get("error_message"),
                created_at=t["created_at"].isoformat(),
                updated_at=t["updated_at"].isoformat(),
            )
            for t in tasks
        ]

    # ============================================================
    # 内部辅助方法
    # ============================================================

    def _get_task(self, task_id: str) -> Optional[dict]:
        """线程安全地获取任务数据"""
        with self._lock:
            return self._tasks.get(task_id)

    def _update_task(self, task_id: str, **kwargs):
        """线程安全地更新任务字段"""
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].update(kwargs)
                self._tasks[task_id]["updated_at"] = datetime.now(timezone.utc)

    def _update_progress(
        self,
        task_id: str,
        phase: ProgressPhase,
        message: str,
        detail: dict = None,
    ):
        """更新任务进度"""
        progress = ResearchProgress(phase=phase, message=message, detail=detail)
        self._update_task(task_id, progress=progress)


# 全局单例
task_manager = TaskManager()
