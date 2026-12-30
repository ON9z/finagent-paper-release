"""同花顺金融数据服务 (hithink-finance) REST client.

官方 A 股金融数据服务 (https://fuyao.aicubes.cn), 统一 API Key 走 REST。覆盖:
A股行情快照/历史日K(前复权/后复权)/复权因子事件流/财务/估值/交易日历/集合竞价/
指数板块/涨跌停池/炸板池/连板天梯/个股异动原因/龙虎榜/公募基金/全市场数据导出。

本模块定位 (2026-09-10): **交叉验证 + 补真空缺**, 不替代现有 sina/akshare/tushare 主源。
最高价值 = 复权因子事件流(交叉验证 qfq 与 tushare corporate_action 的静默 bug)。

Usage::

    from src.data.sources.th_finance_client import THFinanceClient
    c = THFinanceClient()
    factors = c.adjustment_factors("600519.SH")          # 分红送股事件流
    bars = c.historical_daily("600519.SH", start_ms, end_ms, adjust="forward")
    auction = c.auction_snapshot(["600519.SH"], stage="final")

安全: API Key 只从环境变量 HITHINK_FINANCE_API_KEY / .env 读, 绝不落码/日志/git。
"""

from __future__ import annotations

import json
import os
import socket as _socket
import urllib.error
import urllib.request
from typing import Any, Optional
from urllib.parse import urlencode

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# IPv4 优先 + 禁代理 (对齐 sina_client, 根治 urllib 串行先试 IPv6 → 15s 超时)
# ---------------------------------------------------------------------------
_orig_getaddrinfo = _socket.getaddrinfo


def _ipv4_first_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    results = _orig_getaddrinfo(host, port, family, type, proto, flags)
    return sorted(results, key=lambda r: 0 if r[0] == _socket.AF_INET else 1)


_socket.getaddrinfo = _ipv4_first_getaddrinfo

_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _urlopen(req, timeout=None):
    if timeout is None:
        return _NO_PROXY_OPENER.open(req)
    return _NO_PROXY_OPENER.open(req, timeout=timeout)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TH_BASE_URL = "https://fuyao.aicubes.cn"
_ENV_KEY = "HITHINK_FINANCE_API_KEY"
_DEFAULT_TIMEOUT = 20  # seconds


class THApiError(RuntimeError):
    """同花顺 API 返回非 0 code 或网络/解析异常。"""


