"""
日志配置模块
----------
基于 loguru 的统一日志管理。
"""

import sys
from loguru import logger
from app.utils.config import settings

# 移除默认的 handler
logger.remove()

# 添加控制台输出
logger.add(
    sys.stdout,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    ),
    level=settings.LOG_LEVEL,
    colorize=True,
)

# 添加文件输出
logger.add(
    "logs/deep_research_{time:YYYY-MM-DD}.log",
    format=(
        "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
        "process:{process} | thread:{thread} | "
        "{name}:{function}:{line} | {message}"
    ),
    level="DEBUG",
    rotation="00:00",  # 每天午夜轮转
    retention="30 days",
    compression="zip",
    encoding="utf-8",
)

__all__ = ["logger"]
