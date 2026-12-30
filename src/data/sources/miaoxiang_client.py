"""妙想 MCP 数据源客户端 — 东方财富官方 MCP (mx-ds-mcp)。

替代已死的东财 Web 接口(fundgz 基金估值 / GetHotReport 研报), 提供:
- 研报评级/目标价/盈利预测 (mx_finance_search_news)
- 公告/公司事件      (mx_finance_search_notice)
- 财务/估值/机构预测  (mx_ashare_finance_data)
- 宏观/行业景气/大宗商品 (mx_macro_data)
- 选股 (mx_stocks_screener) / 板块指数 (mx_index_block_finance_data)

协议: MCP StreamableHttp (initialize → tools/call)。认证 header `em_api_key`。

⭐ 2026-10-16（用户逐字采纳）: **凭据来源已从 `.claude.json` 换成 `.env`**
(`EM_API_KEY`) —— ⛔ 本模块**不再读** `~/.claude.json`。理由: 那是**仓外宿主配置**,
不进 git、不受本仓版本控制 ⇒ 它一变交易行为就跟着变, 而本仓**无一处会告警**
(`docs/pending-a52-shadow-20261016.md` §7.3)。⚠ `.claude.json` 里那把键**未删**
(它同时是 Claude Code 自己的 MCP 配置) —— 只是**本模块不再消费它**。

反爬/限流: 官方 MCP 鉴权接口(非爬虫), 但仍做 0.5s 最小间隔 + 超时 + 禁用系统代理
(WPAD 代理探测会每连接 +2s 且可能阻断)。单次 ≤500 证券 = 探索/打点, 非回补。
"""

import json
import os
import time
import urllib.request
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ⭐ 2026-10-16: 端点**不是密钥** ⇒ 落常量（可被 `MX_MCP_URL` 覆盖）; 密钥只走 `.env` 的 `EM_API_KEY`。
_DEFAULT_MX_URL = "https://mxapi.eastmoney.com/mxds/mcp"

_ENV_LOADED = False


def _ensure_env_loaded() -> None:
    """自加载 `.env` / `.env.local`（后者 override）—— at most once。

    ⚠ 与 `src/agent/llm_client.py::_ensure_dotenv_loaded` **同口径同顺序**。
    ⭐ 这里**自己加载**（⛔ 不假设调用方先调过 `load_dotenv`）—— 否则「凭据在不在」
    会变成「谁先跑」的函数, 而**两条路都会静默退化成 0 候选**。
    ⛔ 仓根靠**向上找含 `.env` 的目录**得出, ⛔ **不数 `dirname` 层数** ——
    本文件在 `src/data/sources/`（4 层）而 `llm_client.py` 在 `src/agent/`（3 层）,
    **层数不同, 抄错一层即静默拿空值**（2026-10-16 改本条时当场只差这一步）。
    """
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    try:
        from src.utils.env_boot import load_env
    except Exception as e:                                      # ⛔ 不静默
        logger.warning("凭据入口不可用（妙想凭据可能未生效）: %s", e)
        return
    # 2026-11-05（`W10`）：统一入口。⚠ 这里仍要**算出项目根** —— 它只用作
    #   `load_env()` 的**过渡回退**参数（外部目录一份都没找到时才会用到）。
    #   锚点从「向上找 `.env`」改成「向上找 `.git`」：前者在凭据搬家后会**永远找不到**。
    d = os.path.dirname(os.path.abspath(__file__))
    root = d
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            root = d
            break
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    if not load_env(root):                                      # ⛔ 一份都没找到 ⇒ 出声
        logger.warning("凭据一份都没加载到（外部目录与项目根都没有）⇒ EM_API_KEY 可能未生效")

# 工具名 → 用途
TOOLS = {
    "news": "mx_finance_search_news",       # 新闻/研报/评级/目标价/盈利预测
    "notice": "mx_finance_search_notice",   # 公告/官方披露
    "ashare": "mx_ashare_finance_data",     # 财务/估值/股本/机构预测
    "macro": "mx_macro_data",               # 宏观/行业景气/大宗商品
    "screener": "mx_stocks_screener",       # 条件选股/选基/选债
    "index_block": "mx_index_block_finance_data",  # 指数/板块/成分股聚合
    "fund": "mx_fund_finance_data",
    "bond": "mx_bond_finance_data",
}


