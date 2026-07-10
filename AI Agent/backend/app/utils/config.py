"""
配置管理模块
------------
统一管理所有环境变量和应用配置，支持 .env 文件加载。
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# 加载项目根目录的 .env 文件
# config.py → utils/ → app/ → backend/ → 项目根目录
_project_root = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(_project_root / ".env")


class Settings:
    """应用全局配置"""

    def __init__(self):
        # === DashScope API 配置 ===
        self.DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "").strip()
        self.DASHSCOPE_WORKSPACE_ID: str = os.getenv(
            "DASHSCOPE_WORKSPACE_ID", ""
        ).strip()
        self.DASHSCOPE_BASE_HTTP_API_URL: str = os.getenv(
            "DASHSCOPE_BASE_HTTP_API_URL", ""
        ).strip()

        # === 服务配置 ===
        self.HOST: str = os.getenv("HOST", "0.0.0.0")
        self.PORT: int = int(os.getenv("PORT", "8000"))

        # === 日志配置 ===
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

        # === 任务配置 ===
        self.TASK_TTL: int = int(os.getenv("TASK_TTL", "3600"))  # 任务过期时间（秒）
        self.MAX_SEARCH_ROUNDS: int = 5  # 最大搜索轮数

        # === 模型配置 ===
        self.MODEL_NAME: str = os.getenv("DASHSCOPE_MODEL_NAME", "qwen-deep-research")
        self.MAX_TOKENS: int = 32768

        # === LLM Provider 配置（Agent Loop 使用） ===
        self.LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "dashscope")
        self.LLM_MODEL: str = os.getenv("LLM_MODEL", self.MODEL_NAME)
        self.LLM_API_KEY: str = os.getenv("LLM_API_KEY", self.DASHSCOPE_API_KEY)
        self.LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", self.dashscope_base_http_api_url)

        # === Agent Loop 配置 ===
        self.AGENT_MAX_ITERATIONS: int = int(os.getenv("AGENT_MAX_ITERATIONS", "10"))
        self.AGENT_MAX_TOKENS: int = int(os.getenv("AGENT_MAX_TOKENS", "4096"))
        self.AGENT_TEMPERATURE: float = float(os.getenv("AGENT_TEMPERATURE", "0.7"))

    @property
    def dashscope_base_http_api_url(self) -> str:
        """返回 DashScope 华北2北京地域 API Base URL。"""
        if self.DASHSCOPE_BASE_HTTP_API_URL:
            return self.DASHSCOPE_BASE_HTTP_API_URL.rstrip("/")
        if self.DASHSCOPE_WORKSPACE_ID:
            return (
                f"https://{self.DASHSCOPE_WORKSPACE_ID}"
                ".cn-beijing.maas.aliyuncs.com/api/v1"
            )
        return ""

    @property
    def is_configured(self) -> bool:
        """检查 DashScope 必要配置是否完整。"""
        invalid_keys = {"", "sk-your-api-key-here", "your-api-key-here"}
        return (
            self.DASHSCOPE_API_KEY not in invalid_keys
            and bool(self.dashscope_base_http_api_url)
        )


settings = Settings()