class THFinanceClient:
    """同花顺金融数据服务客户端 (REST, 只读)。

    Parameters
    ----------
    api_key : str, optional
        显式 API Key。缺省从环境变量 HITHINK_FINANCE_API_KEY 读, 再回退 .env。
    """

    def __init__(self, api_key: Optional[str] = None, timeout: float = _DEFAULT_TIMEOUT) -> None:
        self._api_key = api_key or self._load_api_key()
        self._timeout = timeout

    @staticmethod
    def _load_api_key() -> str:
        key = os.getenv(_ENV_KEY, "")
        if key:
            return key
        # 回退: 直接读项目 .env (不依赖 dotenv 已被加载)
        try:
            from pathlib import Path

            from src.utils.env_boot import load_env
            # 2026-11-05（`W10`）：统一入口；参数只用于**过渡回退**（外部目录缺失时）
            load_env(str(Path(__file__).resolve().parent.parent.parent.parent))
            key = os.getenv(_ENV_KEY, "")
        except Exception:
            key = ""
        return key

    @property
    def api_key_configured(self) -> bool:
        return bool(self._api_key)

    # ------------------------------------------------------------------
    # Transport
    # ------------------------------------------------------------------

    def _get(self, path: str, params: Optional[dict] = None) -> Any:
        """GET 一个端点, 返回响应 JSON 的 ``data`` 字段。"""
        if not self._api_key:
            raise THApiError("HITHINK_FINANCE_API_KEY 未配置(.env)")

        url = TH_BASE_URL + path
        if params:
            qs = urlencode({k: v for k, v in params.items() if v is not None})
            if qs:
                url += "?" + qs

        req = urllib.request.Request(
            url, headers={"X-api-key": self._api_key, "User-Agent": "FinAgent/1.0"},
        )
        try:
            with _urlopen(req, timeout=self._timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            raise THApiError(f"HTTP {exc.code} {path}: {body[:300]}") from exc
        except Exception as exc:
            raise THApiError(f"网络错误 {path}: {type(exc).__name__} {exc}") from exc

        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise THApiError(f"JSON 解析失败 {path}: {raw[:200]}") from exc

        if not isinstance(obj, dict) or obj.get("code") != 0:
            raise THApiError(f"API code!=0 {path}: {raw[:300]}")
        return obj.get("data")

    # ------------------------------------------------------------------
    # 元信息
    # ------------------------------------------------------------------

    def search_tickers(self, q: str, limit: int = 10, exchange: Optional[str] = None,
                       asset_type: Optional[str] = None) -> Any:
        """按 thscode/ticker/中英文名检索消歧。"""
        return self._get("/api/meta/tickers/search", {
            "q": q, "limit": limit, "exchange": exchange, "asset_type": asset_type,
        })

    def list_tickers(self, exchange: str = "SH,SZ", asset_type: str = "a-share",
                     limit: int = 1000, offset: int = 0) -> Any:
        """按交易所/资产类别批量获取代码表(分页)。"""
        return self._get("/api/meta/tickers/list", {
            "exchange": exchange, "asset_type": asset_type, "limit": limit, "offset": offset,
        })

    # ------------------------------------------------------------------
    # 公司行动与复权 (交叉验证 qfq / tushare corporate_action)
    # ------------------------------------------------------------------

    def adjustment_factors(self, thscode: str, from_: Optional[str] = None,
                           to: Optional[str] = None) -> Any:
        """复权因子事件流(现金分红/送股/配股)。字段: ex_date_ms / dividend_per_share / per_share_bonus。"""
        return self._get("/api/a-share/corporate-actions/adjustment-factors", {
            "thscode": thscode, "from": from_, "to": to,
        })

    # ------------------------------------------------------------------
    # 历史日 K (前复权/后复权, 交叉验证 qfq_daily)
    # ------------------------------------------------------------------

    def historical_daily(self, thscode: str, start_ms: int, end_ms: int,
                         adjust: str = "forward", offset: int = 0) -> Any:
        """单标的 A 股历史日 K。adjust: none/forward/backward。窗口 ≤ 10 年。"""
        return self._get("/api/a-share/prices/historical", {
            "thscode": thscode, "interval": "1d", "start": start_ms, "end": end_ms,
            "adjust": adjust, "offset": offset,
        })

    # ------------------------------------------------------------------
    # 集合竞价 (新数据域, 无既有源)
    # ------------------------------------------------------------------

    def auction_snapshot(self, thscodes: list[str], stage: str = "final") -> Any:
        """批量集合竞价快照(1-100 只)。stage: live/final。"""
        return self._get("/api/a-share/auction/snapshot", {
            "thscodes": ",".join(thscodes), "stage": stage,
        })

    def auction_benchmark(self, date: Optional[str] = None) -> Any:
        """集合竞价短线强弱基准(当日全市场竞价强弱)。"""
        return self._get("/api/a-share/auction/short-term-benchmark", {"date": date})

    # ------------------------------------------------------------------
    # 特色数据: 涨跌停 / 炸板 / 连板 / 异动 / 龙虎榜
    # ------------------------------------------------------------------

    def limit_up_pool(self, date_ms: Optional[int] = None, page: int = 1, size: int = 50,
                      sort_field: str = "last_price", sort_dir: str = "desc") -> Any:
        """涨停/连板股票池。"""
        return self._get("/api/a-share/special-data/limit-up-pool", {
            "date_ms": date_ms, "page": page, "size": size,
            "sort_field": sort_field, "sort_dir": sort_dir,
        })

    def limit_down_pool(self, date_ms: Optional[int] = None, page: int = 1, size: int = 50) -> Any:
        """跌停股票池。"""
        return self._get("/api/a-share/special-data/limit-down-pool", {
            "date_ms": date_ms, "page": page, "size": size,
        })

    def limit_break_pool(self, date_ms: Optional[int] = None, page: int = 1, size: int = 50) -> Any:
        """涨停炸板股票池(曾触及涨停已开板)。"""
        return self._get("/api/a-share/special-data/limit-break-pool", {
            "date_ms": date_ms, "page": page, "size": size,
        })

    def limit_up_ladder(self) -> Any:
        """近 30 交易日连板天梯矩阵。"""
        return self._get("/api/a-share/special-data/limit-up-ladder")

    def anomaly_list(self, tag_codes: Optional[str] = None) -> Any:
        """当日全市场个股异动原因(仅当日快照, 无历史)。"""
        return self._get("/api/a-share/special-data/anomaly-analysis-list", {
            "tag_codes": tag_codes,
        })

    def anomaly_stock(self, thscodes: list[str]) -> Any:
        """按 thscode 批量查询当日个股异动原因(1-50 只)。"""
        return self._get("/api/a-share/special-data/anomaly-analysis-stock", {
            "thscodes": ",".join(thscodes),
        })

    def dragon_tiger(self, board_type: str = "all", date: Optional[str] = None) -> Any:
        """龙虎榜(全部/机构/游资)。board_type: all/org/hot_money。"""
        return self._get("/api/a-share/special-data/dragon-tiger-list", {
            "board_type": board_type, "date": date,
        })

    # ------------------------------------------------------------------
    # 估值 / 日历 (辅助)
    # ------------------------------------------------------------------

    def valuation_snapshot(self, thscodes: list[str]) -> Any:
        """批量 A 股最新 PE/PB/PS/PCF 估值快照(1-100 只)。"""
        return self._get("/api/a-share/valuations/snapshot", {
            "thscodes": ",".join(thscodes),
        })

    def trading_days(self) -> Any:
        """A 股近一年交易日序列。"""
        return self._get("/api/a-share/calendar/trading-days")

    # ------------------------------------------------------------------
    # 财报三表【本体】(2026-09-24 加)
    #   ⚠ 为什么加：本项目此前只有 `fundamental_indicators`(akshare 的 **30 个指标**)，
    #     ⛔ **没有三表本体**；而这四个端点在 fuyao 上【一直可用】且 key 已在 .env
    #     (`HITHINK_FINANCE_API_KEY`) ⇒ 属「本地确认缺 + 端点已文档化」的纯增量。
    #   ⚠⚠ 契约（2026-09-24 实测 1 只标的确认为准，⛔ 不是照抄文档）：
    #     · `thscode` **单只**(不接受逗号, 含交易所后缀, 如 `000858.SZ`)
    #     · `period` ∈ {annual, quarterly} · `limit` ∈ [1,20]（与 start/end 互斥）
    #     · 实测返回：balance **15** 字段 · income **21** · cashflow **14**（文档示例只列了 ~12 ⇒ ⚠ 以实测为准）
    #     · 响应 `data.item[]`，含 `report_date_ms`/`fiscal_year`/`fiscal_period` ⇒ **PIT 对齐的原料齐**
    #   ⚠⚠ **成本**（我实测的硬约束）：**单只单次** ⇒ 全市场 5000 只 × 3 表 ≈ **15,000 次调用**
    #     ⇒ ⛔ **别盲跑**：先跑有界试点量「每日额度/速率」，再定规模（见 docs/plan-20260924-sleep-round.md §九）。
    # ------------------------------------------------------------------

    def balance_sheets(self, thscode: str, period: str = "quarterly",
                       limit: int = 20) -> Any:
        """单只标的的资产负债表多期序列(最近 N 期, N∈[1,20])。"""
        return self._get("/api/a-share/financials/balance-sheets",
                         {"thscode": thscode, "period": period, "limit": limit})

    def income_statements(self, thscode: str, period: str = "quarterly",
                          limit: int = 20) -> Any:
        """单只标的的利润表多期序列(最近 N 期, N∈[1,20])。"""
        return self._get("/api/a-share/financials/income-statements",
                         {"thscode": thscode, "period": period, "limit": limit})

    def cash_flow_statements(self, thscode: str, period: str = "quarterly",
                             limit: int = 20) -> Any:
        """单只标的的现金流量表多期序列(最近 N 期, N∈[1,20])。

        ⚠ 这张表的独有价值：**「应计」类因子**(净利润 − 经营活动现金流) 只能在这里算，
          而 `fundamental_indicators` 的 30 个指标**没有这一项**。
        """
        return self._get("/api/a-share/financials/cash-flow-statements",
                         {"thscode": thscode, "period": period, "limit": limit})

    # ------------------------------------------------------------------
    # 全市场数据导出 (Market Dumps, Parquet) — 交叉验证/自建仓库
    # ------------------------------------------------------------------

    def _dump_download_url(self, kind: str) -> dict:
        """获取全市场 Parquet 导出的预签名下载 URL(有效期约 5 分钟, 拿到立刻下)。"""
        return self._get(f"/api/dump/market-dumps/{kind}/download-url")

    def daily_k_dump(self) -> dict:
        """全市场 10 年日K(未复权, ~945 万行) Parquet 预签名 URL。"""
        return self._dump_download_url("daily-k")

    def daily_k_10d_dump(self) -> dict:
        """全市场最近 10 交易日日K(~25 万行) Parquet 预签名 URL。"""
        return self._dump_download_url("daily-k-10d")

    def adjustment_factors_dump(self) -> dict:
        """全市场复权事件(分红/送股/配股, ~5.2 万行) Parquet 预签名 URL。"""
        return self._dump_download_url("adjustment-factors")

    def download_parquet(self, dump_url: str, local_path: str, timeout: float = 600.0) -> str:
        """下载预签名 URL 的 Parquet 到本地(URL 5 分钟过期, 不要缓存 URL)。"""
        req = urllib.request.Request(dump_url, headers={"User-Agent": "FinAgent/1.0"})
        with _urlopen(req, timeout=timeout) as resp, open(local_path, "wb") as f:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
        return local_path

    def read_dump(self, kind: str, local_path: str) -> Any:
        """签名 → 下载 → 读 Parquet 一步到位。kind: daily-k / daily-k-10d / adjustment-factors。

        需要 pyarrow(fastparquet 亦可)作为 pandas 的 parquet 引擎。
        """
        import pandas as pd

        data = self._dump_download_url(kind)
        url = data.get("presigned_url")
        if not url:
            raise THApiError(f"dump {kind} 无 presigned_url: {data!r}")
        self.download_parquet(url, local_path)
        return pd.read_parquet(local_path)
