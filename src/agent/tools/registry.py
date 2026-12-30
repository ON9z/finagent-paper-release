"""Function-calling 工具注册表 — 把 src/agent/tools/ 下 5 个查询工具接入 LLM function-calling。

LLM(DeepSeek/Qwen 走 OpenAI 兼容端点)通过 `tools` + `tool_choice="auto"` 请求函数调用,
返回 tool_calls 后由 `ToolRegistry.execute` 落到对应工具函数, 结果回填进对话。

Usage:
    from src.agent.tools.registry import get_tool_registry
    reg = get_tool_registry()
    schemas = reg.schemas(subset=["query_iwencai_stocks", "get_stock_industry"])
    out = reg.execute("get_stock_industry", {"symbol": "300750"})
    # {"ok": True, "result": {"symbol": "300750", "industry": "电力设备"}}
"""

from __future__ import annotations

import json
import threading
from typing import Any, Callable, Optional


def _fn_schema(name: str, description: str, properties: dict,
               required: Optional[list[str]] = None) -> dict:
    """构造 OpenAI function 调用 schema。"""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required or [],
            },
        },
    }


class ToolRegistry:
    """工具注册表: 名称 → (可调用函数, OpenAI function schema)。"""

    def __init__(self) -> None:
        self._tools: dict[str, Callable] = {}
        self._schemas: dict[str, dict] = {}

    def register(self, name: str, fn: Callable, schema: dict) -> None:
        self._tools[name] = fn
        self._schemas[name] = schema

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def schemas(self, subset: Optional[list[str]] = None) -> list[dict]:
        """返回 OpenAI tools 参数列表。subset 为空时返回全部。"""
        if subset is None:
            return [self._schemas[n] for n in self._tools]
        return [self._schemas[n] for n in subset if n in self._schemas]

    def execute(self, name: str, args: Optional[dict] = None) -> dict:
        """调用工具。返回 {"ok": bool, "result"|"error": ...}。工具抛错不炸调用方。"""
        fn = self._tools.get(name)
        if fn is None:
            return {"ok": False, "error": f"unknown tool: {name}"}
        try:
            kwargs = args if isinstance(args, dict) else {}
            result = fn(**kwargs)
            # 保证 JSON 可序列化(个别工具可能返回 date/对象)
            try:
                json.dumps(result, ensure_ascii=False, default=str)
            except (TypeError, ValueError):
                result = json.loads(json.dumps(result, ensure_ascii=False, default=str))
            return {"ok": True, "result": result}
        except Exception as e:
            return {"ok": False, "error": str(e)}


