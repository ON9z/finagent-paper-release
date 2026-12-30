"""Sina Finance (新浪财经) direct API client -- PRIMARY reliable data source.

Sina's API returns HTTP 200 with GBK-encoded ``var hq_str_...=...`` responses,
which works when eastmoney-based sources (akshare/东财) are blocked.

This module does NOT require akshare for core real-time quote fetching.
It uses ``urllib.request`` directly.  Helper methods (`get_stock_list`,
`get_stock_daily`, `get_trade_calendar`) fall back to akshare functions that
are known to work (Sina-backed endpoints), with graceful degradation.

Usage::

    from src.data.sources.sina_client import SinaClient

    client = SinaClient()
    client.test_connection()

    df = client.get_stock_quotes(["000001", "600519"])
    df = client.get_index_quotes(["000001", "399001", "399006"])
"""

from __future__ import annotations

import random
import re
import socket as _socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Optional

import pandas as pd

from src.utils.cache import get_cache
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# IPv4 优先 (根治 urllib 串行先试 IPv6 → 15s 超时才回退 IPv4)
# ---------------------------------------------------------------------------
# 09-05 铁证: curl -4 hq.sinajs.cn 0.19s 秒回, curl -6 20s 超时(校园网 IPv6 到外网
# 不可达); 而 socket.getaddrinfo 把 AF_INET6 排在前面, urllib 的 socket.create_connection
# 串行逐个试 → 先卡 IPv6 15s(timeout) 才回退 IPv4。重排序让 IPv4 优先, 报价秒回。
# 影响面: 进程内 socket.getaddrinfo 全局生效(所有 urllib/requests 连接 IPv4 优先),
# 但重排序幂等安全 —— 只调顺序不删地址, 纯 IPv6 域名仍照常解析。
_orig_getaddrinfo = _socket.getaddrinfo


def _ipv4_first_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    results = _orig_getaddrinfo(host, port, family, type, proto, flags)
    return sorted(results, key=lambda r: 0 if r[0] == _socket.AF_INET else 1)


_socket.getaddrinfo = _ipv4_first_getaddrinfo


# ---------------------------------------------------------------------------
# 禁用系统代理 (双保险: 校园网 WPAD 代理可能额外注入连接延迟)
# ---------------------------------------------------------------------------
# 建一个禁代理的 opener, 所有 sina urllib 请求走 _urlopen(), 对齐 miaoxiang_client
# 的 ProxyHandler({}) 做法, 避免 WPAD 代理再叠加延迟。
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _urlopen(req, timeout=None):
    """urlopen 走直连(禁系统代理), 避免 WPAD 代理注入额外延迟。"""
    if timeout is None:
        return _NO_PROXY_OPENER.open(req)
    return _NO_PROXY_OPENER.open(req, timeout=timeout)


# ---------------------------------------------------------------------------
# requests 全局 socket 超时 (monkeypatch, 根治 akshare 无超时挂死)
# ---------------------------------------------------------------------------
# akshare 多个接口(如 fund_etf_hist_sina)内部 requests.get 不传 timeout, urllib3 拿到
# 显式 timeout=None 会覆盖 socket.setdefaulttimeout(baostock_client 里那个 30s 拦不住),
# 导致 create_connection 永久阻塞(09-02/03 实测卡 50min, try/except 接不住挂死)。
# 这里 monkeypatch HTTPAdapter.send, 当调用方未显式给 timeout 时注入默认
# (connect=8s, read=30s), 让 connect 硬挂在 8s 内抛异常, 走既有降级路径。


def _install_requests_timeout() -> None:
    try:
        import requests
        from requests.adapters import HTTPAdapter
        if getattr(HTTPAdapter, "_finagent_timeout_patched", False):
            return
        _orig_send = HTTPAdapter.send

        def _send(self, request, **kwargs):
            if kwargs.get("timeout") is None:
                kwargs["timeout"] = (8.0, 30.0)
            return _orig_send(self, request, **kwargs)

        HTTPAdapter.send = _send
        HTTPAdapter._finagent_timeout_patched = True
    except Exception:
        pass


_install_requests_timeout()

# ═══ ETF sina 熔断器 ═══
# fund_etf_hist_sina 走新浪 ETF 专用接口, 该接口偶发硬断(09-02/03 实测 create_connection
# 永久挂起)。即便有 requests 8s socket 超时, 上千只 ETF × 8s ≈ 2.2h 仍拖垮盘后链路。
# 熔断器: 连续 _ETF_SINA_FAIL_LIMIT 次失败(超时/空) → 冷却 _ETF_SINA_COOLDOWN 秒, 期间
# ETF sina 源直接返回空(短路), 让 first_success 立即走 baostock/tencent, 把「上千次失败」
# 压到「5 次 × 8s ≈ 40s」。
_ETF_SINA_FAILURES = 0
_ETF_SINA_FAIL_LIMIT = 5
_ETF_SINA_COOLDOWN = 600  # 10 分钟
_ETF_SINA_OPEN_UNTIL = 0.0
_ETF_SINA_LOCK = threading.Lock()


def _etf_sina_circuit_open() -> bool:
    """熔断器是否打开(冷却期内)。打开则 ETF sina 源直接短路。"""
    return time.time() < _ETF_SINA_OPEN_UNTIL


def _etf_sina_record_failure() -> None:
    """记录一次失败; 连续失败达阈值 → 熔断冷却。"""
    global _ETF_SINA_FAILURES, _ETF_SINA_OPEN_UNTIL
    with _ETF_SINA_LOCK:
        _ETF_SINA_FAILURES += 1
        if _ETF_SINA_FAILURES >= _ETF_SINA_FAIL_LIMIT:
            _ETF_SINA_OPEN_UNTIL = time.time() + _ETF_SINA_COOLDOWN
            _ETF_SINA_FAILURES = 0
            logger.warning(
                "ETF sina 连续 %d 次失败, 熔断 %ds(接口可能硬断, 后续 ETF 走 baostock/tencent)",
                _ETF_SINA_FAIL_LIMIT, _ETF_SINA_COOLDOWN,
            )


def _etf_sina_record_success() -> None:
    """记录一次成功, 关闭熔断计数(重置连续失败统计)。"""
    global _ETF_SINA_FAILURES
    with _ETF_SINA_LOCK:
        _ETF_SINA_FAILURES = 0

# ═══ 新浪 K线 (CN_MarketData.getKLineData) 456 反爬熔断 + 配额可观测 ═══
# 已知事实(记忆 finagent-data-sources + 本文件 :1023 注释): money.finance.sina.com.cn 的
# K线接口对单 IP **连续约 4000 次后返回 HTTP 456**(IP 级限流), 非 header/cookie 能解。
#
# 改前缺陷(2026-09-19 实测): `_fetch_sina_kline` 用 `except Exception: return 空` 一把抓,
# **456 与「该代码无数据」在调用方看来完全一样**(都是空 DataFrame) ⇒ 被封时链只会静默
# 逐个降级到 baostock/tencent, 而 baostock 在盘后 17:0x 实测宕机(09-18 日志 3 次熔断
# `10002007 网络接收错误`) ⇒ 「sina 被 456 封 + baostock 宕机」两个故障叠加时无人知道。
#
# 本熔断器把 456 变成**可观测 + 会自停**的事件:
#   - 连续 _SINA456_LIMIT 次 456 → 冷却 _SINA456_COOLDOWN 秒, 期间 K线请求直接短路,
#     不再对被封 IP 加压(= 退避), 让 first_success 立即走 tencent 等独立源。
#   - 计数器对外暴露 (get_sina_kline_stats), 告警/体检能看到「本次被封过」。
# 与 ETF 熔断器的区别: ETF 那个看「失败」, 这个**只认 456/429**(限流信号); 空结果
# (=代码无数据) 不触发 456 熔断, 否则一批退市 ETF 会误触发。
_SINA456_FAILURES = 0
_SINA456_LIMIT = 3
_SINA456_COOLDOWN = 900  # 15 分钟; 记忆里的 456 是 IP 级限流, 短退避无意义
_SINA456_OPEN_UNTIL = 0.0
_SINA456_LOCK = threading.Lock()
_SINA456_LAST_TS = 0.0
# 逐类计数: ok/empty(无数据)/http_456/http_429/http_err/timeout/net_err/circuit_skip
_SINA_KLINE_STATS: dict[str, int] = {
    "ok": 0, "empty": 0, "http_456": 0, "http_429": 0,
    "http_err": 0, "timeout": 0, "net_err": 0, "circuit_skip": 0,
}


def _sina_kline_circuit_open() -> bool:
    """K线源是否处于 456/429 冷却期(打开则短路, 不再向被封 IP 发请求)。"""
    return time.time() < _SINA456_OPEN_UNTIL


def _sina_kline_record(kind: str) -> None:
    """记录一次 K线请求结果。kind ∈ _SINA_KLINE_STATS 的键。

    只有 http_456 / http_429 参与熔断: 它们是**限流信号**(源还活着但拒服务),
    继续打只会延长封禁; 而 empty/net_err 是**内容/网络**问题, 不该触发 IP 级退避。
    """
    global _SINA456_FAILURES, _SINA456_OPEN_UNTIL, _SINA456_LAST_TS
    with _SINA456_LOCK:
        _SINA_KLINE_STATS[kind] = _SINA_KLINE_STATS.get(kind, 0) + 1
        if kind not in ("http_456", "http_429"):
            return
        _SINA456_LAST_TS = time.time()
        _SINA456_FAILURES += 1
        if _SINA456_FAILURES >= _SINA456_LIMIT:
            _SINA456_OPEN_UNTIL = time.time() + _SINA456_COOLDOWN
            _SINA456_FAILURES = 0
            logger.warning(
                "新浪K线连续 %d 次 %s (IP 级反爬), 熔断 %ds — 期间 K线源短路, 走 tencent/baostock 等独立源",
                _SINA456_LIMIT, kind, _SINA456_COOLDOWN,
            )


def _sina_kline_record_success() -> None:
    """一次成功 → 清零连续限流计数(但要先判是否在冷却期, 冷却期内的成功不该被记)。"""
    global _SINA456_FAILURES
    with _SINA456_LOCK:
        _SINA_KLINE_STATS["ok"] = _SINA_KLINE_STATS.get("ok", 0) + 1
        _SINA456_FAILURES = 0


