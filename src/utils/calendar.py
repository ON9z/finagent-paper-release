"""China A-share trading calendar utilities.

Generates and manages the trading calendar. Uses akshare to fetch the
official calendar, with a local cache for offline use.
"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd

# 交易日历本地缓存（避免每次实例化都卡在 akshare 网络请求）
CALENDAR_CACHE_FILE = Path(r"<EXCLUDED_DATA_ROOT>\trading_calendar.json")
_AKSHARE_FETCH_TIMEOUT = 5.0  # akshare 交易日历请求超时（秒）

# ⚠ 2026-09-26 加：本模块原来【一个 logger 都没有】。
#   ⭐ 而我要在 `_generate_fallback` 里出声 ⇒ 必须先有它。
#   ⚠ 教训（同日、另一个模块）：我在 `limitup_pool_mairui.py` 里写过 `logger.warning`，
#     而那个模块根本没有 `logger` ⇒ 会在 `except` 里抛 NameError ⇒ **把静默失败变成崩溃**。
#   ⇒ 判据：**写任何输出之前，先确认这个名字在【本模块】存在**（本仓准则 19）。
import logging as _logging
_logger = _logging.getLogger(__name__)


class TradingCalendar:
    """Manages the China A-share trading calendar.

    Usage:
        cal = TradingCalendar()
        cal.is_trading_day(date(2026, 7, 27))  # -> True/False
        cal.next_trading_day(date(2026, 7, 24))  # -> next trading date
        cal.trading_days_between(start, end)  # -> list of trading dates
    """

    def __init__(self):
        self._calendar: dict[date, bool] = {}
        self._trading_dates: list[date] = []
        self._loaded = False
        # ⭐ 2026-09-26（账本 `#127`）：**是否在用兜底日历**（只按周一~周五、不含节假日）。
        #   ⚠ 默认 False；`_generate_fallback()` 会置 True。
        #   ⇒ ⭐ 消费者**可以查**它，⛔ 而不只是"能在日志里看到"。
        self.is_fallback = False

    def load(self) -> None:
        """Load trading calendar from local cache → akshare (timeout) → fallback."""
        if self._loaded:
            return

        # 1. 本地缓存（秒级，避免卡在 akshare 网络请求）
        if self._load_cache():
            return

        # 2. akshare 带线程超时（网络不稳定时 5 秒内放弃，不再无限挂起）
        try:
            if self._fetch_akshare(timeout=_AKSHARE_FETCH_TIMEOUT):
                self._save_cache()
                return
        except Exception:
            pass

        # 3. Fallback: 工作日生成（无节假日排除）
        self._generate_fallback()

    def _load_cache(self) -> bool:
        """从本地 JSON 缓存加载交易日历。"""
        try:
            if not CALENDAR_CACHE_FILE.exists():
                return False
            data = json.loads(CALENDAR_CACHE_FILE.read_text(encoding="utf-8"))
            dates = data.get("dates", [])
            if not dates:
                return False
            for ds in dates:
                d = datetime.strptime(ds, "%Y-%m-%d").date()
                self._calendar[d] = True
                self._trading_dates.append(d)
            self._trading_dates.sort()
            self._loaded = True
            return True
        except Exception:
            return False

    def _save_cache(self) -> None:
        """保存交易日历到本地 JSON 缓存。"""
        try:
            dates = [d.strftime("%Y-%m-%d") for d in self._trading_dates]
            CALENDAR_CACHE_FILE.write_text(
                json.dumps({"dates": dates}), encoding="utf-8"
            )
        except Exception:
            pass

    def _fetch_akshare(self, timeout: float = 5.0) -> bool:
        """在线程中拉取 akshare 交易日历，超时返回 False（不阻塞主流程）。"""
        import threading

        result: dict = {}

        def _run():
            try:
                import akshare as ak
                result["df"] = ak.tool_trade_date_hist_sina()
            except Exception as e:
                result["err"] = e

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        t.join(timeout)
        if "df" not in result:
            return False  # 超时或失败

        df = result["df"]
        if df is None or len(df) == 0:
            return False
        trade_date_col = df.columns[0]
        for _, row in df.iterrows():
            d = row[trade_date_col]
            if isinstance(d, str):
                d = datetime.strptime(d, "%Y-%m-%d").date()
            elif isinstance(d, datetime):
                d = d.date()
            self._calendar[d] = True
            self._trading_dates.append(d)
        self._trading_dates.sort()
        self._loaded = True
        return True

    def _generate_fallback(self, years_back: int = 5, years_forward: int = 2) -> None:
        """Generate a fallback calendar (weekdays only, no holiday exclusion).

        ⚠⚠ 2026-09-26 加（账本 `#127` 的第 4 个成员）：**兜底本身是【设计】的
        （`load()` 的 docstring 逐字「local cache → akshare (timeout) → fallback」），
        但它原来【完全静默】—— ⛔ 调用方分不出「用的是真日历」还是「周一~周五都算交易日」。**

        ⭐ 后果不是抽象的：**这个兜底把【节假日】当成交易日** ⇒
        `is_trading_day` / `prev_trading_day` / `add_trading_days` 的**每一个消费者**
        在节假日上会拿到**错的答案**，而**没有任何信号**。
        ⚠ 具体到本仓自己的用法：`src/web_server.py::data_freshness_stale`（`#79`）
        就是拿 `prev_trading_day` 判「上一个交易日」的。

        ⇒ ⛔ **本函数【不改行为】**（降级是声明的设计）。只加两样：
          ① `self.is_fallback` 标志 —— ⭐ 让调用方**可以查**（不只是"能在日志里看到"）；
          ② 一条 warning —— ⭐ 让它在**没人主动查**的时候也能被看见。
        """
        today = date.today()
        start = date(today.year - years_back, 1, 1)
        end = date(today.year + years_forward, 12, 31)

        current = start
        while current <= end:
            if current.weekday() < 5:  # Mon-Fri
                self._calendar[current] = True
                self._trading_dates.append(current)
            current += timedelta(days=1)
        self._loaded = True
        # ⭐ 让「我正在用兜底日历」这件事**可查**（⛔ 不影响任何返回值/排序）
        self.is_fallback = True
        _logger.warning(
            "交易日历已降级为【兜底】：只按周一~周五生成、**不含节假日** ⇒ "
            "is_trading_day / prev_trading_day / add_trading_days 在节假日上会给出**错的答案**。"
            "（缓存文件 %s 读不到，且 akshare 也没取到）", CALENDAR_CACHE_FILE)

    def is_trading_day(self, d: date) -> bool:
        """Check if a date is a trading day."""
        self.load()
        return self._calendar.get(d, False)

    def next_trading_day(self, d: Optional[date] = None) -> date:
        """Get the next trading day on or after d (default: today)."""
        self.load()
        if d is None:
            d = date.today()
        while d <= self._trading_dates[-1]:
            if self.is_trading_day(d):
                return d
            d += timedelta(days=1)
        return d

    def prev_trading_day(self, d: Optional[date] = None) -> date:
        """Get the previous trading day on or before d (default: today)."""
        self.load()
        if d is None:
            d = date.today()
        while d >= self._trading_dates[0]:
            if self.is_trading_day(d):
                return d
            d -= timedelta(days=1)
        return d

    def trading_days_between(self, start: date, end: date) -> list[date]:
        """Get all trading days between start and end (inclusive)."""
        self.load()
        return [d for d in self._trading_dates if start <= d <= end]

    def trading_days_count(self, start: date, end: date) -> int:
        """Count trading days between start and end (inclusive)."""
        return len(self.trading_days_between(start, end))

    def most_recent_trading_day(self) -> date:
        """Get the most recent trading day (today or last trading day)."""
        return self.prev_trading_day(date.today())

    def add_trading_days(self, d: date, n: int) -> date:
        """Add n trading days to date d.

        ⚠⚠ **2026-09-26 修（账本 `#101`）：加了【日历上/下界判据】—— 原来是【无界热循环】。**

        **原实现**：`while remaining > 0: current += timedelta(days=direction);
        if self.is_trading_day(current): remaining -= 1` —— ⭐ **循环只有「遇到交易日」这一个出口**。

        **⚠ 为什么它会【永不返回】**（我 2026-09-26 实测，⛔ 非推断）：
        `is_trading_day` 的实现是 **`self._calendar.get(d, False)`** ⇒ ⭐ **「日历里没有这个日期」
        与「这天不是交易日」返回的是【同一个 False】**。而日历的界实测是
        **1990-12-19 … 2026-12-31（8,797 个交易日）** ⇒ 越过任一端之后，
        `is_trading_day` **对任何日期都恒为 False**（实测 2027-01-01/2027-06-01/2030-01-01 全 False；
        1980-01-01 亦然）⇒ ⭐ **`remaining` 永不递减 ⇒ 死循环**，而且**无 sleep ⇒ 吃满一个核**。

        ⚠ 原判词只写了**上界**；我实测**下界同样会死循环**（`direction = -1` 时）⇒ 本修法是**双向**的。

        **修法**：先取日历两端（`load()` 保证非空），循环内每次步进后越界就 **`raise ValueError`** ——
        ⛔ **不用「循环次数上限」兜底**（那只是把永久自旋换成**静默返回错日期**）；
        ⭐ **要抛，让上游看见**。
        """
        self.load()
        if n == 0:
            return d
        direction = 1 if n > 0 else -1
        remaining = abs(n)
        current = d
        # ⚠ 两端都要取：`_trading_dates` 实测已排序（首 1990-12-19 / 末 2026-12-31）
        lo, hi = self._trading_dates[0], self._trading_dates[-1]
        while remaining > 0:
            current += timedelta(days=direction)
            if current > hi:
                raise ValueError(
                    "add_trading_days 超出日历上界 %s（请求 %s + %d 个交易日）—— 日历需先扩充"
                    % (hi, d, n))
            if current < lo:
                raise ValueError(
                    "add_trading_days 超出日历下界 %s（请求 %s + %d 个交易日）—— 日历需先扩充"
                    % (lo, d, n))
            if self.is_trading_day(current):
                remaining -= 1
        return current

    def to_dataframe(self) -> pd.DataFrame:
        """Convert calendar to DataFrame."""
        self.load()
        return pd.DataFrame({
            "date": self._trading_dates,
            "is_trading_day": True,
        })


# Global singleton
_calendar_instance: Optional[TradingCalendar] = None


def get_calendar() -> TradingCalendar:
    """Get the global trading calendar instance."""
    global _calendar_instance
    if _calendar_instance is None:
        _calendar_instance = TradingCalendar()
        _calendar_instance.load()
    return _calendar_instance
