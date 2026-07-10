"""
Base Tool 抽象类
---------------
定义 Agent 可调用工具的统一接口。
每个工具封装一个原子能力（搜索、抓取、计算等），
Agent 在决策循环中选择并调用工具。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ToolParameter:
    """工具参数定义"""

    name: str
    type: str = "string"  # string, integer, number, boolean
    description: str = ""
    required: bool = True
    default: Any = None
    enum: Optional[list[str]] = None


@dataclass
class ToolResult:
    """工具调用结果"""

    success: bool
    data: Any = None
    error: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseTool(ABC):
    """
    Agent 工具基类。

    子类需要实现:
    - name: 工具唯一名称（kebab-case）
    - description: 工具用途描述（会被注入到 LLM system prompt）
    - parameters: 工具参数列表
    - execute: 执行工具逻辑
    """

    def __init__(self):
        self._call_count: int = 0

    @property
    @abstractmethod
    def name(self) -> str:
        """工具名称，用于 Agent 识别和调用"""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """工具用途描述，注入 LLM system prompt"""
        ...

    @property
    @abstractmethod
    def parameters(self) -> list[ToolParameter]:
        """工具参数定义列表"""
        ...

    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        """
        执行工具逻辑。

        参数通过 **kwargs 传入，与 parameters 定义对应。
        返回 ToolResult 表示执行成功或失败。
        """
        ...

    @property
    def call_count(self) -> int:
        """工具被调用的次数"""
        return self._call_count

    def _increment_call_count(self):
        self._call_count += 1

    def to_openai_function(self) -> dict:
        """将工具转换为 OpenAI function-calling 格式"""
        properties = {}
        required = []
        for param in self.parameters:
            prop_def: dict[str, Any] = {
                "type": param.type,
                "description": param.description,
            }
            if param.enum:
                prop_def["enum"] = param.enum
            if param.default is not None:
                prop_def["default"] = param.default
            properties[param.name] = prop_def
            if param.required:
                required.append(param.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }

    def to_prompt_description(self) -> str:
        """将工具描述转为提示词文本（用于不支持 function-calling 的模型）"""
        param_lines = []
        for p in self.parameters:
            req = "(必填)" if p.required else "(可选)"
            param_lines.append(f"    - {p.name}: {p.type} {req} — {p.description}")
        params_text = "\n".join(param_lines) if param_lines else "    无参数"
        return f"工具: {self.name}\n描述: {self.description}\n参数:\n{params_text}"