def get_sina_kline_stats() -> dict:
    """K线源健康度快照(配额/封禁可观测)。含是否正在冷却 + 最近一次 456 时刻。

    消费方(体检/告警)用它回答「这次采集有没有被 sina 限流」以及「还剩多少余量」。
    """
    with _SINA456_LOCK:
        stats = dict(_SINA_KLINE_STATS)
        stats["circuit_open"] = time.time() < _SINA456_OPEN_UNTIL
        stats["last_456_ts"] = (
            time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(_SINA456_LAST_TS))
            if _SINA456_LAST_TS else None
        )
        stats["cooldown_remaining_s"] = max(0, int(_SINA456_OPEN_UNTIL - time.time()))
    total = stats["ok"] + stats["empty"] + stats["http_456"] + stats["http_429"] \
        + stats["http_err"] + stats["timeout"] + stats["net_err"] + stats["circuit_skip"]
    stats["total"] = total
    # 成功率的分母必须是**真发出的请求**, 不含 circuit_skip(它根本没发请求)。
    sent = total - stats["circuit_skip"]
    stats["ok_rate"] = round(stats["ok"] / sent, 4) if sent else None
    return stats


# ═══ 新浪 K线 datalen 上界 (修「datalen=500 静默截断」) ═══
# `_fetch_sina_kline` 原硬编码 datalen=500。生产链是「单日取数」(start==end), 500 够用;
# 但同一个方法也被回补调用方经 get_stock_daily(code, '20160101', today) 触达 —— 那时
# 它**不报错, 只静默返回最近 500 根**, 调用方拿到的是被截断的序列(还以为是全历史)。
# 2026-09-19 实测: sh510300 datalen=1000→1000 行/0.42s, 2000→2000 行/0.53s,
# 5000→3481 行(到 2012-05-28, 上市日起)/0.64s, 10000→同样 3481 行。
# 所以上界取 5000(服务端封顶), 按区间跨度推算, 截断问题消失。
_SINA_KLINE_DATALEN_DEFAULT = 500  # 保持股票路径原行为不变
_SINA_KLINE_DATALEN_MAX = 5000
_SINA_KLINE_DATALEN_MIN = 10


def _sina_kline_datalen_for(start_date: str, end_date: str) -> int:
    """按区间跨度推算 datalen(交易日≈自然日×0.72), 夹在 [10, 5000]。

    解析失败(非 YYYYMMDD/ISO 形态)时退回默认 500 —— 保持旧行为, 不放大请求。
    """
    import datetime as _dt

    def _norm(s) -> Optional[_dt.datetime]:
        t = str(s).strip().replace("-", "").replace("/", "")[:8]
        if len(t) != 8 or not t.isdigit():
            return None
        try:
            return _dt.datetime.strptime(t, "%Y%m%d")
        except ValueError:
            return None

    s, e = _norm(start_date), _norm(end_date)
    if s is None or e is None:
        return _SINA_KLINE_DATALEN_DEFAULT
    days = (e - s).days + 1
    if days <= 0:
        return _SINA_KLINE_DATALEN_MIN
    n = int(days * 0.72) + 10
    return max(_SINA_KLINE_DATALEN_MIN, min(_SINA_KLINE_DATALEN_MAX, n))


# ═══ ETF 全市场快照缓存 (批量源, 见 SinaClient._fetch_daily_etf_snapshot) ═══
_ETF_SNAPSHOT_TTL_DEFAULT = 6 * 3600  # 同一进程 6h 内复用; 覆盖「盘后一次跑完 1670 只」
_ETF_SNAPSHOT_LOCK = threading.Lock()
_ETF_SNAPSHOT_STATE: dict = {"ts": 0.0, "ttl": 0.0, "date": None, "rows": {}}

# ═══ 东财 ETF 逐只 K线 (fund_etf_hist_em) 熔断器 ═══
# 为什么需要: host=`push2his.eastmoney.com` 对连续调用极敏感。2026-09-19 实测, 同一 IP 上
# 连打 ~10 次后**从「短窗 35 行 / 0.46s 正常」退化为「所有窗口 ConnectionError」**(含 1 天窗口),
# 且 20 分钟后**未恢复**。整链最怕的不是它慢(它失败只要 0.45~0.55s), 而是它在链尾被反复
# 触发 ⇒ 持续对一个正在封我们的 WAF 加压。故给它独立的连续失败熔断:
# 连续 _EM_ETF_FAIL_LIMIT 次失败 → 冷却 _EM_ETF_COOLDOWN 秒, 期间直接短路、不发请求。
_EM_ETF_FAILURES = 0
_EM_ETF_FAIL_LIMIT = 3
_EM_ETF_COOLDOWN = 900
_EM_ETF_OPEN_UNTIL = 0.0
_EM_ETF_LOCK = threading.Lock()


def _em_etf_circuit_open() -> bool:
    return time.time() < _EM_ETF_OPEN_UNTIL


def _em_etf_record(ok: bool) -> None:
    global _EM_ETF_FAILURES, _EM_ETF_OPEN_UNTIL
    with _EM_ETF_LOCK:
        if ok:
            _EM_ETF_FAILURES = 0
            return
        _EM_ETF_FAILURES += 1
        if _EM_ETF_FAILURES >= _EM_ETF_FAIL_LIMIT:
            _EM_ETF_OPEN_UNTIL = time.time() + _EM_ETF_COOLDOWN
            _EM_ETF_FAILURES = 0
            logger.warning(
                "东财 ETF K线连续 %d 次失败(WAF 敏感), 熔断 %ds — 期间短路不再加压",
                _EM_ETF_FAIL_LIMIT, _EM_ETF_COOLDOWN,
            )


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SINA_QUOTE_URL = "https://hq.sinajs.cn/list={codes}"
SINA_REFERER = "https://finance.sina.com.cn"
SINA_ENCODING = "gbk"
_MAX_SYMBOLS_PER_REQUEST = 50
_DEFAULT_MIN_INTERVAL = 0.15  # seconds between requests (Sina can handle ~300/min)

# Cache TTLs (seconds)
TTL_QUOTE = 300       # 5 minutes for real-time quotes
TTL_24H = 86_400      # 24 hours for static lists

# ★ #98: `get_stock_daily` 的 fallback 链里每个源的**复权口径**。
# 逐条**读源码核实过**（2026-09-20），不是照抄审计报告:
#   · sina_kline     不复权 —— `_fetch_daily_etf_sina_native` docstring 自述
#                    「统一不复权口径, 与 baostock adjustflag=3 一致」
#   · baostock_daily 不复权 —— `baostock_client._query` 默认 `adjustflag="3"`
#                    (`:256` 注释「3不复权(与Sina一致)」)
#   · zzshare_daily  不复权 —— `api.daily(...)` 即 tushare `daily` 原始口径
#   · tencent_daily  **前复权** —— `tencent_client.py:34` `?param={sym},day,,,{datalen},qfq`
#   · akshare_daily  **前复权** —— `_fetch_daily_akshare` 走 `adjust="qfq"`
# ⇒ **链是同口径为主, 但兜底会切到前复权** —— 这个切换修前是完全静默的。
_SOURCE_ADJUST = {
    "sina_kline": "raw",
    "baostock_daily": "raw",
    "zzshare_daily": "raw",
    "tencent_daily": "qfq",
    "akshare_daily": "qfq",
    # ETF 链(与股票链分开)
    "etf_snapshot_em": "raw",
    "etf_sina_native": "raw",
    "etf_sina": "raw",
    "etf_em": "raw",
}

# Expected output columns
_STOCK_QUOTE_COLUMNS = [
    "code", "name", "open", "prev_close", "price", "high", "low",
    "volume", "amount", "change_pct", "turnover", "data_time",
]
_INDEX_QUOTE_COLUMNS = [
    "code", "name", "open", "prev_close", "price", "high", "low",
    "volume", "amount", "change_pct",
]
_STOCK_LIST_COLUMNS = ["code", "name", "market"]
_CALENDAR_COLUMNS = ["trade_date", "is_trading_day"]

# ---- Fallback major stock list when akshare is unavailable -------------------
_FALLBACK_MAJOR_STOCKS: list[dict[str, str]] = [
    # Shanghai
    {"code": "600000", "name": "浦发银行", "market": "SH"},
    {"code": "600016", "name": "民生银行", "market": "SH"},
    {"code": "600028", "name": "中国石化", "market": "SH"},
    {"code": "600030", "name": "中信证券", "market": "SH"},
    {"code": "600036", "name": "招商银行", "market": "SH"},
    {"code": "600048", "name": "保利发展", "market": "SH"},
    {"code": "600050", "name": "中国联通", "market": "SH"},
    {"code": "600104", "name": "上汽集团", "market": "SH"},
    {"code": "600111", "name": "北方稀土", "market": "SH"},
    {"code": "600276", "name": "恒瑞医药", "market": "SH"},
    {"code": "600309", "name": "万华化学", "market": "SH"},
    {"code": "600519", "name": "贵州茅台", "market": "SH"},
    {"code": "600585", "name": "海螺水泥", "market": "SH"},
    {"code": "600809", "name": "山西汾酒", "market": "SH"},
    {"code": "600887", "name": "伊利股份", "market": "SH"},
    {"code": "600900", "name": "长江电力", "market": "SH"},
    {"code": "601012", "name": "隆基绿能", "market": "SH"},
    {"code": "601088", "name": "中国神华", "market": "SH"},
    {"code": "601166", "name": "兴业银行", "market": "SH"},
    {"code": "601288", "name": "农业银行", "market": "SH"},
    {"code": "601318", "name": "中国平安", "market": "SH"},
    {"code": "601328", "name": "交通银行", "market": "SH"},
    {"code": "601390", "name": "中国中铁", "market": "SH"},
    {"code": "601398", "name": "工商银行", "market": "SH"},
    {"code": "601668", "name": "中国建筑", "market": "SH"},
    {"code": "601857", "name": "中国石油", "market": "SH"},
    {"code": "601888", "name": "中国中免", "market": "SH"},
    {"code": "601899", "name": "紫金矿业", "market": "SH"},
    {"code": "601939", "name": "建设银行", "market": "SH"},
    {"code": "601988", "name": "中国银行", "market": "SH"},
    {"code": "603259", "name": "药明康德", "market": "SH"},
    {"code": "603288", "name": "海天味业", "market": "SH"},
    # Shenzhen
    {"code": "000001", "name": "平安银行", "market": "SZ"},
    {"code": "000002", "name": "万科A", "market": "SZ"},
    {"code": "000063", "name": "中兴通讯", "market": "SZ"},
    {"code": "000333", "name": "美的集团", "market": "SZ"},
    {"code": "000338", "name": "潍柴动力", "market": "SZ"},
    {"code": "000568", "name": "泸州老窖", "market": "SZ"},
    {"code": "000651", "name": "格力电器", "market": "SZ"},
    {"code": "000725", "name": "京东方A", "market": "SZ"},
    {"code": "000858", "name": "五粮液", "market": "SZ"},
    {"code": "000977", "name": "浪潮信息", "market": "SZ"},
    {"code": "002142", "name": "宁波银行", "market": "SZ"},
    {"code": "002230", "name": "科大讯飞", "market": "SZ"},
    {"code": "002271", "name": "东方雨虹", "market": "SZ"},
    {"code": "002352", "name": "顺丰控股", "market": "SZ"},
    {"code": "002415", "name": "海康威视", "market": "SZ"},
    {"code": "002460", "name": "赣锋锂业", "market": "SZ"},
    {"code": "002475", "name": "立讯精密", "market": "SZ"},
    {"code": "002594", "name": "比亚迪", "market": "SZ"},
    {"code": "002714", "name": "牧原股份", "market": "SZ"},
    {"code": "300015", "name": "爱尔眼科", "market": "SZ"},
    {"code": "300059", "name": "东方财富", "market": "SZ"},
    {"code": "300124", "name": "汇川技术", "market": "SZ"},
    {"code": "300274", "name": "阳光电源", "market": "SZ"},
    {"code": "300498", "name": "温氏股份", "market": "SZ"},
    {"code": "300750", "name": "宁德时代", "market": "SZ"},
    {"code": "300760", "name": "迈瑞医疗", "market": "SZ"},
    # Beijing
    {"code": "430047", "name": "诺思兰德", "market": "BJ"},
    {"code": "835185", "name": "贝特瑞", "market": "BJ"},
]


