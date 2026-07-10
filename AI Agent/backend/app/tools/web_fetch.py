"""
WebFetch 工具
------------
抓取指定 URL 的网页内容并提取纯文本。
用于获取搜索结果中具体页面的详细内容。
"""

import asyncio
import re
from html import unescape
from html.parser import HTMLParser

import aiohttp

from app.tools.base import BaseTool, ToolParameter, ToolResult
from app.utils.logger import logger


class _TextExtractor(HTMLParser):
    """
    HTML 纯文本提取器。

    基于 Python 内置 html.parser，无需第三方库。
    自动跳过 script、style 等非内容标签。
    """

    _SKIP_TAGS = {"script", "style", "noscript", "iframe", "svg", "canvas"}

    def __init__(self):
        super().__init__()
        self._text_parts: list[str] = []
        self._skip_depth: int = 0
        self._in_body: bool = False
        self._body_depth: int = 0

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if tag_lower == "body":
            self._in_body = True
            self._body_depth += 1
        if self._in_body and tag_lower in self._SKIP_TAGS:
            self._skip_depth += 1
        elif self._in_body and tag_lower in ("br", "p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "div", "section", "article"):
            self._text_parts.append("\n")

    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if tag_lower == "body":
            self._body_depth -= 1
            if self._body_depth <= 0:
                self._in_body = False
        if tag_lower in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag_lower in ("p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "div", "br"):
            self._text_parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth > 0:
            return
        text = data.strip()
        if text:
            self._text_parts.append(text)
            self._text_parts.append(" ")

    def get_text(self) -> str:
        raw = "".join(self._text_parts)
        raw = unescape(raw)
        # 压缩多余空白
        raw = re.sub(r"[ \t]{2,}", " ", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        raw = re.sub(r" +\n", "\n", raw)
        raw = re.sub(r"\n +", "\n", raw)
        return raw.strip()


class WebFetchTool(BaseTool):
    """
    网页内容抓取工具。

    获取指定 URL 的 HTML 内容，提取正文纯文本。
    自动去除 script、style 等非内容标签。
    """

    MAX_CONTENT_LENGTH: int = 8000

    @property
    def name(self) -> str:
        return "web_fetch"

    @property
    def description(self) -> str:
        return (
            "获取指定网页 URL 的文本内容。"
            "适用于阅读搜索结果中某篇文章的详细内容。"
            "参数 url: 目标网页的完整 URL（必须以 http:// 或 https:// 开头）。"
        )

    @property
    def parameters(self) -> list[ToolParameter]:
        return [
            ToolParameter(
                name="url",
                type="string",
                description="目标网页的完整 URL，以 http:// 或 https:// 开头",
                required=True,
            ),
        ]

    async def execute(self, **kwargs) -> ToolResult:
        url = kwargs.get("url", "")

        if not url.startswith(("http://", "https://")):
            return ToolResult(success=False, error="URL 必须以 http:// 或 https:// 开头")

        self._increment_call_count()
        logger.info(f"WebFetch: url='{url[:100]}'")

        try:
            content = await self._fetch_and_extract(url)
            return ToolResult(
                success=True,
                data={
                    "url": url,
                    "content": content,
                    "length": len(content),
                },
            )
        except aiohttp.ClientError as e:
            logger.warning(f"WebFetch 网络错误: {e}")
            return ToolResult(success=False, error=f"网络请求失败: {str(e)}")
        except asyncio.TimeoutError:
            return ToolResult(success=False, error="请求超时（20秒）")
        except Exception as e:
            logger.error(f"WebFetch 失败: {e}")
            return ToolResult(success=False, error=f"抓取失败: {str(e)}")

    async def _fetch_and_extract(self, url: str) -> str:
        """获取 URL 并提取正文文本。"""
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=20),
                allow_redirects=True,
                max_redirects=3,
            ) as resp:
                if resp.status != 200:
                    return f"[HTTP {resp.status}: 无法获取页面内容]"
                html = await resp.text()

        extractor = _TextExtractor()
        try:
            extractor.feed(html)
        except Exception:
            pass  # 忽略 HTML 解析错误

        text = extractor.get_text()

        if len(text) > self.MAX_CONTENT_LENGTH:
            text = text[: self.MAX_CONTENT_LENGTH] + "\n\n... [内容已截断]"

        return text or "[未能从页面中提取到有效文本内容]"
