"""
API 端点测试
-----------
测试所有 HTTP API 端点的功能和边界情况。
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, MagicMock

from app.main import app
from app.models.schemas import TaskStatus, HealthResponse


client = TestClient(app)


class TestHealthCheck:
    """健康检查接口测试"""

    def test_health_check_returns_200(self):
        """测试健康检查返回正常状态"""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "0.1.0"
        assert data["model"] == "qwen-deep-research"


class TestCreateResearch:
    """创建调研任务接口测试"""

    @patch("app.main.settings")
    def test_create_research_success(self, mock_settings):
        """测试成功创建调研任务"""
        mock_settings.is_configured = True

        # Mock task_manager 以跳过实际的 Agent 调用
        with patch("app.main.task_manager.create_task") as mock_create:
            mock_create.return_value = "test-task-uuid-12345"

            response = client.post(
                "/api/research",
                json={
                    "topic": "人工智能在2026年的前沿进展",
                    "focus_areas": ["LLM", "多模态"],
                    "max_search_rounds": 5,
                },
            )

            assert response.status_code == 201
            data = response.json()
            assert data["task_id"] == "test-task-uuid-12345"
            assert data["status"] == "pending"
            assert "message" in data

    @patch("app.main.settings")
    def test_create_research_without_api_key(self, mock_settings):
        """测试未配置 API Key 时返回 503"""
        mock_settings.is_configured = False

        response = client.post(
            "/api/research",
            json={"topic": "测试课题"},
        )

        assert response.status_code == 503

    def test_create_research_empty_topic(self):
        """测试空课题返回 422"""
        response = client.post(
            "/api/research",
            json={"topic": ""},
        )
        assert response.status_code == 422

    def test_create_research_topic_too_long(self):
        """测试课题过长返回 422"""
        response = client.post(
            "/api/research",
            json={"topic": "A" * 501},
        )
        assert response.status_code == 422

    def test_create_research_invalid_max_rounds(self):
        """测试无效的搜索轮数返回 422"""
        response = client.post(
            "/api/research",
            json={
                "topic": "测试课题",
                "max_search_rounds": 100,  # 超出上限 10
            },
        )
        assert response.status_code == 422

    def test_create_research_too_many_focus_areas(self):
        """测试过多关注领域返回 422"""
        response = client.post(
            "/api/research",
            json={
                "topic": "测试课题",
                "focus_areas": ["A", "B", "C", "D", "E", "F"],  # 超出上限 5
            },
        )
        assert response.status_code == 422


class TestGetResearchTask:
    """查询任务接口测试"""

    def test_get_nonexistent_task(self):
        """测试查询不存在的任务返回 404"""
        response = client.get("/api/research/nonexistent-id")
        assert response.status_code == 404


class TestClarifyReply:
    """反问回复接口测试"""

    def test_reply_nonexistent_task(self):
        """测试回复不存在的任务返回 404"""
        response = client.post(
            "/api/research/nonexistent-id/clarify",
            json={"reply": "聚焦在LLM方向"},
        )
        # 可能返回 400 (任务不存在) 或 404
        assert response.status_code in (400, 404)