class MiaoxiangClient:
    """妙想 MCP 客户端。用法::

        c = MiaoxiangClient()
        if not c.available:
            ...
        result = c.research_news("贵州茅台 最新研报 评级 目标价")
        rows = c.rows(result)   # [{列名: 值}, ...]
    """

    def __init__(self, timeout: float = 30.0):
        self._timeout = timeout
        self._url: Optional[str] = None
        self._key: Optional[str] = None
        self._session_id: Optional[str] = None
        self._initialized = False
        self._last_request = 0.0
        # 禁用系统代理: 否则 WPAD 探测每连接 +2s 假象 / 可能阻断
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._load_config()

    # ---------------------------------------------------------------- 配置
    def _load_config(self):
        """凭据**只从环境**读（`.env` 的 `EM_API_KEY`）; 端点默认常量, 可由 `MX_MCP_URL` 覆盖。

        ⚠ 2026-10-16（用户逐字采纳「切断交易路径对 `~/.claude.json` 的依赖」）:
        原实现读 `~/.claude.json` 的 `mcpServers.mx-ds-mcp` ⇒ ⛔ **那条路已移除** ——
        它让**交易路径**依赖一个**仓外、不进 git、改了本仓无人告警**的文件
        (`docs/pending-a52-shadow-20261016.md` §7.3 记明该耦合)。
        ⚠ 缺 key 时**出声**（warning, ⛔ 非 info）: 现在是**唯一**通路, 静默退成 0 候选
        正是本仓反复踩的「静默降级」形状。判据: `tests/test_miaoxiang_credential_source.py`。
        """
        _ensure_env_loaded()
        self._url = os.environ.get("MX_MCP_URL") or _DEFAULT_MX_URL
        self._key = (os.environ.get("EM_API_KEY") or "").strip() or None
        if not self._key:
            logger.warning(
                "妙想 MCP 无凭据: .env 缺 EM_API_KEY ⇒ 本客户端不可用（回落将返回 0 候选）")

    @property
    def available(self) -> bool:
        return bool(self._url and self._key)

    # ---------------------------------------------------------------- 协议
    def _post(self, body: dict) -> dict:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self._url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json, text/event-stream")
        req.add_header("em_api_key", self._key)
        if self._session_id:
            req.add_header("Mcp-Session-Id", self._session_id)
        resp = self._opener.open(req, timeout=self._timeout)
        sid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id")
        if sid:
            self._session_id = sid
        return json.loads(resp.read().decode("utf-8", "replace"))

    def _initialize(self):
        self._post({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                       "clientInfo": {"name": "finagent", "version": "1.0"}},
        })
        self._initialized = True

    def _rate_limit(self, min_interval: float = 0.5):
        now = time.time()
        elapsed = now - self._last_request
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        self._last_request = time.time()

    def _call_tool(self, tool: str, query: str) -> dict:
        """调用 MCP 工具, 返回解析后的 JSON 结果 (dict)。"""
        if not self.available:
            raise RuntimeError("妙想 MCP 未配置 (.env 无 EM_API_KEY)")
        if not self._initialized:
            self._initialize()
        self._rate_limit()
        r = self._post({
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": tool, "arguments": {"query": query}},
        })
        if "error" in r:
            err = r["error"]
            raise RuntimeError(f"MCP error: {err.get('message', err)}")
        content = r.get("result", {}).get("content", [])
        text = "\n".join(c.get("text", "") for c in content if c.get("type") == "text")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"text": text}

    # ---------------------------------------------------------------- 通用
    def query(self, tool: str, question: str) -> dict:
        """原始查询。tool 可用 TOOLS 的键或完整工具名。"""
        name = TOOLS.get(tool, tool)
        return self._call_tool(name, question)

    @staticmethod
    def rows(result: dict) -> list[dict]:
        """把 MCP 返回 {data:[{columns,items}]} 展平成 [{列名: 值}, ...]。"""
        out = []
        for sheet in (result.get("data") or []):
            cols = sheet.get("columns") or []
            for item in (sheet.get("items") or []):
                row = {}
                for i, c in enumerate(cols):
                    row[c] = item[i] if i < len(item) else None
                out.append(row)
        return out

    # ---------------------------------------------------------------- 便捷方法
    def research_news(self, question: str) -> dict:
        """研报/新闻/评级/目标价/盈利预测。"""
        return self.query("news", question)

    def research_notice(self, question: str) -> dict:
        """公告/官方披露。"""
        return self.query("notice", question)

    def ashare_finance(self, question: str) -> dict:
        """A股财务/估值/机构预测。"""
        return self.query("ashare", question)

    def macro(self, question: str) -> dict:
        """宏观/行业景气/大宗商品。"""
        return self.query("macro", question)

    def screener(self, question: str) -> dict:
        """条件选股/选基/选债。"""
        return self.query("screener", question)

    def index_block(self, question: str) -> dict:
        """指数/板块/成分股聚合。"""
        return self.query("index_block", question)
