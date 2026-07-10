"""
配置测试
--------
验证 DashScope 运行所需的关键配置。
"""

from app.utils.config import Settings


def test_settings_rejects_placeholder_api_key(monkeypatch):
    """占位 API Key 不能被视为已配置。"""
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-your-api-key-here")
    monkeypatch.setenv("DASHSCOPE_WORKSPACE_ID", "llm-test-workspace")
    monkeypatch.delenv("DASHSCOPE_BASE_HTTP_API_URL", raising=False)

    settings = Settings()

    assert settings.is_configured is False


def test_settings_builds_beijing_workspace_base_url(monkeypatch):
    """仅配置 WorkspaceId 时，自动生成华北2北京地域 DashScope URL。"""
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-real-test-key")
    monkeypatch.setenv("DASHSCOPE_WORKSPACE_ID", "llm-test-workspace")
    monkeypatch.delenv("DASHSCOPE_BASE_HTTP_API_URL", raising=False)

    settings = Settings()

    assert settings.is_configured is True
    assert (
        settings.dashscope_base_http_api_url
        == "https://llm-test-workspace.cn-beijing.maas.aliyuncs.com/api/v1"
    )


def test_settings_prefers_explicit_base_url(monkeypatch):
    """显式 base URL 优先于 WorkspaceId 派生 URL。"""
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-real-test-key")
    monkeypatch.setenv("DASHSCOPE_WORKSPACE_ID", "llm-test-workspace")
    monkeypatch.setenv(
        "DASHSCOPE_BASE_HTTP_API_URL",
        "https://custom-workspace.cn-beijing.maas.aliyuncs.com/api/v1/",
    )

    settings = Settings()

    assert (
        settings.dashscope_base_http_api_url
        == "https://custom-workspace.cn-beijing.maas.aliyuncs.com/api/v1"
    )
