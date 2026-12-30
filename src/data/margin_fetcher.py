"""融资融券余额数据 — 东方财富直连（替代 AKShare 超时）。

数据源: RPTA_RZRQ_LSHJ（两融历史合计）
关键字段:
  DIM_DATE  — 日期
  RZYE      — 融资余额(元) — 杠杆情绪核心指标
  RZMRE     — 融资买入额(元)
  NEW       — 两融差值

融资余额变化 = 杠杆情绪方向:
  余额增加 → 杠杆资金看多 → 情绪偏多
  余额减少 → 杠杆资金撤退 → 情绪偏空

Usage:
    from src.data.margin_fetcher import MarginFetcher
    mf = MarginFetcher()
    rows = mf.fetch_recent(days=5)
    # [{"date": "2026-08-12", "margin_balance": 2647383275810, ...}, ...]
"""

import json, sqlite3, threading, urllib.request
from datetime import date, datetime
from typing import Optional

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

API_URL = ("https://datacenter-web.eastmoney.com/api/data/v1/get"
           "?reportName=RPTA_RZRQ_LSHJ&columns=ALL"
           "&pageNumber=1&pageSize={page_size}"
           "&sortColumns=DIM_DATE&sortTypes=-1")
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.eastmoney.com"}
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CACHE_TTL = 3600  # 1小时


class MarginFetcher:
    """融资融券余额获取器（东方财富直连）。"""

    def __init__(self):
        self._cache: Optional[list] = None
        self._cache_time: float = 0
        self._lock = threading.Lock()

    def fetch_recent(self, days: int = 30, force: bool = False) -> list[dict]:
        """拉取最近 N 天融资融券余额。返回 list[dict]。"""
        import time
        now = time.time()
        with self._lock:
            if not force and self._cache and (now - self._cache_time) < CACHE_TTL:
                return self._cache

        try:
            url = API_URL.format(page_size=days)
            req = urllib.request.Request(url, headers=HEADERS)
            raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
            d = json.loads(raw)
            data = (d.get("result") or {}).get("data") or []
            rows = []
            for r in data:
                date_str = str(r.get("DIM_DATE", ""))[:10]
                if not date_str or date_str.startswith("1900"):
                    continue
                rows.append({
                    "date": date_str,
                    "margin_balance": float(r.get("RZYE", 0) or 0),   # 融资余额
                    "margin_buy": float(r.get("RZMRE", 0) or 0),     # 融资买入额
                    # 09-17 修 #97: 原为 `0.0  # 无融券, 用 0 占位` —— **把「不知道」写成了「是零」**。
                    # 后果(实库实测): 09-02~09-15 连续 10 天 short_balance=0.0 / total_balance=NULL,
                    # 融券余额被伪造成崩塌到 0; 且 0.0 让下游 `is None` 守卫全部失效(它以为真有数据)。
                    # 东财 RPTA_RZRQ_LSHJ 确实无融券字段 → 正确做法是写 **NULL(未知)**, 不是 0.0。
                    # 真正的融券数据由 akshare(全历史单次调用) 提供, 见 backup_task.bat 的 margin 步骤。
                    "short_balance": None,
                    # #97 追加(2026-09-20): `total_balance` = 融资余额 + 融券余额。
                    # 本源的融券字段拿不到 ⇒ **总额也拿不到**(不是「总额=融资额」)。
                    # 修前这里**连键都没有**, INSERT 也就静默省略了该列 ⇒ 落库为 NULL。
                    # 值不变(仍 NULL), 但「显式」与「省略」大不相同: 读者要能分清
                    # 「源给不出这个字段」和「写的时候忘了」。
                    # 真值由 akshare `macro_china_market_margin_sh/_sz` 提供(见 backup_task.bat)。
                    "total_balance": None,
                    "net_change": float(r.get("NEW", 0) or 0),       # 两融差值
                })
            rows.sort(key=lambda x: x["date"])
            with self._lock:
                self._cache = rows
                self._cache_time = now
            return rows
        except Exception as e:
            logger.debug("Margin fetch: %s", e)
            return self._cache or []

    def store_to_db(self, days: int = 30) -> int:
        """拉取并存入 margin_trading 表。返回存储行数。"""
        rows = self.fetch_recent(days, force=True)
        if not rows:
            return 0
        conn = sqlite3.connect(DB, timeout=30)
        stored = 0
        for r in rows:
            # #97 追加: `total_balance` 列**显式列出并传 NULL**（= 本源的融券字段拿不到,
            # 总额因此也拿不到）。修前这里是**静默省略** —— 对数据库而言结果一样(都是 NULL),
            # 但读者无法区分「源给不出」与「忘了写」。显式写出后, 这个区别在代码里可见。
            # ⚠ `INSERT OR IGNORE`: 行已存在则**整条跳过**。这是刻意的 —— 用 NULL 去覆盖
            #   一条已有的真实值会毁数据。副作用是它**不能自愈**旧的伪造 0.0 行;
            #   那类修复必须走显式脚本(见 `backfill_margin_2016.py` 的 INSERT OR REPLACE)。
            conn.execute(
                "INSERT OR IGNORE INTO margin_trading"
                "(date, margin_balance, margin_buy, short_balance, total_balance) "
                "VALUES(?,?,?,?,?)",
                (r["date"], r["margin_balance"], r["margin_buy"], r["short_balance"],
                 r.get("total_balance")))
            stored += 1
        conn.commit()
        conn.close()
        logger.info("Margin stored: %d rows (latest %s)", stored, rows[-1]["date"])
        return stored

    def get_margin_change(self, days: int = 5) -> float:
        """计算融资余额的 5 日变化率(%)。正=杠杆加仓, 负=杠杆撤退。"""
        rows = self.fetch_recent(days + 1)
        if len(rows) < 2:
            return 0.0
        latest = rows[-1]["margin_balance"]
        prev = rows[0]["margin_balance"]
        if prev <= 0:
            return 0.0
        return round((latest - prev) / prev * 100, 3)


_mf: Optional[MarginFetcher] = None
_mf_lock = threading.Lock()

def get_margin_fetcher() -> MarginFetcher:
    global _mf
    if _mf is None:
        with _mf_lock:
            if _mf is None:
                _mf = MarginFetcher()
    return _mf
