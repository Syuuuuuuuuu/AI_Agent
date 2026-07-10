"""
任务管理器测试
--------------
验证任务状态查询时的关键字段透传。
"""

from datetime import datetime, timezone

import pytest

from app.agent.response_processor import StreamEvent
from app.models.schemas import ProgressPhase, ResearchProgress, TaskStatus
from app.services.task_manager import TaskManager


def test_get_task_returns_error_message_for_failed_task():
    """失败任务的错误信息必须返回给 API 层，供前端展示。"""
    manager = TaskManager()
    now = datetime.now(timezone.utc)
    manager._tasks["failed-task"] = {
        "task_id": "failed-task",
        "topic": "测试失败任务",
        "status": TaskStatus.FAILED,
        "progress": ResearchProgress(
            phase=ProgressPhase.PLANNING,
            message="测试失败",
        ),
        "clarification": None,
        "result": None,
        "error_message": "DashScope API 错误: status_code=403, message=App access denied.",
        "created_at": now,
        "updated_at": now,
    }

    task = manager.get_task("failed-task")

    assert task is not None
    assert (
        task.error_message
        == "DashScope API 错误: status_code=403, message=App access denied."
    )


@pytest.mark.asyncio
async def test_perform_deep_research_completes_with_existing_task_created_at():
    """深度研究完成时应使用已有任务的 created_at，不能引用未定义变量。"""

    class FakeAgent:
        async def deep_research_stream(self, **kwargs):
            yield StreamEvent(event_type="text", text_delta="## 报告正文\n测试内容")
            yield StreamEvent(
                event_type="done",
                raw_data={"search_rounds": 2},
            )

    manager = TaskManager()
    manager._agent = FakeAgent()
    created_at = datetime.now(timezone.utc)
    manager._tasks["task-1"] = {
        "task_id": "task-1",
        "topic": "测试深度研究",
        "status": TaskStatus.AWAITING_REPLY,
        "progress": ResearchProgress(
            phase=ProgressPhase.PLANNING,
            message="等待用户确认研究方向",
        ),
        "clarification": None,
        "result": None,
        "error_message": None,
        "created_at": created_at,
        "updated_at": created_at,
    }

    await manager._perform_deep_research(
        task_id="task-1",
        topic="测试深度研究",
        focus_areas=[],
        max_rounds=2,
        user_reply="继续",
    )

    task = manager.get_task("task-1")

    assert task is not None
    assert task.status == TaskStatus.COMPLETED
    assert task.result is not None
    assert task.result.created_at == created_at.isoformat()
    assert task.result.search_rounds == 2
