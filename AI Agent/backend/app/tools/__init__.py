"""
Agent Tools 模块
---------------
提供 Agent 可调用的工具集合。
包含工具注册表、基础类和具体工具实现。
"""

from app.tools.base import BaseTool, ToolParameter, ToolResult
from app.tools.registry import ToolRegistry, tool_registry
from app.tools.web_search import WebSearchTool
from app.tools.web_fetch import WebFetchTool
from app.tools.calculator import CalculatorTool

__all__ = [
    "BaseTool",
    "ToolParameter",
    "ToolResult",
    "ToolRegistry",
    "tool_registry",
    "WebSearchTool",
    "WebFetchTool",
    "CalculatorTool",
]
