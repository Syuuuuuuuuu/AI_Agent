"""
WebSearch 工具
-------------
通过 HTTP 调用搜索引擎 API 执行网络搜索。
支持自定义搜索引擎后端（默认使用 DuckDuckGo 免费 API）。
"""

import json
from typing import Any
from urllib.parse import urlencode

import aiohttp

from app.tools.base import BaseTool, ToolParameter, ToolResult
from app.utils.logger import logger


class WebSearchTool(BaseTool):
    """
    网络搜索工具。

    使用 DuckDuckGo Instant Answer API 或可配置的搜索后端
    进行关键词搜索，返回相关网页的标题、URL 和摘要。
    """

    @property
    def name(self) -> str:
        return "web_search"

    @property
    def description(self) -> str:
        return (
            "在互联网上搜索指定关键词的最新信息。"
            "返回相关网页的标题、URL 和内容摘要。"
            "适用于获取实时信息、新闻、技术文档等。"
            "参数 query: 搜索关键词或问题。"
            "参数 max_results: 最大返回结果数，默认 5，范围 1-10。"
        )

    @property
    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="query",
                type="string",
                description="搜索关键词或问题，使用简洁的关键词组合效果最佳",
                required=True,
            ),
            ToolParameter(
                name="max_results",
                type="integer",
                description="最大返回结果数（1-10），默认 5",
                required=False,
                default=5,
            ),
        ]

    async def execute(self, **kwargs) -> ToolResult:
        query = kwargs.get("query", "")
        max_results = min(max(int(kwargs.get("max_results", 5)), 1), 10)

        if not query.strip():
            return ToolResult(success=False, error="搜索关键词不能为空")

        self._increment_call_count()
        logger.info(f"WebSearch: query='{query[:80]}...', max_results={max_results}")

        try:
            results = await self._search_duckduckgo(query, max_results)
            return ToolResult(
                success=True,
                data={
                    "results": results,
                    "query": query,
                    "total": len(results),
                },
            )
        except Exception as e:
            logger.error(f"WebSearch 失败: {e}")
            return ToolResult(
                success=False,
                error=f"搜索执行失败: {str(e)}",
                data={"results": [], "query": query, "total": 0},
            )

    async def _search_duckduckgo(
        self, query: str, max_results: int
    ) -> list[dict[str, Any]]:
        """
        通过 DuckDuckGo HTML API (非官方) 执行搜索。

        使用 DuckDuckGo 的 lite 版本避免 JS 渲染依赖。
        """
        encoded_query = urlencode({"q": query})
        url = f"https://lite.duckduckgo.com/lite/?{encoded_query}"

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status != 200:
                    logger.warning(f"DuckDuckGo 返回状态码: {resp.status}")
                    return []

                html = await resp.text()
                results = self._parse_duckduckgo_lite(html)

        return results[:max_results]

    @staticmethod
    def _parse_duckduckgo_lite(html: str) -> list[dict[str, Any]]:
        """解析 DuckDuckGo Lite 的 HTML 结果。"""
        import re
        from html import unescape

        results = []
        # 匹配结果链接和描述
        # DuckDuckGo Lite 的结构: <a rel="nofollow" href="...">title</a><span>snippet</span>
        link_pattern = re.compile(
            r'<a[^>]*href="([^"]*)"[^>]*class="[^"]*result-link[^"]*"[^>]*>(.*?)</a>',
            re.DOTALL | re.IGNORECASE,
        )
        snippet_pattern = re.compile(
            r'<td[^>]*class="result-snippet"[^>]*>(.*?)</td>',
            re.DOTALL | re.IGNORECASE,
        )

        links = link_pattern.findall(html)
        snippets = snippet_pattern.findall(html)

        for i, (url, title) in enumerate(links):
            title_clean = unescape(re.sub(r"<[^>]+>", "", title)).strip()
            if not title_clean or not url.startswith("http"):
                continue

            snippet = ""
            if i < len(snippets):
                snippet = unescape(re.sub(r"<[^>]+>", "", snippets[i])).strip()

            results.append({
                "title": title_clean,
                "url": url,
                "snippet": snippet[:300] if snippet else "",
                "index": len(results) + 1,
            })

        return results