class SinaClient:
    """Direct Sina Finance API client.

    Fetches real-time stock and index quotes directly from Sina's HTTP API
    (``hq.sinajs.cn``), which reliably returns HTTP 200 with GBK-encoded data.
    No akshare dependency is needed for the core quote methods.

    Parameters
    ----------
    cache_enabled : bool
        When ``True`` (the default), responses are cached via
        :class:`~src.utils.cache.FileCache`.
    rate_limit_per_minute : int
        Maximum number of HTTP requests per minute.  Default 60.
    """

    def __init__(
        self,
        cache_enabled: bool = True,
        rate_limit_per_minute: int = 60,
    ) -> None:
        self._cache_enabled = cache_enabled
        self._rate_limit_per_minute = rate_limit_per_minute
        self._min_interval = (
            60.0 / rate_limit_per_minute
            if rate_limit_per_minute > 0
            else _DEFAULT_MIN_INTERVAL
        )
        # ⚠⚠ 2026-09-26 修（账本 `#99` ①）：原为 `= 0.0`。
        #   `_rate_limit` 算的是 `time.monotonic() - self._last_request_time`
        #   ⇒ ⚠ **0.0 意味着「上次请求在 1970 年」** ⇒ 一个新实例的**第一条请求 elapsed 巨大
        #   ⇒ 直接跳过节流**（见 `_rate_limit` 的 `if elapsed < target`）。
        #   ⭐ 修法：新实例的「上次请求」= **现在** ⇒ 第一条也要等。
        #   ⚠ 代价（本条 note 已记）：**单次**调用的第一条请求会被延迟 ≤ ~0.5s
        #     （300/min ⇒ `_min_interval` = 0.2s，再乘抖动 U(0.7,1.3)）。
        #   ⚠ 但**必须与 ② 一起改**（`src/data/market/stocks.py` 的惰性单例）——
        #     ⛔ 只改①：每个新实例的第一条仍免节流（只是从「永远免」变成「每条链一次」）；
        #     ⛔ 只改②：**共享实例的第一条**仍免节流。
        self._last_request_time: float = time.monotonic()
        self._cache = get_cache() if cache_enabled else None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _rate_limit(self) -> None:
        """Enforce the minimum interval between successive HTTP calls (jittered).

        抖动: 目标间隔取 _min_interval × U(0.7, 1.3), **均值仍是 _min_interval**。
        原实现是精确的 1.000s 节拍 —— 在服务端看来是一个可指纹化的机器人特征(固定周期
        比人/浏览器规律得多), 且固定周期会让重试/多进程在限流窗口边界对齐, 同时撞 456。
        抖动把请求间隔打散而**不牺牲平均吞吐**(期望等待时间不变), 代价 ~0。
        """
        if self._min_interval <= 0:
            return
        elapsed = time.monotonic() - self._last_request_time
        target = self._min_interval * random.uniform(0.7, 1.3)
        if elapsed < target:
            time.sleep(target - elapsed)
        self._last_request_time = time.monotonic()

    @staticmethod
    def _build_cache_key(*parts: str) -> str:
        """Build a deterministic cache key from method name and parameters."""
        return "sina:" + ":".join(str(p) for p in parts)

    def _cache_get(self, cache_key: str) -> Optional[pd.DataFrame]:
        """Retrieve a cached DataFrame, or ``None`` on miss / error.

        ★ #98: `attrs`(内含胜出源名 `source`)会一并还原。
          修前 `pd.DataFrame(**entry["df"])` 会**丢掉 attrs** ⇒ 缓存命中时
          「哪一源答的」这个信息消失, 调用方更没法判口径。
          ⚠ 旧缓存条目没有 `attrs` 键 ⇒ 用 `.get("attrs")` 容错, 读到 None 即「未知」,
             **不许**默认成主源(默认成主源 = 把「不知道」当「不复权」)。
        """
        if not self._cache_enabled or self._cache is None:
            return None
        try:
            entry = self._cache.get(cache_key)
            if entry is not None and "df" in entry:
                df = pd.DataFrame(**entry["df"])
                saved = entry.get("attrs")
                if saved:
                    df.attrs.update(saved)
                return df
        except Exception:
            logger.debug("Cache read error for key %s", cache_key, exc_info=True)
        return None

    def _cache_delete(self, cache_key: str) -> None:
        """Remove a specific cache entry."""
        try:
            cache = get_cache()
            cache.delete(cache_key)
        except Exception:
            pass

    def _cache_set(self, cache_key: str, df: pd.DataFrame, ttl: int) -> None:
        """Persist a DataFrame into the cache.

        ★ #98: `attrs` 一并落库(否则 `to_dict` round-trip 会把它吃掉)。
        """
        if not self._cache_enabled or self._cache is None:
            return
        try:
            payload = {"df": df.to_dict(orient="split")}
            if df.attrs:
                payload["attrs"] = dict(df.attrs)
            self._cache.set(cache_key, payload, ttl=ttl)
        except Exception:
            logger.debug("Cache write error for key %s", cache_key, exc_info=True)

    @staticmethod
    def _infer_market(code: str) -> str:
        """Infer exchange from A-share code prefix.

        * 6xxxxx/5xxxxx -> SH (Shanghai stocks + ETFs)
        * 0xxxxx/3xxxxx/1xxxxx/2xxxxx -> SZ (Shenzhen stocks + ETFs)
        * 4xxxxx/8xxxxx -> BJ (Beijing)
        """
        code = str(code).strip()
        if not code:
            return "SH"
        first = code[0]
        if first in ("6", "5"):
            return "SH"
        if first in ("0", "3", "1", "2"):
            return "SZ"
        if first in ("4", "8"):
            return "BJ"
        return "SH"

    @staticmethod
    def _to_sina_stock_symbol(code: str) -> str:
        """Convert a raw stock code to Sina format.

        ``'000001'`` -> ``'sz000001'``
        ``'600519'`` -> ``'sh600519'``
        """
        code = str(code).strip()
        market = SinaClient._infer_market(code)
        market_lower = market.lower()
        return f"{market_lower}{code}"

    @staticmethod
    def _to_sina_index_symbol(code: str) -> str:
        """Convert a raw index code to Sina format.

        Shanghai indices: ``'000001'`` -> ``'s_sh000001'``
        Shenzhen indices:  ``'399001'`` -> ``'s_sz399001'``
        """
        code = str(code).strip()
        if code.startswith(("39", "399")):
            return f"s_sz{code}"
        return f"s_sh{code}"

    @staticmethod
    def _safe_float(value: str) -> float:
        """Convert a string to float, returning 0.0 on failure."""
        if not value or not value.strip():
            return 0.0
        try:
            return float(value.strip())
        except (ValueError, TypeError):
            return 0.0

    @staticmethod
    def _safe_int(value: str) -> int:
        """Convert a string to int, returning 0 on failure."""
        if not value or not value.strip():
            return 0
        try:
            return int(float(value.strip()))
        except (ValueError, TypeError):
            return 0

    # ------------------------------------------------------------------
    # Direct Sina K-line API (no akshare dependency)
    # ------------------------------------------------------------------

    def _fetch_sina_kline(
        self, symbol: str, start_date: str, end_date: str,
        datalen: int = _SINA_KLINE_DATALEN_DEFAULT,
    ) -> pd.DataFrame:
        """Fetch daily K-line data directly from Sina Finance API.

        Uses Sina's JSON K-line endpoint — no akshare dependency.
        API: https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData

        ``datalen`` = 向服务端要的**根数**(不是日期范围)。默认 500 保持既有行为;
        区间宽于 500 个交易日时必须由调用方放大(见 `_sina_kline_datalen_for`), 否则
        拿到的是静默截断的尾部序列。

        失败分型记录到 `_SINA_KLINE_STATS`, 456/429 会触发 IP 级熔断(见文件头)。
        """
        import json as _json
        import urllib.request as _req

        # 456/429 冷却期内直接短路: 不再向已被限流的 IP 发请求。
        # (短路计数单独记 circuit_skip, 不计入成功率分母 —— 它根本没发请求。)
        if _sina_kline_circuit_open():
            _sina_kline_record("circuit_skip")
            return pd.DataFrame()

        code = str(symbol).strip()
        # Determine market prefix for Sina API
        if code[0] in ("5", "6"):  # 沪主板(6) + 沪市 ETF/基金(5)
            sina_code = f"sh{code}"
        else:
            sina_code = f"sz{code}"

        # Sina K-line API URL
        url = (
            f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            f"CN_MarketData.getKLineData?symbol={sina_code}&scale=240&ma=no&datalen={int(datalen)}"
        )

        self._rate_limit()
        req = _req.Request(url, headers={
            "Referer": "https://finance.sina.com.cn",
            "User-Agent": "Mozilla/5.0",
        })

        try:
            with _urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("gbk", errors="replace")
                data = _json.loads(raw)
        except urllib.error.HTTPError as e:
            # 分型: 456(IP 级反爬限流)/429(限速)是**限流信号** → 计入熔断;
            # 其余 HTTP 错误(5xx 等)只计数不计入熔断。
            if e.code == 456:
                kind = "http_456"
            elif e.code == 429:
                kind = "http_429"
            else:
                kind = "http_err"
            _sina_kline_record(kind)
            if kind != "http_err":
                logger.warning("新浪K线 HTTP %s (反爬限流) symbol=%s", e.code, sina_code)
            return pd.DataFrame()
        except (_socket.timeout, TimeoutError):
            _sina_kline_record("timeout")
            return pd.DataFrame()
        except Exception:
            _sina_kline_record("net_err")
            return pd.DataFrame()

        if not isinstance(data, list) or len(data) == 0:
            # 空 = 该代码无数据(退市/未上市), **不是**限流 → 不触发 456 熔断。
            _sina_kline_record("empty")
            return pd.DataFrame()

        # 先收集全部 500 天数据并按日期排序，用前一日收盘价计算 pre_close/change_pct。
        # 单日取数时(start==end)此前因 len==1 把 change_pct 置 0、且无 pre_close 列，
        # 导致动量/换手/涨跌停判定因子全量污染。现利用已拉到的历史序列真实回填。
        all_rows = []
        for item in data:
            d = str(item.get("day", "")).replace("-", "")
            if not d or len(d) != 8:
                continue
            try:
                all_rows.append({
                    "date": d,
                    "open": float(item.get("open", 0)),
                    "high": float(item.get("high", 0)),
                    "low": float(item.get("low", 0)),
                    "close": float(item.get("close", 0)),
                    "volume": float(item.get("volume", 0)),
                })
            except (ValueError, TypeError):
                continue

        if not all_rows:
            return pd.DataFrame()

        all_rows.sort(key=lambda x: x["date"])

        rows = []
        prev_close = 0.0
        # 日期口径归一: 本函数内部一律 YYYYMMDD, 但调用方可能传 ISO("2026-09-18")。
        # 不归一会让下面的字符串比较把 "20260918" < "2026-09-18" 判成真 → 整个区间
        # 被当成「区间外」→ 静默返回空(与「无数据」不可区分)。
        _s = str(start_date).replace("-", "")[:8]
        _e = str(end_date).replace("-", "")[:8]
        for r in all_rows:
            if r["date"] < _s or r["date"] > _e:
                prev_close = r["close"]  # 持续追踪前一交易日收盘价(即便在区间外)
                continue
            o, h, l, c, v = r["open"], r["high"], r["low"], r["close"], r["volume"]
            change_pct = round((c - prev_close) / prev_close * 100, 2) if prev_close > 0 else 0.0
            # 成交额: K线接口无真实成交额, 用 volume×均价(avg OHLC) 估算
            avg_price = (o + h + l + c) / 4 if (o + h + l + c) > 0 else c
            rows.append({
                "date": r["date"],
                "open": o, "high": h, "low": l, "close": c,
                "volume": v,
                "amount": round(v * avg_price, 2),
                "change_pct": change_pct,
                # ★ 09-19 修 #104：**拿不到就写 None，不写 0.0**。
                #   sina K线接口确实没有换手率（需流通股本）⇒ 这是「**未知**」，不是「**0**」。
                #   写 0 的后果（实测 @09-19 12:5x）：`stock_daily.turnover` **97.7% 是 0**
                #   ⇒ `build_activity_pool` 的 `turnover > 1%`（`hunter_strategy.py:49/282-289`）
                #     把 6,891 只压到 **94 只**（而它 docstring 写「Filter **6000+ stocks**」）
                #   ⇒ **活跃池被一条伪造的 0 饿到 1.4%**，且那 160 只非零里 **109 只是 ETF**。
                #   下游等价性：`None > 0.01` 与 `0.0 > 0.01` **都是 False** ⇒ **过闸行为不变**，
                #   只是「未知」不再伪装成「0」（撞项目第一病根「伪造值代缺失值」）。
                #   ⚠ 列可空（`models.py:78` `Mapped[Optional[float]]` / DB `notnull=0`，
                #     且历史上已有 597,608 行是 NULL ⇒ 本来就是这么设计的）。
                #   ⚠ **历史 6.4 万行回补是另一件事**（写库，需单独授权）。
                "turnover": None,
                "pre_close": prev_close,
            })
            prev_close = c

        if not rows:
            # 拿到了数据但全落在区间外 = 该区间内无数据, 与「代码无数据」同义。
            _sina_kline_record("empty")
            return pd.DataFrame()
        _sina_kline_record_success()
        return pd.DataFrame(rows)

    # ------------------------------------------------------------------
    # HTTP transport
    # ------------------------------------------------------------------

    def _fetch_sina(self, symbols: list[str]) -> str:
        """Fetch raw response from Sina for a list of symbols.

        Parameters
        ----------
        symbols : list[str]
            Sina-formatted symbol strings (e.g. ``['sh600519', 'sz000001']``).

        Returns
        -------
        str
            Raw response text decoded from GBK.
        """
        url = SINA_QUOTE_URL.format(codes=",".join(symbols))
        req = urllib.request.Request(url, headers={"Referer": SINA_REFERER})

        self._rate_limit()

        try:
            with _urlopen(req, timeout=15) as resp:
                raw = resp.read()
                return raw.decode(SINA_ENCODING, errors="replace")
        except urllib.error.URLError as exc:
            logger.warning("Sina HTTP error for %d symbols: %s", len(symbols), exc)
            return ""
        except Exception:
            logger.exception("Failed to fetch Sina data for %d symbols", len(symbols))
            return ""

    # ------------------------------------------------------------------
    # Response parsing
    # ------------------------------------------------------------------

    # Pattern to extract single quote line: var hq_str_sh600519="...";
    _LINE_PATTERN = re.compile(
        r'var\s+hq_str_([\w]+)\s*=\s*"([^"]*)"\s*;'
    )

    @staticmethod
    def _parse_data_time(fields: list[str]) -> str | None:
        """Build a tz-aware Beijing ISO timestamp from Sina date/time fields.

        ``fields[30]`` is ``YYYY-MM-DD`` and ``fields[31]`` is ``HH:MM:SS``
        (both Beijing time). Returns ``None`` when either is missing, empty or
        unparsable, so callers never get a fabricated wall-clock time.
        """
        if len(fields) <= 31:
            return None
        date_s = fields[30].strip()
        time_s = fields[31].strip()
        if not date_s or not time_s:
            return None
        try:
            dt = datetime.strptime(f"{date_s} {time_s}", "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None
        return dt.replace(tzinfo=timezone(timedelta(hours=8))).isoformat(
            timespec="seconds")

    def _parse_stock_response(self, raw_text: str) -> list[dict]:
        """Parse Sina stock response into structured records.

        Stock fields (index 0-based):
        0=name, 1=open, 2=prev_close, 3=price, 4=high, 5=low,
        6=buy_price, 7=sell_price, 8=volume(shares), 9=amount(yuan),
        30=date, 31=time.

        Returns
        -------
        list[dict]
            Each dict has keys: code, name, open, prev_close, price, high,
            low, volume, amount, change_pct, turnover, data_time.
            ``data_time`` is the exchange's own Beijing-time ISO timestamp
            (``YYYY-MM-DDTHH:MM:SS+08:00``) or ``None``.
        """
        records: list[dict] = []
        if not raw_text:
            return records

        for match in self._LINE_PATTERN.finditer(raw_text):
            symbol = match.group(1)
            fields = match.group(2).split(",")

            if len(fields) < 10:
                continue

            try:
                name = fields[0].strip() if len(fields) > 0 else ""
                open_price = self._safe_float(fields[1])
                prev_close = self._safe_float(fields[2])
                price = self._safe_float(fields[3])
                high = self._safe_float(fields[4])
                low = self._safe_float(fields[5])
                volume = self._safe_int(fields[8])
                amount = self._safe_float(fields[9])

                # Percent change — None when prev_close unavailable (suspended/halted)
                change_pct = None
                if prev_close is not None and prev_close > 0:
                    change_pct = round((price - prev_close) / prev_close * 100, 2)

                # Estimated turnover (volume / some base -- rough)
                turnover = 0.0
                if volume > 0:
                    # Very rough estimate; actual turnover requires total shares
                    # but we provide the volume at least
                    turnover = 0.0

                records.append({
                    "code": self._symbol_to_code(symbol),
                    "name": name,
                    "open": open_price,
                    "prev_close": prev_close,
                    "price": price,
                    "high": high,
                    "low": low,
                    "volume": volume,
                    "amount": amount,
                    "change_pct": change_pct,
                    "turnover": turnover,
                    "data_time": self._parse_data_time(fields),
                })
            except Exception:
                logger.debug(
                    "Failed to parse stock line for symbol %s", symbol, exc_info=True,
                )

        return records

    def _parse_index_response(self, raw_text: str) -> list[dict]:
        """Parse Sina index response into structured records.

        Index fields (0-based):
        0=name, 1=open, 2=prev_close, 3=price, 4=high, 5=low,
        8=volume, 9=amount.

        Returns
        -------
        list[dict]
            Each dict has keys: code, name, open, prev_close, price, high,
            low, volume, amount, change_pct.
        """
        records: list[dict] = []
        if not raw_text:
            return records

        for match in self._LINE_PATTERN.finditer(raw_text):
            symbol = match.group(1)
            fields = match.group(2).split(",")

            # Index format: name,price,change,change_pct,volume,amount (7 fields)
            # or full format: name,open,prev_close,price,high,low,...,volume,amount (10+)
            if len(fields) < 6:
                continue

            try:
                name = fields[0].strip()
                if len(fields) >= 10:
                    # Full OHLCV format
                    open_price = self._safe_float(fields[1])
                    prev_close = self._safe_float(fields[2])
                    price = self._safe_float(fields[3])
                    high = self._safe_float(fields[4])
                    low = self._safe_float(fields[5])
                    volume = self._safe_int(fields[8])
                    amount = self._safe_float(fields[9])
                    change_pct = round((price - prev_close) / prev_close * 100, 2) if prev_close > 0 else 0.0
                else:
                    # Condensed format: name,price,change_abs,change_pct,volume,amount
                    price = self._safe_float(fields[1])
                    prev_close = price - self._safe_float(fields[2])  # back-calculate
                    open_price = prev_close
                    high = price
                    low = price
                    volume = self._safe_int(fields[4]) if len(fields) > 4 else 0
                    amount = self._safe_float(fields[5]) if len(fields) > 5 else 0.0
                    change_pct = self._safe_float(fields[3])

                records.append({
                    "code": self._index_symbol_to_code(symbol),
                    "name": name,
                    "open": open_price,
                    "prev_close": prev_close,
                    "price": price,
                    "high": high,
                    "low": low,
                    "volume": volume,
                    "amount": amount,
                    "change_pct": change_pct,
                })
            except Exception:
                logger.debug(
                    "Failed to parse index line for symbol %s", symbol, exc_info=True,
                )

        return records

    @staticmethod
    def _symbol_to_code(sina_symbol: str) -> str:
        """Extract numeric code from Sina symbol.

        ``'sh600519'`` -> ``'600519'``, ``'sz000001'`` -> ``'000001'``.
        """
        s = sina_symbol.strip().lower()
        for prefix in ("sh", "sz", "bj"):
            if s.startswith(prefix):
                return s[len(prefix):]
        return s

    @staticmethod
    def _index_symbol_to_code(sina_symbol: str) -> str:
        """Extract numeric code from Sina index symbol.

        ``'s_sh000001'`` -> ``'000001'``, ``'s_sz399001'`` -> ``'399001'``.
        """
        s = sina_symbol.strip().lower()
        # Remove s_sh or s_sz prefix
        if s.startswith("s_sh"):
            return s[4:]
        if s.startswith("s_sz"):
            return s[4:]
        return s

    # ------------------------------------------------------------------
    # Public API -- connection test
    # ------------------------------------------------------------------

    def test_connection(self) -> bool:
        """Test Sina API connectivity with a lightweight request.

        Returns
        -------
        bool
            ``True`` if Sina responds with parsable data.
        """
        try:
            symbols = ["sh000001"]  # 上证指数 as stock format
            raw = self._fetch_sina(symbols)
            if not raw or len(raw) < 10:
                return False
            records = self._parse_stock_response(raw)
            if records and records[0].get("name", ""):
                logger.info("Sina API connection test OK (%.1f symbols)", len(records))
                return True
            return False
        except Exception:
            logger.warning("Sina API connection test failed", exc_info=True)
            return False

    # ------------------------------------------------------------------
    # Public API -- stock and index real-time quotes
    # ------------------------------------------------------------------

    def _fetch_quotes_sina(self, symbols: list[str]) -> pd.DataFrame:
        """Sina 批量行情（主源），返回兼容 DataFrame 或空。"""
        all_records: list[dict] = []
        sina_symbols = [self._to_sina_stock_symbol(s) for s in symbols]
        sina_symbols = list(dict.fromkeys(sina_symbols))  # dedup, preserve order

        for i in range(0, len(sina_symbols), _MAX_SYMBOLS_PER_REQUEST):
            batch = sina_symbols[i : i + _MAX_SYMBOLS_PER_REQUEST]
            raw = self._fetch_sina(batch)
            if raw:
                all_records.extend(self._parse_stock_response(raw))

        if not all_records:
            return pd.DataFrame(columns=_STOCK_QUOTE_COLUMNS)
        try:
            df = pd.DataFrame(all_records)
            for col in _STOCK_QUOTE_COLUMNS:
                if col not in df.columns:
                    df[col] = "" if col in ("code", "name", "data_time") else 0.0
            return df[_STOCK_QUOTE_COLUMNS].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to build stock quotes DataFrame")
            return pd.DataFrame(columns=_STOCK_QUOTE_COLUMNS)

    def get_stock_quotes(self, symbols: list[str]) -> pd.DataFrame:
        """Get real-time quotes for a list of A-share stocks.

        Uses explicit fallback chain: sina → tencent → mootdx (mootdx 0.11.x
        fresh-install 默认服务器连不上, 腾讯 HTTP 作主力兜底).
        Columns: code, name, open, prev_close, price, high, low,
                 volume, amount, change_pct, turnover, data_time.
        ``data_time`` (Beijing-time ISO) is present only for the Sina source;
        fallback sources may omit it.
        """
        if not symbols:
            return pd.DataFrame(columns=_STOCK_QUOTE_COLUMNS)

        cache_key = self._build_cache_key(
            "stock_quotes", *sorted(set(str(s) for s in symbols))
        )
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        from src.data.sources.source_chain import first_success
        from src.data.sources.tencent_client import get_stock_quotes as _tencent_quotes
        from src.data.sources.mootdx_client import get_stock_quotes as _mootdx_quotes

        # 显式 fallback 链: sina → tencent → mootdx
        # (mootdx 0.11.x fresh-install 默认服务器连不上, 腾讯 HTTP 作主力兜底)
        df = first_success([
            ("sina_quotes", lambda: self._fetch_quotes_sina(symbols)),
            ("tencent_quotes", lambda: _tencent_quotes(symbols)),
            ("mootdx_quotes", lambda: _mootdx_quotes(symbols)),
        ])

        if df is None or df.empty:
            return pd.DataFrame(columns=_STOCK_QUOTE_COLUMNS)

        self._cache_set(cache_key, df, TTL_QUOTE)
        return df

    def get_index_quotes(self, symbols: list[str]) -> pd.DataFrame:
        """Get real-time index quotes.

        Parameters
        ----------
        symbols : list[str]
            Index codes:
            ``'000001'`` for 上证指数,
            ``'399001'`` for 深证成指,
            ``'399006'`` for 创业板指,
            ``'000300'`` for 沪深300, etc.

        Returns
        -------
        pd.DataFrame
            Columns: code, name, open, prev_close, price, high, low,
            volume, amount, change_pct.
        """
        if not symbols:
            return pd.DataFrame(columns=_INDEX_QUOTE_COLUMNS)

        cache_key = self._build_cache_key(
            "index_quotes", *sorted(set(str(s) for s in symbols))
        )

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        all_records: list[dict] = []

        sina_symbols = [self._to_sina_index_symbol(s) for s in symbols]
        sina_symbols = list(dict.fromkeys(sina_symbols))

        for i in range(0, len(sina_symbols), _MAX_SYMBOLS_PER_REQUEST):
            batch = sina_symbols[i : i + _MAX_SYMBOLS_PER_REQUEST]
            raw = self._fetch_sina(batch)
            if raw:
                records = self._parse_index_response(raw)
                all_records.extend(records)

        if not all_records:
            return pd.DataFrame(columns=_INDEX_QUOTE_COLUMNS)

        try:
            df = pd.DataFrame(all_records)
            for col in _INDEX_QUOTE_COLUMNS:
                if col not in df.columns:
                    df[col] = 0.0 if col not in ("code", "name") else ""
            df = df[_INDEX_QUOTE_COLUMNS].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to build index quotes DataFrame")
            return pd.DataFrame(columns=_INDEX_QUOTE_COLUMNS)

        self._cache_set(cache_key, df, TTL_QUOTE)
        return df

    # ------------------------------------------------------------------
    # Public API -- stock list
    # ------------------------------------------------------------------

    def get_stock_list(self) -> pd.DataFrame:
        """Get A-share stock list.

        Uses ``ak.stock_info_a_code_name()`` which is tested and working
        (Sina-backed endpoint).  Falls back to a cached list of major
        stocks if akshare is unavailable.

        Returns
        -------
        pd.DataFrame
            Columns: code, name, market.
        """
        cache_key = self._build_cache_key("stock_list")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        df = pd.DataFrame(columns=_STOCK_LIST_COLUMNS)

        try:
            import akshare as ak

            raw = ak.stock_info_a_code_name()
            if isinstance(raw, pd.DataFrame) and not raw.empty:
                raw = raw.copy()
                # Normalise columns
                col_map: dict[str, str] = {}
                for col in raw.columns:
                    if col in ("code", "股票代码", "证券代码"):
                        col_map[col] = "code"
                    elif col in ("name", "股票名称", "证券名称", "简称"):
                        col_map[col] = "name"
                raw = raw.rename(columns=col_map)

                keep = [c for c in ["code", "name"] if c in raw.columns]
                if keep:
                    df = raw[keep].copy()
                    df["code"] = df["code"].astype(str).str.strip()
                    df["name"] = df["name"].astype(str).str.strip()
                    df["market"] = df["code"].apply(self._infer_market)
                    df = df[_STOCK_LIST_COLUMNS].reset_index(drop=True)
        except Exception:
            logger.warning(
                "akshare stock_info_a_code_name failed, using fallback list",
                exc_info=True,
            )

        # Fallback
        if df.empty:
            logger.info("Using fallback stock list (%d stocks)", len(_FALLBACK_MAJOR_STOCKS))
            df = pd.DataFrame(_FALLBACK_MAJOR_STOCKS)

        self._cache_set(cache_key, df, TTL_24H)
        return df

    # ------------------------------------------------------------------
    # Public API -- stock daily OHLCV
    # ------------------------------------------------------------------

    def _fetch_daily_sina(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """Sina K线（日线主源）。"""
        try:
            df = self._fetch_sina_kline(code, start_date, end_date)
            if df is not None and len(df) > 0:
                return df
        except Exception:
            pass
        return pd.DataFrame()

    def _fetch_daily_akshare(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """akshare 日线（兜底，含中文字段映射）。"""
        daily_cols = [
            "date", "open", "high", "low", "close",
            "volume", "amount", "change_pct", "turnover",
        ]
        try:
            import akshare as ak
            # ⚠⚠ 2026-09-27 修（账本 `106` 子项④ + 交易所前缀普查闸）：原为
            #   `"sh" if code[0] in ("5","6") else "sz"` ⇒ ⛔ **北交所（4/8/92）被发成 `sz`**。
            #   ⭐ **实测（⛔ 不是猜）**：feeder 是 `ak.stock_zh_a_daily`（走新浪），
            #     · `bj920001` ⇒ ✅ **18 行**（能拿到）· `bj430047` ⇒ ⚠ `JSONDecodeError`（**未核**：
            #       是「该接口对 43x 不供数」还是今天抖动）
            #     · `sh600519` ⇒ ✅ 18 行
            #   ⇒ ⭐ **加 `bj` 的判据是【方向性】的**：`sz430047`/`sz920001` **必然查不到**，
            #     而 `bj920001` **实测能拿到** ⇒ **`bj` ⛔ 不比对 `sz` 更坏** ✓
            #   ⚠ 判据按**类别**：`code[0] in ("4","8") or code[:2] == "92"`
            #     （与 `src/agent/attribution.py:131-132` 逐字一致）；被普查闸钉住 ✓
            _c = str(code).strip()
            if _c[:1] in ("4", "8") or _c[:2] == "92":
                prefix = "bj"
            else:
                prefix = "sh" if _c[:1] in ("5", "6") else "sz"
            ak_symbol = f"{prefix}{_c}"
            raw = ak.stock_zh_a_daily(
                symbol=ak_symbol, start_date=start_date, end_date=end_date, adjust="qfq",
            )
            if not isinstance(raw, pd.DataFrame) or raw.empty:
                return pd.DataFrame(columns=daily_cols)

            df: pd.DataFrame = raw.copy()
            zh_map = {"日期": "date", "开盘": "open", "最高": "high",
                     "最低": "low", "收盘": "close", "成交量": "volume",
                     "成交额": "amount", "涨跌幅": "change_pct"}
            if any(c in zh_map for c in df.columns):
                df = df.rename(columns=zh_map)
            for col in daily_cols:
                if col not in df.columns:
                    df[col] = 0.0 if col != "date" else None
            return df[[c for c in daily_cols if c in df.columns]].reset_index(drop=True)
        except Exception as e:
            logger.debug("stock_zh_a_daily failed for %s: %s", code, e)
            return pd.DataFrame(columns=daily_cols)

    def _fetch_daily_etf_sina(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """ETF 日线(akshare fund_etf_hist_sina, 新浪 ETF 接口, 不封 IP)。

        ⚠⚠ **原注释「sina 股票 K线接口(CN_MarketData.getKLineData)不支持 ETF」是错的
        （2026-09-19 srcmap 只读实测证伪，本行已订正）**：
          实测 510300(沪) / 159915(深)，`CN_MarketData.getKLineData` 对 ETF **可用**
          （返 500 / 3481 行），与该函数对 600519 的返回同一形态。
          记忆 `finagent-etf-daily-backfill-sina` 早已记录它可用，**但代码注释一直没跟着改**，
          并因此让 `:1018` 的 `if code[0] in ("1","5")` 分支**把 sina 排除在 ETF 链之外**。
          ⇒ **那句错误注释的真正代价不是「写错一行」，而是「主动屏蔽了一个可用源」。**
        ⚠ 本函数走 akshare `fund_etf_hist_sina`（host=`finance.sina.com.cn/realstock`，
        **与 `money.finance.sina.com.cn` 是不同 host ⇒ 不同封禁面**，这是它留在链里的理由；
        单条耗时实测 0.52~1.08s，全历史 2604 行 / 0.46~0.55s）。
        """
        daily_cols = ["date", "open", "high", "low", "close",
                      "volume", "amount", "change_pct", "turnover", "pre_close"]
        if _etf_sina_circuit_open():
            return pd.DataFrame(columns=daily_cols)
        try:
            import akshare as ak
            # ⚠⚠ 2026-09-27 同步修（普查闸按**文件**登记 ⇒ 同文件两处都要能答「4/8/92 怎么办」）：
            #   ⭐ 本处是 **`_fetch_daily_etf_sina`（ETF 专用）** ⇒ **域里没有北交所**
            #     ⇒ ⭐ **加上 `bj` 分支是【零行为变更】**（ETF 代码段 5xx/1xx，⛔ 走不到这一支）✓
            #   ⚠ 但**必须加**，否则该文件在普查闸里是「有未处理点」⇒ 闸会红 ✓
            _ec = str(code).strip()
            if _ec[:1] in ("4", "8") or _ec[:2] == "92":
                prefix = "bj"
            else:
                prefix = "sh" if _ec[:1] == "5" else "sz"
            # akshare fund_etf_hist_sina 内部 requests.get 无超时 → 网络挂死会永久阻塞
            # (09-02 夜间实测 create_connection 卡 50min, try/except 接不住挂死)。守护线程 + join(timeout) 兜底,
            # 超时返回空 → first_success 走下一源(baostock/tencent)。
            _res: dict = {}

            def _call():
                try:
                    _res["df"] = ak.fund_etf_hist_sina(symbol=f"{prefix}{code}")
                except Exception:
                    _res["df"] = None

            import threading
            _t = threading.Thread(target=_call, daemon=True)
            _t.start()
            _t.join(timeout=25)
            df = _res.get("df")
            if df is None and _t.is_alive():
                logger.warning("fund_etf_hist_sina timeout(25s) for %s", code)
                _etf_sina_record_failure()
                return pd.DataFrame(columns=daily_cols)
            if df is None or len(df) == 0:
                _etf_sina_record_failure()
                return pd.DataFrame(columns=daily_cols)
            _etf_sina_record_success()
            df["date"] = df["date"].astype(str).str[:10].str.replace("-", "")
            df = df.sort_values("date")
            # 先算 pre_close/change_pct(用全量数据 shift, 单日取数也能拿到前收)
            df["pre_close"] = df["close"].shift(1)
            df["change_pct"] = ((df["close"] - df["pre_close"]) / df["pre_close"] * 100).round(2).fillna(0)
            # 再过滤日期范围
            df = df[(df["date"] >= start_date) & (df["date"] <= end_date)]
            if len(df) == 0:
                return pd.DataFrame(columns=daily_cols)
            if "amount" not in df.columns:
                df["amount"] = 0.0
            df["turnover"] = 0.0
            for col in daily_cols:
                if col not in df.columns:
                    df[col] = 0.0 if col != "date" else None
            return df[[c for c in daily_cols if c in df.columns]].reset_index(drop=True)
        except Exception as e:
            logger.debug("fund_etf_hist_sina failed for %s: %s", code, e)
            return pd.DataFrame(columns=daily_cols)

    # ---- ETF 批量快照源 (1 次调用覆盖全 ETF 宇宙) -------------------------------
    # 反爬第一杠杆不是「重试得更聪明」, 而是**少发请求**。ETF 日线在链里是逐只取的:
    # 1670 只 × ~1.1s ≈ 30min / ~1670 次请求, 全部压在 1~2 个 host 上。
    # 而东财 `fund_etf_spot_em` **一次调用**(内部 16 页)就给出全市场 ETF 的当日
    # 开/高/低/收/量/额/换手/昨收/涨跌幅, 2026-09-19 实测 1621 只 / 27.2s。
    # ⇒ 请求数 1670 → 16(÷104), ETF 段耗时 30min → ~27s。这是本文件里最大的防封杠杆。
    #
    # 精度校验(2026-09-18 收盘, 2026-09-19 12:2x 实测): 510300 最新价 4.582 / 开 4.556 /
    # 高 4.596 / 低 4.548 / 量 6297211 手(×100=629721100 股) / 额 2877462543 元 /
    # 换手 2.66 / 昨收 4.532 —— 与 sina 原生/akshare etf/tencent/baostock 四源逐字段一致,
    # 且**额与换手是真值**(sina 原生的 amount 是 v×均价**估算**, akshare etf_sina 干脆给 0)。
    #
    # ⚠ 只覆盖**一个交易日**(该接口是快照, 无历史)。因此有严格日期守卫: 仅当
    #   start_date == end_date == 快照的数据日期 时才应答, 否则返回空让链继续往下走 ——
    #   宁可慢, 不可用错日期的数据冒充(那是比慢严重得多的事故)。
    # 状态放在模块级 (见 _ETF_SNAPSHOT_STATE), 类属性会跨实例共享且易被误改。
    _ETF_SNAPSHOT_TTL = _ETF_SNAPSHOT_TTL_DEFAULT

    def _etf_snapshot_load(self) -> None:
        """拉取全 ETF 当日快照并建 {code: row} 索引(带 TTL)。失败则标记空快照, 不抛。"""
        import time as _time
        if _time.time() - _ETF_SNAPSHOT_STATE["ts"] < _ETF_SNAPSHOT_STATE["ttl"]:
            return
        with _ETF_SNAPSHOT_LOCK:
            if _time.time() - _ETF_SNAPSHOT_STATE["ts"] < _ETF_SNAPSHOT_STATE["ttl"]:
                return  # 双检: 并发调用只拉一次
            rows: dict = {}
            snap_date = None
            try:
                import akshare as ak
                df = ak.fund_etf_spot_em()
                if isinstance(df, pd.DataFrame) and not df.empty:
                    zh = {"代码": "code", "最新价": "close", "开盘价": "open",
                          "最高价": "high", "最低价": "low", "成交量": "volume",
                          "成交额": "amount", "换手率": "turnover", "昨收": "pre_close",
                          "涨跌幅": "change_pct", "数据日期": "snap_date"}
                    df = df.rename(columns={k: v for k, v in zh.items() if k in df.columns})
                    if "code" in df.columns:
                        for _, r in df.iterrows():
                            c = str(r.get("code", "")).strip()
                            if len(c) != 6:
                                continue
                            d = str(r.get("snap_date", ""))[:10].replace("-", "")
                            if len(d) == 8:
                                snap_date = d
                            rows[c] = r
            except Exception as e:
                logger.warning("ETF 批量快照 fund_etf_spot_em 失败(降级为逐只源): %s", e)
                rows = {}
            _ETF_SNAPSHOT_STATE.update(ts=_time.time(), ttl=self._ETF_SNAPSHOT_TTL,
                                       date=snap_date, rows=rows)
            if rows:
                logger.info("ETF 批量快照就绪: %d 只, 数据日期=%s (替代逐只请求)", len(rows), snap_date)

    def _fetch_daily_etf_snapshot(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """ETF 日线(东财全市场快照, **批量**)。仅答「单日且日期吻合」的请求, 否则返回空。"""
        daily_cols = ["date", "open", "high", "low", "close",
                      "volume", "amount", "change_pct", "turnover", "pre_close"]
        s = str(start_date).replace("-", "")[:8]
        e = str(end_date).replace("-", "")[:8]
        if s != e:
            return pd.DataFrame(columns=daily_cols)  # 非单日 → 快照无法作答
        self._etf_snapshot_load()
        rows = _ETF_SNAPSHOT_STATE.get("rows") or {}
        if not rows or _ETF_SNAPSHOT_STATE.get("date") != s:
            return pd.DataFrame(columns=daily_cols)  # 无快照 or 快照日期≠请求日期 → 让链往下走
        r = rows.get(str(code).strip())
        if r is None:
            return pd.DataFrame(columns=daily_cols)
        try:
            vol = float(r.get("volume") or 0) * 100.0  # 东财 ETF 成交量单位=手, ×100 转股
            if vol <= 0:
                return pd.DataFrame(columns=daily_cols)
            return pd.DataFrame([{
                "date": s,
                "open": float(r.get("open") or 0),
                "high": float(r.get("high") or 0),
                "low": float(r.get("low") or 0),
                "close": float(r.get("close") or 0),
                "volume": vol,
                "amount": float(r.get("amount") or 0),
                "change_pct": float(r.get("change_pct") or 0),
                # ⚠ 单位闸: 东财「换手率」是**百分数**(2.66 = 2.66%), 而 stock_daily.turnover
                # 的列口径是**分数**(0.0266)。÷100 对齐 —— 依据 `screening.py:72-75`
                # 「turnover 单位「分数」(0.03=3%)」与 `baostock_client.py:201` 的 `/100`。
                # 实测三源同口径(2026-09-18): 东财 510300=2.66 / baostock turn=2.656929;
                # 159915 9.26 vs 9.263704; 510050 6.23 vs 6.227615。
                # 不除会让 ETF 换手率放大 100×, 且 `turnover>0.01` 这类闸门会被静默放宽。
                "turnover": float(r.get("turnover") or 0) / 100.0,
                "pre_close": float(r.get("pre_close") or 0),
            }])[daily_cols]
        except (ValueError, TypeError):
            return pd.DataFrame(columns=daily_cols)

    def _fetch_daily_etf_em(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """ETF 日线(东财逐只 K线 `fund_etf_hist_em`, host=`push2his.eastmoney.com`)。

        **链内最后一节**, 定位=「三叠加」空洞的补位: 当 ① sina 被 456 封 ② baostock 处于
        17:0x 宕机窗 ③ 全市场快照陈旧/缺席 同时成立时, 它是唯一还独立的 host。

        ⚠ **实测(2026-09-19 12:15~12:35)它当前是坏的、且坏得很快**:
          - 12:15 短窗 20260801-20260918 → **35 行 / 0.46s 正常**
          - 12:22 长窗 20160101-      → `ConnectionError: RemoteDisconnected`
          - 12:35 连打 ~10 次后, **1/30/365 天窗口全部 `ConnectionError`**, 20min 后未恢复
        ⇒ 它是**区间敏感 + 调用次数敏感**的 WAF 目标, 不是可靠链节。放在链尾而非中间,
        并配独立熔断(`_em_etf_circuit_open`), 使它在真实采集里**几乎不会被触达**;
        真被触达时也只付 3 × ~0.5s 就短路。

        ⚠ **单位未抽验**: 成交量按「手 → 股」×100、换手率按「% → 分数」÷100。
        这两条是**按 `fund_etf_spot_em` 的已验证口径类推**(那两条已实测: 成交量
        6297211 手 ×100 = 629,721,100 股与 DB 一致; 换手率 2.66 = baostock turn 2.656929),
        **未在本端点独立抽验**(端点全程 blocked, 拿不到真值)。启用前必须先抽验一次。
        """
        daily_cols = ["date", "open", "high", "low", "close",
                      "volume", "amount", "change_pct", "turnover", "pre_close"]
        if _em_etf_circuit_open():
            return pd.DataFrame(columns=daily_cols)
        s = str(start_date).replace("-", "")[:8]
        e = str(end_date).replace("-", "")[:8]
        try:
            import akshare as ak
            raw = ak.fund_etf_hist_em(
                symbol=str(code).strip(), period="daily",
                start_date=s, end_date=e, adjust="",
            )
        except Exception as ex:
            _em_etf_record(False)
            logger.debug("fund_etf_hist_em failed for %s: %s", code, ex)
            return pd.DataFrame(columns=daily_cols)
        if not isinstance(raw, pd.DataFrame) or raw.empty:
            _em_etf_record(False)
            return pd.DataFrame(columns=daily_cols)
        try:
            df = raw.rename(columns={
                "日期": "date", "开盘": "open", "收盘": "close", "最高": "high",
                "最低": "low", "成交量": "volume", "成交额": "amount",
                "涨跌幅": "change_pct", "换手率": "turnover",
            })
            df["date"] = df["date"].astype(str).str[:10].str.replace("-", "")
            df = df.sort_values("date")
            # pre_close 用全量序列 shift(单日取数也能拿到真前收), 再按区间过滤
            df["pre_close"] = df["close"].shift(1)
            df = df[(df["date"] >= s) & (df["date"] <= e)]
            if df.empty:
                _em_etf_record(False)
                return pd.DataFrame(columns=daily_cols)
            df["volume"] = df["volume"].astype(float) * 100.0   # 手 → 股(类推, 未抽验)
            df["turnover"] = df["turnover"].astype(float) / 100.0  # % → 分数(类推, 未抽验)
            for col in daily_cols:
                if col not in df.columns:
                    df[col] = 0.0 if col != "date" else None
            out = df[daily_cols].reset_index(drop=True)
            out.loc[out["pre_close"].isna(), "pre_close"] = 0.0
            _em_etf_record(True)
            return out
        except Exception as ex:
            _em_etf_record(False)
            logger.debug("fund_etf_hist_em parse failed for %s: %s", code, ex)
            return pd.DataFrame(columns=daily_cols)

    def _fetch_daily_etf_sina_native(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """ETF 日线(新浪原生 K线, host=`money.finance.sina.com.cn`)。

        与 `_fetch_daily_etf_sina`(host=`finance.sina.com.cn/realstock`)**不同 host**,
        所以在链里是**真的独立一源**(不是同 host 重试), 这是它进链的核心理由。

        实测(2026-09-19 12:0x, 周六): 单日 0.27~0.62s(无数据代码 0.27~0.30s, 比 akshare
        那条的 0.52~0.69s **失败更快**); 全历史 510300 datalen=5000 → 3481 行 / 0.64s。
        统一不复权口径, 与 baostock adjustflag=3 一致(记忆 finagent-etf-daily-backfill-sina:
        600519 2016-01-04 close=210.02 两源吻合)。

        datalen 由区间跨度推算(`_sina_kline_datalen_for`), 避免 datalen=500 静默截断。
        """
        daily_cols = ["date", "open", "high", "low", "close",
                      "volume", "amount", "change_pct", "turnover", "pre_close"]
        try:
            datalen = _sina_kline_datalen_for(start_date, end_date)
            df = self._fetch_sina_kline(code, start_date, end_date, datalen=datalen)
        except Exception as e:
            logger.debug("etf_sina_native failed for %s: %s", code, e)
            return pd.DataFrame(columns=daily_cols)
        if df is None or len(df) == 0:
            return pd.DataFrame(columns=daily_cols)
        # _fetch_sina_kline 已给 pre_close/amount/change_pct; turnover 它给不到(需流通股本)。
        for col in daily_cols:
            if col not in df.columns:
                df[col] = 0.0 if col != "date" else None
        return df[[c for c in daily_cols if c in df.columns]].reset_index(drop=True)

    def get_stock_daily(
        self,
        symbol: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """Get daily OHLCV history for a single stock.

        Explicit fallback chain (see the branch comments below for the measured rationale):
          股票: sina_kline → baostock → tencent → zzshare → akshare
          ETF : etf_snapshot_em → etf_sina_native → etf_sina → baostock → tencent
                → zzshare → akshare
        Returns DataFrame with columns: date, open, high, low, close, volume.
        """
        cache_key = self._build_cache_key(
            "stock_daily_v3", symbol, start_date, end_date
        )

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        daily_cols = [
            "date", "open", "high", "low", "close",
            "volume", "amount", "change_pct", "turnover",
        ]
        code = str(symbol).strip()

        from src.data.sources.source_chain import first_success
        from src.data.sources.tencent_client import get_stock_daily as _tencent_daily
        from src.data.sources.baostock_client import get_stock_daily as _baostock_daily
        from src.data.sources.zzshare_client import get_stock_daily as _zzshare_daily

        # 显式 fallback 链: ETF(1/5开头) 6 位(单日请求时 7 位, 多一个批量快照源), 股票 5 位。
        #
        # ETF 链逐位理由(2026-09-19 实测, 详见 docs/evidence-20260919-etf-chain.md):
        #  0 etf_snapshot_em  东财全市场快照,**1 次调用(16 页)覆盖 1621 只 ETF**
        #                     ⇒ 请求数 1670→16, ETF 段 30min→27s。最大防封杠杆。
        #                     只答「单日且日期吻合」; 非单日/日期不符即返回空往下走。
        #  1 etf_sina_native  新浪原生 K线, host=money.finance.sina.com.cn。与 #2 **不同 host**
        #                     ⇒ 真独立源。0.27~0.62s, 无数据代码 0.27~0.30s(**失败比 #2 快**)。
        #                     不再硬编码 datalen=500(datalen 按区间推算, 消除静默截断)。
        #  2 etf_sina         akshare fund_etf_hist_sina, host=finance.sina.com.cn/realstock。
        #                     保留理由=host 多样性: sina 全域封禁时 #1/#2 一起死, 它是另一面。
        #  3 baostock_daily   独立 socket, 含真实 amount/turnover。**但盘后 17:0x 实测宕机**
        #                     (09-18 日志 3 次 `10002007 网络接收错误` 熔断) ⇒ 不能放太前。
        #  4 tencent_daily    独立 host(ifzq.gtimg.cn), 单日最快(0.20~0.30s)。
        #                     注意: datalen 过大时**静默返回 0 行**(实测 n=2740→0 行, n=1500→640 行)。
        #  ⛔ 已移除的两位(2026-09-19, 实测证据):
        #     · zzshare_daily —— 对 ETF **6/6 全 0 行**, 且其中一次 **18.13s 超时**。
        #       留在链里 = 每只走到尾链的 ETF 白付 0.6s + 18s 超时风险, 收益 0。
        #       (股票链保留它: 它自称科创板 volume 单位正确, 那边另论。)
        #     · akshare_daily —— 对 ETF **恒 0 行**: `stock_zh_a_daily` 走 qfq 口径, ETF 无
        #       qfq, 报 `'date'` KeyError / `No value to decode`。同上一只白付。
        #  ⚠ 每一节都独立可观测: `source_chain.get_stats()` 按节名记 success/fail。
        #
        #  5 etf_em           东财逐只 K线(fund_etf_hist_em, host=push2his.eastmoney.com)。
        #                     定位=补「sina 被封 + baostock 宕机 + 快照陈旧」三叠加的空洞
        #                     (唯一还独立的 host)。⚠ 实测它当前是坏的且坏得快: 12:15 短窗
        #                     正常(35 行/0.46s) → 连打 ~10 次后 1/30/365 天窗口全部
        #                     ConnectionError, 20min 未恢复。故放**链尾** + 独立熔断
        #                     (3 次失败 → 冷却 900s), 真实采集里几乎不会被触达。
        #
        # Sina K线接口对单 IP 有 HTTP 456 反爬限流(连续约 4000 次), 现已在
        # `_fetch_sina_kline` 内做 456/429 分型 + 熔断退避 + 计数可观测(get_sina_kline_stats)。
        if code[0] in ("1", "5"):
            # 批量快照源只在「单日」请求时入链: 它只覆盖一个交易日, 多日请求必被它的
            # 日期守卫拒绝。若让它在链里被拒绝, `source_chain.record` 会记一次 fail →
            # 源健康度里 `etf_snapshot_em` 会出现大量**假失败**(设计性拒绝 ≠ 源坏了),
            # 把正是要用来观测封禁的统计污染掉。所以按请求形态决定它是否入链。
            _etf_sources = []
            if str(start_date).replace("-", "")[:8] == str(end_date).replace("-", "")[:8]:
                _etf_sources.append(
                    ("etf_snapshot_em", lambda: self._fetch_daily_etf_snapshot(code, start_date, end_date)))
            _etf_sources += [
                ("etf_sina_native", lambda: self._fetch_daily_etf_sina_native(code, start_date, end_date)),
                ("etf_sina", lambda: self._fetch_daily_etf_sina(code, start_date, end_date)),
                ("baostock_daily", lambda: _baostock_daily(code, start_date, end_date)),
                ("tencent_daily", lambda: _tencent_daily(code, start_date, end_date)),
                ("etf_em", lambda: self._fetch_daily_etf_em(code, start_date, end_date)),
            ]
            df = first_success(_etf_sources)
        else:
            df = first_success([
                ("sina_kline", lambda: self._fetch_daily_sina(code, start_date, end_date)),
                ("baostock_daily", lambda: _baostock_daily(code, start_date, end_date)),
                ("tencent_daily", lambda: _tencent_daily(code, start_date, end_date)),
                ("zzshare_daily", lambda: _zzshare_daily(code, start_date, end_date)),
                ("akshare_daily", lambda: self._fetch_daily_akshare(code, start_date, end_date)),
            ])

        if df is None or df.empty:
            return pd.DataFrame(columns=daily_cols)

        # ★ #98: 标记**这一份数据是什么口径**, 并在口径与主源不一致时**出声**。
        #   链里混着不复权(sina/baostock/zzshare)与前复权(tencent/akshare),
        #   修前 `first_success` 只给「第一个非空结果」, 调用方拿到 DataFrame 也无从分辨。
        _src = df.attrs.get("source")
        _cal = _SOURCE_ADJUST.get(_src) if _src else None
        if _cal:
            df.attrs["adjust"] = _cal
            if _cal != _SOURCE_ADJUST["sina_kline"]:
                # 主源是**不复权**; 由不复权源兜底本身没问题(同一口径),
                # 换成**前复权**源才是口径切换 —— 这正是「混用」发生的那一刻, 必须留痕。
                logger.warning(
                    "日线口径切换: %s [%s] 由 %s 源应答(该源=%s, 主源=%s) — "
                    "同一 symbol 不同时间取到的数据可能不同口径",
                    code, f"{start_date}~{end_date}", _src, _cal,
                    _SOURCE_ADJUST["sina_kline"])
                # ⚠⚠ 2026-09-27 注记（账本 `W50` ③）：**上面这条 warning 目前【没有受众】。**
                #   ⭐ 实测（`W50` 格内一手枚举）：全仓 8 个 `stock_daily` 写者**一个都不读** `.attrs`，
                #     而 `PRAGMA table_info(stock_daily)` **也没有** `source`/`adjust`/`caliber` 列
                #     ⇒ ⭐ **标记既不进库、也没人读** ⇒ 这条 warning **今天只写进日志**。
                #   ⚠ **本笔⛔ 不改它**（它本身是对的 —— 它正是「口径切换必须留痕」那条的实现）；
                #     ⭐ 只把「受众不存在」这个事实钉在这里，⛔ 免得下一个人以为有人在消费它。
        else:
            # 没标记(如缓存里是旧条目) ⇒ 如实标 unknown, **不默认成主源**
            df.attrs["adjust"] = "unknown"

        # Don't cache bad data — it would poison future calls
        #
        # ★ #98（2026-09-26）：**「坏数据」这一类里，原来漏了「口径不对的数据」。**
        #   上面那个 `close > 0` 只挡「空/非正」；而**前复权源兜底答出的 frame 既有值、
        #   也 `> 0`** ⇒ ⭐ 它**通过**那道判据，被写进**主源（不复权）的那个键**
        #   ⇒ 24h 内被无声复用 = **口径静默切换**（`df.attrs["adjust"]` 只在你这一次拿到的
        #   frame 上标了，⛔ 下一次直接命中缓存的调用方看不到）。
        #   ⚠ 与既有注释同一句话：它**poison future calls** —— 只是原判据没覆盖这一种。
        #   ⇒ 口径门：**只缓存与主源同口径的**（`_SOURCE_ADJUST["sina_kline"]`）。
        #   ⛔ 不是「关掉缓存」—— 主源正常时**照旧写**（见下方断言与回归锁）。
        #   ⚠ 口径不一致时**不写也不删**：能走到这里说明 `_cache_get` 本就返回 None，
        #     没有可删的条目；删了反而会误伤别的路径。
        _cal_now = df.attrs.get("adjust")
        _cal_ok = (_cal_now == _SOURCE_ADJUST["sina_kline"])
        if not _cal_ok:
            logger.warning(
                "日线跳过缓存: %s [%s] 本次口径=%s ≠ 主源口径=%s ⇒ 不写入主源缓存键"
                "（避免 24h 内被无声复用成另一种口径）",
                code, f"{start_date}~{end_date}", _cal_now,
                _SOURCE_ADJUST["sina_kline"])
        close_vals = df.get("close")
        if _cal_ok and close_vals is not None and (close_vals > 0).any():
            self._cache_set(cache_key, df, TTL_24H)
        elif close_vals is not None and not (close_vals > 0).any():
            # Bad data: clear cache so primary path retries next time
            self._cache_delete(cache_key)
        return df

    # ------------------------------------------------------------------
    # Public API -- trade calendar
    # ------------------------------------------------------------------

    def get_trade_calendar(self) -> pd.DataFrame:
        """Get A-share trading calendar.

        Uses ``ak.tool_trade_date_hist_sina()`` which is tested and working
        (Sina-backed, 8797 rows).

        Returns
        -------
        pd.DataFrame
            Columns: trade_date, is_trading_day.
        """
        cache_key = self._build_cache_key("trade_calendar")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        try:
            import akshare as ak

            raw = ak.tool_trade_date_hist_sina()
            if not isinstance(raw, pd.DataFrame) or raw.empty:
                return pd.DataFrame(columns=_CALENDAR_COLUMNS)

            df: pd.DataFrame = raw.copy()

            col_map: dict[str, str] = {}
            for col in df.columns:
                if col in ("trade_date", "日期", "date"):
                    col_map[col] = "trade_date"
            df = df.rename(columns=col_map)

            if "trade_date" in df.columns:
                df["trade_date"] = df["trade_date"].astype(str)
                df["is_trading_day"] = True
                df = df[["trade_date", "is_trading_day"]]
            else:
                df = pd.DataFrame(columns=_CALENDAR_COLUMNS)

            df = df[_CALENDAR_COLUMNS].reset_index(drop=True)
        except Exception:
            logger.exception("Failed to fetch trade calendar via akshare")
            return pd.DataFrame(columns=_CALENDAR_COLUMNS)

        self._cache_set(cache_key, df, TTL_24H)
        return df

    # ------------------------------------------------------------------
    # Public API -- northbound flow
    # ------------------------------------------------------------------

    def get_northbound_flow(self) -> pd.DataFrame:
        """Get northbound (沪深港通) capital flow summary from Sina.

        Sina provides northbound flow data via a separate JSON endpoint.

        Returns
        -------
        pd.DataFrame
            Columns: date, net_flow, buy_amount, sell_amount.
        """
        cache_key = self._build_cache_key("northbound_flow")

        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        nb_cols = ["date", "net_flow", "buy_amount", "sell_amount"]

        # Try Sina's northbound flow API
        import json as _json

        url = (
            "https://vip.stock.finance.sina.com.cn/q/go.php/vInvestConsult/"
            "kind/hgtotal/index.phtml?format=json"
        )
        req = urllib.request.Request(url, headers={"Referer": SINA_REFERER})

        self._rate_limit()

        try:
            with _urlopen(req, timeout=15) as resp:
                raw_text = resp.read().decode(SINA_ENCODING, errors="replace")
        except Exception:
            logger.warning("Failed to fetch northbound flow from Sina", exc_info=True)
            # Fall back to akshare if available
            try:
                import akshare as ak

                # ⚠⚠ 2026-09-22：同 `akshare_client.py` 的 `get_northbound_flow` ——
                #   `symbol="北上"` 恒 KeyError（akshare 1.18.79 只认 北向资金/沪股通/深股通），
                #   而北向自 2024-08-19 停披露 ⇒ **本路径当前无生产调用者**（pipeline 已显式跳过）。
                #   **不要为了消掉报错去改 symbol** —— 那会把源端只有日期的占位行写进
                #   `northbound_flow`。历史回补走 `backfill_northbound.py`。
                raw = ak.stock_hsgt_hist_em(symbol="北上")
                if isinstance(raw, pd.DataFrame) and not raw.empty:
                    raw = raw.copy()
                    nb_map = {
                        "日期": "date",
                        "当日成交净买额": "net_flow",
                        "买入成交额": "buy_amount",
                        "卖出成交额": "sell_amount",
                    }
                    raw = raw.rename(columns=nb_map)
                    keep = [c for c in nb_cols if c in raw.columns]
                    df_fb = raw[keep]
                    for col in nb_cols:
                        if col not in df_fb.columns:
                            df_fb[col] = None
                    df_fb = df_fb[nb_cols].reset_index(drop=True)
                    # Write to primary cache key so next call hits cache, not Sina retry
                    self._cache_set(cache_key, df_fb, TTL_QUOTE)
                    return df_fb
            except Exception:
                logger.warning("akshare northbound fallback also failed", exc_info=True)
            return pd.DataFrame(columns=nb_cols)

        # Parse Sina JSON response
        records: list[dict] = []
        try:
            data = _json.loads(raw_text)
            if isinstance(data, list):
                for item in data:
                    records.append({
                        "date": str(item.get("date", "")),
                        "net_flow": self._safe_float(str(item.get("net", item.get("net_buy", "0")))),
                        "buy_amount": self._safe_float(str(item.get("buy", item.get("buy_amount", "0")))),
                        "sell_amount": self._safe_float(str(item.get("sell", item.get("sell_amount", "0")))),
                    })
        except Exception:
            logger.warning("Failed to parse Sina northbound JSON", exc_info=True)
            return pd.DataFrame(columns=nb_cols)

        if not records:
            return pd.DataFrame(columns=nb_cols)

        df = pd.DataFrame(records)
        for col in nb_cols:
            if col not in df.columns:
                df[col] = 0.0 if col != "date" else ""
        df = df[nb_cols].reset_index(drop=True)

        self._cache_set(cache_key, df, TTL_QUOTE)
        return df