def build_default_registry() -> ToolRegistry:
    """注册 5 个查询工具模块下的 13 个函数。"""
    from src.agent.tools.market_query import query_market_data, query_index_data
    from src.agent.tools.portfolio_query import get_portfolio_status, get_portfolio_history
    from src.agent.tools.news_query import search_news, get_recent_news, get_latest_policies
    from src.agent.tools.iwencai_query import search_iwencai, query_iwencai_stocks
    from src.agent.tools.knowledge_query import (
        get_stock_industry, get_related_stocks, get_industry_stocks, get_industry_distribution,
    )

    r = ToolRegistry()

    # ── 行情查询 ──
    r.register("query_market_data", query_market_data, _fn_schema(
        "query_market_data", "查询某只股票最近 N 个交易日的日线 OHLCV(开高低收/量/涨跌幅)。",
        {
            "symbol": {"type": "string", "description": "6位股票代码, 如 000001"},
            "days": {"type": "integer", "description": "回看交易日数, 默认 60"},
        }, ["symbol"]))
    r.register("query_index_data", query_index_data, _fn_schema(
        "query_index_data", "查询指数最近 N 个交易日表现。",
        {
            "index_code": {"type": "string", "description": "指数代码, 默认 000300(沪深300)"},
            "days": {"type": "integer", "description": "回看交易日数, 默认 20"},
        }))

    # ── 持仓查询 ──
    r.register("get_portfolio_status", get_portfolio_status, _fn_schema(
        "get_portfolio_status", "获取当前纸面持仓状态(总资产/现金/持仓市值/收益率/各持仓盈亏)。", {}))
    r.register("get_portfolio_history", get_portfolio_history, _fn_schema(
        "get_portfolio_history", "获取账户净值曲线(最近 N 天每日总值/日收益)。",
        {"days": {"type": "integer", "description": "回看天数, 默认 30"}}))

    # ── 新闻查询 ──
    r.register("search_news", search_news, _fn_schema(
        "search_news", "按关键词搜索最近新闻。",
        {
            "keyword": {"type": "string", "description": "搜索关键词"},
            "days": {"type": "integer", "description": "回看天数, 默认 7"},
            "limit": {"type": "integer", "description": "最大条数, 默认 20"},
        }, ["keyword"]))
    r.register("get_recent_news", get_recent_news, _fn_schema(
        "get_recent_news", "获取最近新闻(可按类别过滤 market/policy/company/industry/macro)。",
        {
            "limit": {"type": "integer", "description": "最大条数, 默认 20"},
            "category": {"type": "string", "description": "类别过滤, 可选"},
        }))
    r.register("get_latest_policies", get_latest_policies, _fn_schema(
        "get_latest_policies", "获取最近政策事件(央行/证监会等)。",
        {
            "days": {"type": "integer", "description": "回看天数, 默认 30"},
            "limit": {"type": "integer", "description": "最大条数, 默认 10"},
        }))

    # ── 问财(同花顺 AI) ──
    r.register("search_iwencai", search_iwencai, _fn_schema(
        "search_iwencai", "问财资讯搜索(研报/新闻/投资者关系/公告, 免 API key)。",
        {
            "query": {"type": "string", "description": "关键词, 如 '人工智能 算力'"},
            "channel": {"type": "string", "description": "news/report/investor/announcement, 默认 news"},
            "size": {"type": "integer", "description": "返回条数, 默认 10"},
        }, ["query"]))
    r.register("query_iwencai_stocks", query_iwencai_stocks, _fn_schema(
        "query_iwencai_stocks", "问财 AI 选股(自然语言→股票列表, 需 IWENCAI_API_KEY, 无 key 返回空)。",
        {
            "query": {"type": "string", "description": "自然语言选股条件, 如 '连续涨停的股票'/'低估值高股息银行股'"},
            "limit": {"type": "integer", "description": "返回数量, 默认 10"},
        }, ["query"]))

    # ── 知识图谱 ──
    r.register("get_stock_industry", get_stock_industry, _fn_schema(
        "get_stock_industry", "查询股票所属申万一级行业。",
        {"symbol": {"type": "string", "description": "6位股票代码"}}, ["symbol"]))
    r.register("get_related_stocks", get_related_stocks, _fn_schema(
        "get_related_stocks", "查询同行业关联股票(结构化, 非语义)。",
        {
            "symbol": {"type": "string", "description": "6位股票代码"},
            "limit": {"type": "integer", "description": "返回数量, 默认 20"},
        }, ["symbol"]))
    r.register("get_industry_stocks", get_industry_stocks, _fn_schema(
        "get_industry_stocks", "查询某申万一级行业的所有股票。",
        {
            "industry": {"type": "string", "description": "申万一级行业名, 如 '电力设备'/'银行'"},
            "limit": {"type": "integer", "description": "返回数量, 默认 30"},
        }, ["industry"]))
    r.register("get_industry_distribution", get_industry_distribution, _fn_schema(
        "get_industry_distribution", "查询申万一级行业股票数量分布(降序)。", {}))

    return r


_registry: Optional[ToolRegistry] = None
_registry_lock = threading.Lock()


def get_tool_registry() -> ToolRegistry:
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = build_default_registry()
    return _registry
