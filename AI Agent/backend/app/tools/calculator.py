"""
Calculator 工具
--------------
安全的数学表达式计算工具。
用于 Agent 在执行任务过程中需要进行数值计算时调用。
"""

import math
import operator
import re

from app.tools.base import BaseTool, ToolParameter, ToolResult
from app.utils.logger import logger


class CalculatorTool(BaseTool):
    """
    数学表达式计算工具。

    支持基本运算（+、-、*、/、**、%）、括号嵌套、
    以及常见数学函数（sqrt、sin、cos、log、abs 等）。

    安全限制：只允许数学表达式，阻塞任何函数调用或属性访问。
    """

    # 允许的安全操作符和函数
    _SAFE_OPS: dict[str, callable] = {
        "+": operator.add,
        "-": operator.sub,
        "*": operator.mul,
        "/": operator.truediv,
        "**": operator.pow,
        "%": operator.mod,
        "//": operator.floordiv,
    }

    _SAFE_FUNCTIONS: dict[str, callable] = {
        "abs": abs,
        "round": round,
        "min": min,
        "max": max,
        "sum": sum,
        "sqrt": math.sqrt,
        "pow": math.pow,
        "log": math.log,
        "log10": math.log10,
        "log2": math.log2,
        "exp": math.exp,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "pi": lambda: math.pi,
        "e": lambda: math.e,
        "ceil": math.ceil,
        "floor": math.floor,
        "int": int,
        "float": float,
    }

    _DANGEROUS_PATTERN = re.compile(
        r"(__|import|exec|eval|compile|open|write|read|os\.|sys\.|"
        r"subprocess|socket|http|url|request|pathlib|shutil|glob|"
        r"lambda|class\s|def\s)"
    )

    @property
    def name(self) -> str:
        return "calculator"

    @property
    def description(self) -> str:
        return (
            "计算数学表达式的值。支持基本运算（+、-、*、/、**、%）、括号、"
            "以及常见数学函数（sqrt、sin、cos、log、abs、round 等）。"
            "参数 expression: 要计算的数学表达式字符串，例如 '2 + 3 * 4' 或 'sqrt(16) + log(100)'。"
        )

    @property
    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="expression",
                type="string",
                description="数学表达式，如 '2 + 3 * 4'、'sqrt(144)'、'(5 + 3) * 2 / 4'",
                required=True,
            ),
        ]

    async def execute(self, **kwargs) -> ToolResult:
        expression = kwargs.get("expression", "").strip()

        if not expression:
            return ToolResult(success=False, error="表达式不能为空")

        self._increment_call_count()
        logger.info(f"Calculator: '{expression}'")

        try:
            result = self._safe_eval(expression)
            return ToolResult(
                success=True,
                data={
                    "expression": expression,
                    "result": result,
                },
            )
        except ValueError as e:
            logger.warning(f"Calculator 表达式不合法: {e}")
            return ToolResult(success=False, error=str(e))
        except ArithmeticError as e:
            logger.warning(f"Calculator 算术错误: {e}")
            return ToolResult(success=False, error=f"计算错误: {str(e)}")
        except Exception as e:
            logger.error(f"Calculator 异常: {e}")
            return ToolResult(success=False, error=f"计算失败: {str(e)}")

    def _safe_eval(self, expression: str) -> float:
        """
        安全计算表达式。

        使用受限的 eval 环境（白名单函数和变量），
        阻止任意代码执行。
        """
        # 安全检查
        if self._DANGEROUS_PATTERN.search(expression):
            raise ValueError(f"表达式包含不安全的操作: '{expression}'")

        # 仅允许数字、空格、运算符、括号、逗号、点号、字母
        allowed_chars = re.compile(r"^[\d\s+\-*/%().,a-zA-Z_]+$")
        if not allowed_chars.match(expression):
            raise ValueError(f"表达式包含非法字符: '{expression}'")

        # 创建安全的执行环境
        safe_env = {**self._SAFE_FUNCTIONS}
        safe_env["__builtins__"] = {}

        try:
            result = eval(expression, {"__builtins__": {}}, safe_env)
        except NameError as e:
            raise ValueError(f"未知的函数或变量: {e}")
        except SyntaxError as e:
            raise ValueError(f"表达式语法错误: {e}")
        except ZeroDivisionError:
            raise ArithmeticError("除数不能为零")

        # 结果为整数时保持 int 类型
        if isinstance(result, float) and result.is_integer():
            result = int(result)

        return result
