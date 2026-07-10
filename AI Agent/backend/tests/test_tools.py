"""
工具模块测试
-----------
测试 ToolRegistry、BaseTool 和各个具体工具。
"""

import pytest
import asyncio

from app.tools.base import BaseTool, ToolParameter, ToolResult
from app.tools.registry import ToolRegistry
from app.tools.calculator import CalculatorTool
from app.tools.web_search import WebSearchTool
from app.tools.web_fetch import WebFetchTool


class TestToolParameter:
    def test_parameter_creation(self):
        p = ToolParameter(name="query", type="string", description="搜索关键词", required=True)
        assert p.name == "query"
        assert p.type == "string"
        assert p.required is True

    def test_parameter_with_default(self):
        p = ToolParameter(name="limit", type="integer", default=10, required=False)
        assert p.default == 10
        assert p.required is False


class TestToolResult:
    def test_success_result(self):
        result = ToolResult(success=True, data={"answer": 42})
        assert result.success is True
        assert result.data["answer"] == 42
        assert result.error == ""

    def test_failure_result(self):
        result = ToolResult(success=False, error="Something went wrong")
        assert result.success is False
        assert "wrong" in result.error


class TestToolRegistry:
    def test_register_tool(self):
        registry = ToolRegistry()
        calc = CalculatorTool()
        registry.register(calc)
        assert "calculator" in registry
        assert registry.get("calculator") is calc

    def test_register_duplicate(self):
        registry = ToolRegistry()
        calc1 = CalculatorTool()
        calc2 = CalculatorTool()
        registry.register(calc1)
        registry.register(calc2)  # should overwrite
        assert len(registry) == 1

    def test_unregister(self):
        registry = ToolRegistry()
        calc = CalculatorTool()
        registry.register(calc)
        assert registry.unregister("calculator")
        assert "calculator" not in registry
        assert not registry.unregister("nonexistent")

    def test_list_tools(self):
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        registry.register(WebSearchTool())
        names = registry.list_tools()
        assert "calculator" in names
        assert "web_search" in names

    def test_get_openai_functions(self):
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        functions = registry.get_openai_functions()
        assert len(functions) == 1
        func = functions[0]
        assert func["type"] == "function"
        assert func["function"]["name"] == "calculator"

    def test_get_tools_prompt(self):
        registry = ToolRegistry()
        registry.register(CalculatorTool())
        prompt = registry.get_tools_prompt()
        assert "calculator" in prompt
        assert "可用工具" in prompt  # header

    def test_empty_registry_prompt(self):
        registry = ToolRegistry()
        assert registry.get_tools_prompt() == ""

    def test_call_stats(self):
        registry = ToolRegistry()
        calc = CalculatorTool()
        registry.register(calc)
        stats = registry.get_call_stats()
        assert stats["calculator"] == 0

    def test_reset_stats(self):
        registry = ToolRegistry()
        calc = CalculatorTool()
        registry.register(calc)
        calc._increment_call_count()
        registry.reset_stats()
        assert registry.get_call_stats()["calculator"] == 0


class TestCalculatorTool:
    def test_basic_arithmetic(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression="2 + 3 * 4"))
        assert result.success
        assert result.data["result"] == 14

    def test_parentheses(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression="(2 + 3) * 4"))
        assert result.success
        assert result.data["result"] == 20

    def test_sqrt(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression="sqrt(144)"))
        assert result.success
        assert result.data["result"] == 12.0

    def test_combined_functions(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression="sqrt(16) + abs(-5)"))
        assert result.success
        assert result.data["result"] == 9.0

    def test_empty_expression(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression=""))
        assert not result.success
        assert "不能为空" in result.error

    def test_dangerous_input(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression="__import__('os')"))
        assert not result.success

    def test_invalid_syntax(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression="2 + * 3"))
        assert not result.success

    def test_division_by_zero(self):
        calc = CalculatorTool()
        result = asyncio.run(calc.execute(expression="1 / 0"))
        assert not result.success
        assert "零" in result.error

    def test_to_openai_function(self):
        calc = CalculatorTool()
        func = calc.to_openai_function()
        assert func["function"]["name"] == "calculator"
        assert len(func["function"]["parameters"]["required"]) == 1

    def test_call_count(self):
        calc = CalculatorTool()
        assert calc.call_count == 0
        asyncio.run(calc.execute(expression="1+1"))
        assert calc.call_count == 1


class TestWebSearchTool:
    def test_tool_metadata(self):
        ws = WebSearchTool()
        assert ws.name == "web_search"
        assert len(ws.parameters) == 2
        assert ws.parameters[0].name == "query"
        assert ws.parameters[1].name == "max_results"

    def test_empty_query(self):
        ws = WebSearchTool()
        result = asyncio.run(ws.execute(query=""))
        assert not result.success
        assert "不能为空" in result.error

    def test_to_prompt_description(self):
        ws = WebSearchTool()
        desc = ws.to_prompt_description()
        assert "web_search" in desc
        assert "query" in desc


class TestWebFetchTool:
    def test_tool_metadata(self):
        wf = WebFetchTool()
        assert wf.name == "web_fetch"
        assert len(wf.parameters) == 1

    def test_invalid_url(self):
        wf = WebFetchTool()
        result = asyncio.run(wf.execute(url="not-a-url"))
        assert not result.success
        assert "http" in result.error.lower()

    def test_to_openai_function(self):
        wf = WebFetchTool()
        func = wf.to_openai_function()
        assert func["function"]["name"] == "web_fetch"
