"""问财(同花顺 AI)数据源 — 资讯搜索 + AI 选股。

借鉴 go-stock 的 iwencai 实现:
  - 资讯搜索(gateway search, 无需 API key): 研报/新闻/投资者关系/公告
  - AI 选股(query2data openapi, 需 API key): 自然语言 → 股票列表

用法:
    from src.data.sources.iwencai_client import IwencaiClient
    c = IwencaiClient()
    news = c.search("人工智能 算力", channel="news")
    stocks = c.query_stocks("连续涨停的股票")  # 需 IWENCAI_API_KEY
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# 网关搜索(资讯, 无需 key)
IWENCAI_GATEWAY_URL = "https://www.iwencai.com/gateway/mobilesearch/comprehensive/search"
# OpenAPI(选股, 需 key)
IWENCAI_OPENAPI_URL = "https://openapi.iwencai.com/v1/query2data"

CHANNELS = {
    "news": "新闻",
    "report": "研报",
    "investor": "投资者关系",
    "announcement": "公告",
}

HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://www.iwencai.com/",
}


class IwencaiClient:
    """问财客户端 — 资讯搜索(免 key) + AI 选股(需 key)。"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("IWENCAI_API_KEY")

    # ────────────────────────────────────────────────
    # 资讯搜索(无需 API key)
    # ────────────────────────────────────────────────
    def search(self, query: str, channel: str = "news", size: int = 10) -> list[dict]:
        """资讯搜索(gateway search, 无需 key)。

        Args:
            query: 关键词(如 "人工智能 算力")。
            channel: news/report/investor/announcement。
            size: 返回条数。

        Returns:
            [{channel, title, summary, url, publish_date}, ...]
        """
        if channel == "investor":
            channel = "interact"  # 网关接口把 investor 映射为 interact
        body = {
            "offset": 0, "size": size, "app_id": "wencai_pc",
            "query": query, "channels": [channel], "platform": "pc", "slots": [],
        }
        data = self._post(IWENCAI_GATEWAY_URL, body)
        if data is None:
            return []
        if data.get("status_code") not in (0, None):
            logger.warning("问财搜索返回错误: %s", data.get("status_msg"))
            return []
        return data.get("data", [])

    def search_news(self, query: str, size: int = 10) -> list[dict]:
        return self.search(query, "news", size)

    def search_report(self, query: str, size: int = 10) -> list[dict]:
        return self.search(query, "report", size)

    def search_investor(self, query: str, size: int = 10) -> list[dict]:
        return self.search(query, "investor", size)

    def search_announcement(self, query: str, size: int = 10) -> list[dict]:
        return self.search(query, "announcement", size)

    # ────────────────────────────────────────────────
    # AI 选股(需 API key)
    # ────────────────────────────────────────────────
    def query_stocks(self, query: str, page: int = 1, limit: int = 10) -> Optional[dict]:
        """AI 选股(query2data openapi, 需 IWENCAI_API_KEY)。

        自然语言 → 股票列表。字段为问财中文字段(股票代码/股票简称/最新价/涨跌幅/几天几板等)。

        Args:
            query: 自然语言选股条件(如 "连续涨停的股票"、"市盈率小于10的银行股")。
            page: 页码。
            limit: 每页数量。

        Returns:
            {"status_code": 0, "datas": [...], "code_count": n} 或 None(未配置 key / 失败)。
        """
        if not self.api_key:
            logger.warning("问财 AI 选股需 IWENCAI_API_KEY, 未配置则跳过")
            return None
        body = {
            "query": query, "page": str(page), "limit": str(limit),
            "is_cache": "1", "expand_index": "true",
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Claw-Call-Type": "normal",
            "X-Claw-Skill-Id": "query2data",
            "X-Claw-Skill-Version": "1.0.0",
        }
        data = self._post(IWENCAI_OPENAPI_URL, body, headers=headers)
        if data is None:
            return None
        if data.get("status_code") not in (0, None):
            logger.warning("问财选股返回错误: %s", data.get("status_msg"))
            return None
        return data

    # ────────────────────────────────────────────────
    # 工具
    # ────────────────────────────────────────────────
    @staticmethod
    def _post(url: str, body: dict, headers: Optional[dict] = None) -> Optional[dict]:
        req_headers = dict(HEADERS)
        if headers:
            req_headers.update(headers)
        req = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"), headers=req_headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            logger.warning("问财请求失败 %s: %s", url, e)
            return None
