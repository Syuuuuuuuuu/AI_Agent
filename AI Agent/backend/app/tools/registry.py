"""
Tool Registry — 工具注册中心
----------------------------
管理所有可用工具的注册、查找和 schema 导出。
Agent 通过 Registry 发现和调用工具。
"""

from typing import Optional

from app.tools.base import BaseTool
from app.utils.logger import logger


class ToolRegistry:
    """
    工具注册中心（单例模式）。

    职责:
    - 注册/注销工具
    - 按名称查找工具
    - 导出所有工具的 OpenAI function-calling schema
    - 导出所有工具的自然语言描述（用于不支持 function-calling 的模型）
    """

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    # ── 注册与管理 ──────────────────────────────────────────

    def register(self, tool: BaseTool) -> None:
        """注册一个工具"""
        if tool.name in self._tools:
            logger.warning(f"工具 '{tool.name}' 已存在，将被覆盖")
        self._tools[tool.name] = tool
        logger.info(f"工具已注册: {tool.name} ({tool.__class__.__name__})")

    def unregister(self, name: str) -> bool:
        """注销一个工具，返回是否成功"""
        if name in self._tools:
            del self._tools[name]
            logger.info(f"工具已注销: {name}")
            return True
        return False

    def get(self, name: str) -> Optional[BaseTool]:
        """按名称获取工具实例"""
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        """列出所有已注册工具的名称"""
        return list(self._tools.keys())

    # ── Schema 导出 ─────────────────────────────────────────

    def get_openai_functions(self) -> list[dict]:
        """
        导出所有工具为 OpenAI function-calling 格式。
        可直接作为 Chat Completions API 的 tools 参数。
        """
        return [tool.to_openai_function() for tool in self._tools.values()]

    def get_tools_prompt(self) -> str:
        """
        导出所有工具的自然语言描述。
        用于不支持原生 function-calling 的模型
        （如 qwen-deep-research），将其注入 system prompt。
        """
        if not self._tools:
            return ""

        descriptions = [tool.to_prompt_description() for tool in self._tools.values()]
        return (
            "## 可用工具\n\n"
            "你可以调用以下工具来完成任务。调用工具时，"
            "请严格按照以下 JSON 格式输出:\n\n"
            '{"tool_call": {"name": "<工具名>", "arguments": {"<参数>": "<值>"}}}\n\n'
            + "\n\n".join(descriptions)
        )

    # ── 调用统计 ────────────────────────────────────────────

    def get_call_stats(self) -> dict[str, int]:
        """获取各工具的调用次数统计"""
        return {name: tool.call_count for name, tool in self._tools.items()}

    def reset_stats(self):
        """重置所有工具的调用计数"""
        for tool in self._tools.values():
            tool._call_count = 0

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools


# 全局单例
tool_registry = ToolRegistry()
