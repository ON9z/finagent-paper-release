"""AsOfDataProvider —— 时点数据墙（缺陷 1 / 阶段①第二步）。

重放引擎的「防作弊」地基：所有历史数据访问都锚定在 ``as_of`` 时刻，只暴露
``≤ as_of`` 已知的数据；访问未来数据直接抛 ``LookaheadError``，不静默降级。

设计要点：
- 日线 ``stock_daily`` 的「当日 bar 是否已知」取决于 as_of 是否已过收盘(15:00)：
  盘中 14:57 时，当日的收盘/涨幅等**未知**，只能取到前一交易日。
- 分钟线 ``minute_bars`` 用 ``timestamp``(TEXT "YYYY-MM-DD HH:MM:SS") 字典序比较，
  与 as_of 字符串比较即可得到「≤ 当前时刻」的 bar。
- 读**只读**真实库（market_data.db / minute_bars.db），绝不写。
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, time, timedelta, date as _date
from typing import Iterable, Optional

from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源

MARKET_DATA_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MINUTE_BARS_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

_CLOSE_TIME = time(15, 0)  # A股收盘时刻：日线 bar 自此「已知」

# 白名单：允许查询的列（防 SQL 注入 + 明确暴露面）。
_DAILY_FIELDS = {
    "open", "high", "low", "close", "pre_close", "volume", "amount",
    "turnover", "change_pct", "pe_ttm", "pb", "total_mv", "circ_mv",
    "amplitude", "limit_up", "limit_down",
}
_MINUTE_FIELDS = {"open", "high", "low", "close", "volume", "amount"}


class LookaheadError(Exception):
    """访问晚于 as_of 的数据（未来数据）时抛出。"""


class AsOfDataProvider:
    """点状时间数据提供器：``get(t, symbol, field)`` 只返回 ``≤ t`` 的数据。"""

    def __init__(
        self,
        as_of: datetime,
        market_db: str = MARKET_DATA_DB,
        minute_db: str = MINUTE_BARS_DB,
    ):
        if not isinstance(as_of, datetime):
            raise TypeError("as_of must be a datetime")
        self.as_of = as_of
        self._market_db = market_db
        self._minute_db = minute_db

    # ------------------------------------------------------------------
    # 时点边界
    # ------------------------------------------------------------------

    @property
    def daily_through(self) -> _date:
        """最近一个「日线 bar 已完整可知」的交易日日期。

        盘中(as_of < 15:00) 当日 bar 未收盘 → 只能到前一交易日；
        盘后(as_of ≥ 15:00) 当日 bar 已收盘 → 含当日。
        用 ``date - 1day`` 而非交易日历：查询 ``date <= daily_through`` 自然跳过周末/节假日。
        """
        if self.as_of.time() >= _CLOSE_TIME:
            return self.as_of.date()
        return self.as_of.date() - timedelta(days=1)

    def _guard(self, t: datetime) -> None:
        if t > self.as_of:
            raise LookaheadError(
                f"未来数据访问被拒: 请求 {t.isoformat()} > as_of {self.as_of.isoformat()}"
            )

    def _minute_asof_str(self) -> str:
        return self.as_of.strftime("%Y-%m-%d %H:%M:%S")

    def advance(self, new_as_of: datetime) -> "AsOfDataProvider":
        """把数据墙推进到新时刻（仅用于驱动器逐 tick 推进，禁止回退）。"""
        if new_as_of < self.as_of:
            raise LookaheadError(
                f"as_of 不能回退: {new_as_of.isoformat()} < {self.as_of.isoformat()}"
            )
        self.as_of = new_as_of
        return self

    # ------------------------------------------------------------------
    # 日线
    # ------------------------------------------------------------------

    def daily(self, symbol: str, field: str, offset: int = 0) -> Optional[float]:
        """取 ``symbol`` 距 daily_through 倒数第 ``offset`` 个交易日的 ``field``。

        ``offset=0`` 为最近一个完整交易日。返回 None 表示无数据。
        """
        if field not in _DAILY_FIELDS:
            raise ValueError(f"非法日线字段: {field}")
        if offset < 0:
            raise ValueError("offset 必须 >= 0")
        conn = sqlite3.connect(self._market_db, timeout=5)
        try:
            row = conn.execute(
                f"SELECT {field} FROM stock_daily "
                "WHERE code=? AND date<=? ORDER BY date DESC LIMIT 1 OFFSET ?",
                (symbol, self.daily_through.isoformat(), offset),
            ).fetchone()
            return None if row is None else row[0]
        finally:
            conn.close()

    def daily_history(
        self, symbol: str, fields: Optional[Iterable[str]] = None, n: int = 20
    ) -> list[dict]:
        """最近 ``n`` 个完整交易日 bar（升序，最旧→最新）。

        ``fields`` 缺省返回全部日线字段。
        """
        if fields is None:
            cols = sorted(_DAILY_FIELDS)
        else:
            cols = list(fields)
            for f in cols:
                if f not in _DAILY_FIELDS:
                    raise ValueError(f"非法日线字段: {f}")
        sel = ", ".join(cols)
        conn = sqlite3.connect(self._market_db, timeout=5)
        try:
            rows = conn.execute(
                f"SELECT date, {sel} FROM stock_daily "
                "WHERE code=? AND date<=? ORDER BY date DESC LIMIT ?",
                (symbol, self.daily_through.isoformat(), n),
            ).fetchall()
            # 倒序取回后翻转为升序
            rows = rows[::-1]
            return [
                {"date": r[0], **{c: r[i + 1] for i, c in enumerate(cols)}}
                for r in rows
            ]
        finally:
            conn.close()

    def daily_series(self, symbol: str, field: str, n: int) -> list[float]:
        """最近 ``n`` 个完整交易日的 ``field`` 序列（升序，含 None 占位）。

        用于动量等需要连续序列的计算（对应 ``_tr5``「含当日」口径调用方自行处理）。
        """
        hist = self.daily_history(symbol, fields=[field], n=n)
        return [h[field] for h in hist]

    # ------------------------------------------------------------------
    # 分钟线
    # ------------------------------------------------------------------

    def minute(self, symbol: str, field: str, offset: int = 0) -> Optional[float]:
        """取 ``symbol`` 距 as_of 倒数第 ``offset`` 根分钟 bar 的 ``field``。"""
        if field not in _MINUTE_FIELDS:
            raise ValueError(f"非法分钟字段: {field}")
        if offset < 0:
            raise ValueError("offset 必须 >= 0")
        conn = sqlite3.connect(self._minute_db, timeout=5)
        try:
            row = conn.execute(
                f"SELECT {field} FROM minute_bars "
                "WHERE code=? AND timestamp<=? ORDER BY timestamp DESC LIMIT 1 OFFSET ?",
                (symbol, self._minute_asof_str(), offset),
            ).fetchone()
            return None if row is None else row[0]
        finally:
            conn.close()

    def minute_history(
        self, symbol: str, fields: Optional[Iterable[str]] = None, n: int = 20
    ) -> list[dict]:
        """最近 ``n`` 根分钟 bar（升序，最旧→最新），含 timestamp。"""
        if fields is None:
            cols = sorted(_MINUTE_FIELDS)
        else:
            cols = list(fields)
            for f in cols:
                if f not in _MINUTE_FIELDS:
                    raise ValueError(f"非法分钟字段: {f}")
        sel = ", ".join(cols)
        conn = sqlite3.connect(self._minute_db, timeout=5)
        try:
            rows = conn.execute(
                f"SELECT timestamp, {sel} FROM minute_bars "
                "WHERE code=? AND timestamp<=? ORDER BY timestamp DESC LIMIT ?",
                (symbol, self._minute_asof_str(), n),
            ).fetchall()[::-1]
            return [
                {"timestamp": r[0], **{c: r[i + 1] for i, c in enumerate(cols)}}
                for r in rows
            ]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # 元数据
    # ------------------------------------------------------------------

    def meta(self, symbol: str) -> dict:
        """股票元信息（name/market/is_st）。ST 状态随时间变化，理想情况应取
        as_of 时刻的 ST 状态；⚠ 本函数只能给**当前名字前缀**（总账 #201 已把死列
        `stocks.is_st` 全部换成名字前缀）⇒ 重放近期历史误差可忽略，
        远期回放需另建时点 ST 表（阶段④）。"""
        conn = sqlite3.connect(self._market_db, timeout=5)
        try:
            row = conn.execute(
                "SELECT name, market FROM stocks WHERE code=?", (symbol,)
            ).fetchone()
            if row is None:
                return {"name": "", "market": "", "is_st": 0}
            return {"name": row[0] or "", "market": row[1] or "",
                    "is_st": 1 if is_st_name(row[0]) else 0}
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # 通用入口（缺陷 1 的「未来访问抛异常」显式语义）
    # ------------------------------------------------------------------

    def get(self, symbol: str, field: str, t: Optional[datetime] = None) -> Optional[float]:
        """通用点查询。``t`` 缺省为 as_of；显式传 ``t > as_of`` 抛 ``LookaheadError``。

        字段优先按分钟线解析（盘中字段），否则按日线解析。
        """
        if t is not None:
            self._guard(t)
        if field in _MINUTE_FIELDS and field in _DAILY_FIELDS:
            # 两表都有该字段时，盘中优先取分钟、盘后取日线（收盘值）。
            if self.as_of.time() >= _CLOSE_TIME:
                return self.daily(symbol, field)
            return self.minute(symbol, field)
        if field in _MINUTE_FIELDS:
            return self.minute(symbol, field)
        if field in _DAILY_FIELDS:
            return self.daily(symbol, field)
        raise ValueError(f"未知字段: {field}")
