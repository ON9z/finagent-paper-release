"""FinAgent Web Dashboard — built-in HTTP server with REST API.

Run: python -m src.web_server
Open: http://localhost:8888

Zero extra dependencies — uses Python built-in http.server + json.
"""

import json
import os
import re
import socket
import sys
import threading
import time
from datetime import date, datetime, timedelta
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from typing import Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

PORT = 8888
# 2027-01-01: bind loopback by default; set FINAGENT_WEB_HOST=0.0.0.0 explicitly to expose on a network.
HOST = os.environ.get("FINAGENT_WEB_HOST", "127.0.0.1")
WEB_DIR = Path(__file__).parent / "web" / "static"
_daemon_instance = None  # Global daemon reference
# ── 守护实例生命周期（2026-09-19 修 A7 余项 #74/#72；见 docs/backlog-master-20260917.md）──
# WHY：#74「`_daemon_instance is None` = **永远无守护**」—— 原启动路径
#   `try: _daemon_instance = TradingDaemon(); .start() except: print(...)` 里，
#   构造/启动一旦抛异常，实例**永久为 None**，而守护那侧写的是
#   `if _daemon_instance is not None:` ⇒ **整块跳过、永不介入** ⇒ 静默失去守护。
#   启动路径**可达**（except 只 print，无重试无告警）。
#   ⇒ 与记忆 `work-style-selfheal-needs-target` 同形：**自愈的前提是被守护对象存在**。
# FIX：把「创建实例」收敛成**唯一一处** `_spawn_daemon()`，启动与守护共用它；
#   守护在实例为 None 时**重建**，并带**退避**（#72：无退避曾致单分钟 190 次重启）。
_DAEMON_SPAWN_FAILS = 0          # 连续重建失败次数（退避用）
_DAEMON_SPAWN_COOLDOWN_UNTIL = 0.0
_DAEMON_SPAWN_COOLDOWN = 600.0   # 连续失败 3 次后冷却 10 分钟（#72 的退避）


def _spawn_daemon() -> tuple[bool, str]:
    """**唯一**创建/启动 TradingDaemon 的地方（启动路径与守护共用）。

    ⚠ 为什么必须唯一：另一处创建点 = **可能存在第二个交易实例 = 重复下单**（#76 的同族风险）。
      本函数在 `_state_lock` 下先确认「没有活着的实例」，再创建 ⇒ 天然拒绝双实例。
    ⚠ 为什么带退避（#72）：原守护无退避，遇到过单分钟 190 次重启风暴。
    ⚠ 失败**必须留痕**：不只在返回值里，还要写 `_health_status`（原实现只 print 一行）。
    """
    global _daemon_instance, _DAEMON_SPAWN_FAILS, _DAEMON_SPAWN_COOLDOWN_UNTIL
    import time as _t
    with _state_lock:
        # 已有活着的实例 ⇒ 不重复创建（防双实例重复下单）
        cur = _daemon_instance
        if cur is not None:
            th = getattr(cur, "_thread", None)
            if th is not None and th.is_alive():
                return True, "already-running"
        if _t.time() < _DAEMON_SPAWN_COOLDOWN_UNTIL:
            return False, (f"退避中(连续失败 {_DAEMON_SPAWN_FAILS} 次, "
                           f"冷却至 {_t.strftime('%H:%M:%S', _t.localtime(_DAEMON_SPAWN_COOLDOWN_UNTIL))})")
        try:
            from src.agent.trading_daemon import TradingDaemon
            _daemon_instance = TradingDaemon()
            _daemon_instance.start()
            _DAEMON_SPAWN_FAILS = 0
            _health_status["daemon_spawn"] = f"ok {datetime.now():%H:%M:%S}"
            return True, "spawned"
        except Exception as e:                      # noqa: BLE001
            _DAEMON_SPAWN_FAILS += 1
            if _DAEMON_SPAWN_FAILS >= 3:
                _DAEMON_SPAWN_COOLDOWN_UNTIL = _t.time() + _DAEMON_SPAWN_COOLDOWN
            _health_status["daemon_spawn"] = (
                f"FAIL x{_DAEMON_SPAWN_FAILS} {datetime.now():%H:%M:%S}: {e}")
            _health_logger.warning("TradingDaemon 创建/启动失败 (第 %d 次): %s",
                                   _DAEMON_SPAWN_FAILS, e)
            return False, str(e)


def _spawn_scheduler() -> tuple[bool, str]:
    """⭐ 唯一创建/启动 `TradingScheduler` 的地方（启动路径与守护共用；账本 `#147`）。

    ⚠ 镜像 `_spawn_daemon()`（同文件 `:42`）的形状：**唯一创建点 + 退避 + 失败写 `_health_status`**
      （⛔ 原来启动块里失败**只 `print`** ⇒ 静默）。

    ⚠ **与 daemon 那半的关键差异（⭐ 这决定了本函数为什么长这样）**：调度器需要一个
      **事件处理函数** `on_schedule_event`，而它是 `run_server()` 里的**嵌套函数**
      ⇒ ⭐ 本函数**收不到它** ⇒ ⛔ 只能从模块级引用 `_schedule_handler` 取 ✓
      ⇒ ⚠ **若那个引用还没填（启动块还没走到 / 或者它自己也是失败的一半），本函数【默认拒绝】** ✓

    ⚠ 失败**必须留痕**：写 `_health_status["scheduler"]`（⭐ 那个键本来就在初始字典里，
      但**从来没有人写过非初始值** ⇒ ⚠ 「构造失败」与「还没起」原来不可区分）✓
    """
    global _scheduler_instance, _schedule_handler
    global _SCHED_SPAWN_FAILS, _SCHED_SPAWN_COOLDOWN_UNTIL
    import time as _t
    with _state_lock:
        # 已有活着的实例 ⇒ 不重复创建
        cur = _scheduler_instance
        if cur is not None and getattr(cur, "_running", False):
            return True, "already-running"
        # ⚠ **默认拒绝**：没有 handler 就不许创建（⛔ 否则会起一个「收到事件也没人处理」的调度器）
        if _schedule_handler is None:
            _health_status["scheduler"] = "no-handler (未注册 on_schedule_event) ⇒ 拒绝创建"
            return False, "no-handler"
        if _t.time() < _SCHED_SPAWN_COOLDOWN_UNTIL:
            return False, (f"退避中(连续失败 {_SCHED_SPAWN_FAILS} 次, "
                           f"冷却至 {_t.strftime('%H:%M:%S', _t.localtime(_SCHED_SPAWN_COOLDOWN_UNTIL))})")
        try:
            from src.agent.scheduler import TradingScheduler
            _scheduler_instance = TradingScheduler()
            _scheduler_instance.on_event = _schedule_handler
            _scheduler_instance.start()
            _SCHED_SPAWN_FAILS = 0
            _health_status["scheduler"] = f"spawned {datetime.now():%H:%M:%S}"
            return True, "spawned"
        except Exception as e:                      # noqa: BLE001
            _SCHED_SPAWN_FAILS += 1
            if _SCHED_SPAWN_FAILS >= 3:
                _SCHED_SPAWN_COOLDOWN_UNTIL = _t.time() + _SCHED_SPAWN_COOLDOWN
            _health_status["scheduler"] = (
                f"SPAWN-FAIL x{_SCHED_SPAWN_FAILS} {datetime.now():%H:%M:%S}: {e}")
            _health_logger.warning("TradingScheduler 创建/启动失败 (第 %d 次): %s",
                                   _SCHED_SPAWN_FAILS, e)
            return False, str(e)
_scheduler_instance = None  # Global scheduler reference
# ⭐⭐ 2026-09-30（账本 `#147`）：**调度器自愈**所需的两个模块级件 ——
#   ⚠ 起因：`_health_monitor` 的 `if _scheduler_instance is not None:` **没有 else** ⇒
#     构造失败（启动块里 `TradingScheduler()` 在 try 内、失败只 `print`）后**永久无调度且静默**，
#     而 `_health_status["scheduler"]` 会**停在初始值**、与「还没起」不可区分。
#
#   ⚠⚠ **为什么把 handler 存模块级，⛔ 而不是把 `on_schedule_event` hoist 到模块级**：
#     `on_schedule_event` 是 `run_server()`（`:1965`）里的**嵌套函数**（ast 实测 col_offset=8），
#     ⚠ 它**捕获了 `run_server` 的局部量**（那些类是在同一个 try 块里 import 的）
#     ⇒ ⛔ hoist 会打断闭包、而**闭包错是静默的**（行为变了但不报错）。
#     ⭐ 而它**本来就不需要在模块作用域被【引用】** —— 启动块里它只是被**赋值成属性**
#     （`_scheduler_instance.on_event = on_schedule_event`）⇒ ⭐ **它只需要被【传递】** ✓
#     ⇒ 所以本笔把它**存进这个模块级引用**，让模块级的 `_spawn_scheduler()` 用它 ✓
_schedule_handler = None    # ⭐ `on_schedule_event` 的模块级引用（由启动块填）
_SCHED_SPAWN_FAILS = 0      # 连续重建失败次数（退避用，镜像 _DAEMON_SPAWN_FAILS）
_SCHED_SPAWN_COOLDOWN_UNTIL = 0.0
_SCHED_SPAWN_COOLDOWN = 600.0
_orchestrator_instance = None  # Global orchestrator reference (for safe_mode status)
_state_lock = threading.RLock()  # Protects all global instances

# In-memory quote cache — the dashboard polls every few seconds, and previously each
# poll re-hit Sina synchronously (2 serial calls × ~15s timeout → ~40s freeze). One
# bounded fetch of the dashboard symbols, cached 60s, with last-close DB fallback.
_quote_cache = {"key": None, "data": {}, "ts": 0.0, "attempt_ts": 0.0, "source": "离线"}
_QUOTE_TTL = 60.0          # serve fresh within this window
_QUOTE_FETCH_TIMEOUT = 8.0 # hard bound on a single live quote fetch

# ⭐⭐ 2026-10-06（账本 `A115`）—— 本文件**所有**取价/取日历的调用，改成走
#   【调用方侧的截止】。⚠ 起因：本文件有 9 处这样的调用，跑在 **HTTP handler 线程**
#   （`_get_portfolio` / `_check_trading_day` / `search_stocks` / `get_single_quote` /
#   `get_batch_quotes`）与 **`scheduler._run` 日事件**（`on_schedule_event` 4 处）上，
#   ⚠ **一处也没有调用方侧的截止** ⇒ 卡死时**占住的是别人的线程**（HTTP handler 每请求
#   一线程，而 `scheduler` 没有 watchdog）⇒ 后果是静默的。
#
#   ⚠⚠ 为什么不能用 `urlopen(timeout=)` 顶替：本仓自己的判据是
#     「**Windows SSL read 卡死时 `urlopen(timeout=)` 不生效**」（`src/data/prefetch.py`
#     模块头；**曾卡 21 分钟**）⇒ 判据是「**卡死时能不能止血**」，⛔ 不是
#     「timeout 参数存不存在」。⭐ 唯一真能封顶的手段是**另起 daemon 线程**。
#
#   ⭐ 实现在 `src/utils/bounded_call.py`（与 `TradingDaemon._bounded_fetch` **同一实现**，
#     ⛔ 不是本文件里的第二份拷贝）。⚠ **必须有在册表 + 上限**：Python **杀不掉卡死的
#     线程** ⇒ 只做截止 = 只准入不回收 ⇒ 源持续不可用时线程**无界累积**（准则 13）。
from src.utils.bounded_call import bounded_call

_WEB_QUOTE_THREADS_MAX = 6          # 与 `TradingDaemon._QUOTE_THREADS_MAX` 同值
_web_quote_threads: list = []       # ⚠ 在册表：`bounded_call` **原地**裁剪它，⛔ 别重新绑定
# ⚠ 交易日历走的是 `ak.tool_trade_date_hist_sina()`（**冷缓存才触网**）⇒ 给它比取价
#   更宽的截止，否则冷启动那一次会被 8s 砍掉、静默退化成「周末推算(非精确)」。
_WEB_CALENDAR_TIMEOUT = 15.0


def _sina(cache_enabled: bool, rate_limit_per_minute: Optional[int] = None):
    """按原样构造 `SinaClient`（⚠ 各调用点的构造参数**逐字保留**，⛔ 不统一）。"""
    from src.data.sources.sina_client import SinaClient
    kw = {} if rate_limit_per_minute is None else {"rate_limit_per_minute": rate_limit_per_minute}
    return SinaClient(cache_enabled=cache_enabled, **kw)


def _bounded_sina_call(fn, label: str, timeout: float = _QUOTE_FETCH_TIMEOUT):
    """**本文件取数的唯一入口** —— 走 `bounded_call`（daemon 线程 + 在册表 + 上限）。"""
    return bounded_call(fn, label, timeout, _web_quote_threads, _WEB_QUOTE_THREADS_MAX)

# Dashboard quote symbols. The market snapshot and sector heatmap both fetch this
# single union so they share one cache entry (one Sina fetch, one freshness) —
# otherwise they'd use two different cache keys and drift apart (live vs stale).
_MARKET_SYMBOLS = [
    "000001","600519","000858","300750","601318","600036","000333","002415",
    "601012","600809","000651","603259","300059","688981","601166","000002",
    "600276","601888","002594","300015","000568","600887","002475","300124",
    "600030","000063","601398","600900","000725","601857","600585","000338",
    "300274","300308","300502","002384","300394","002281","300285","002428",
    "000938","002407","300408","002156","001309","002463","300760",
    "510050","510300","510500","159919","159915","588000","513100",
    "512100","515050","512880","510880","159845","588050",
]
_SECTOR_ONLY_SYMBOLS = ["000625", "600111", "600893", "600050"]
_ALL_QUOTE_SYMBOLS = _MARKET_SYMBOLS + _SECTOR_ONLY_SYMBOLS

# 妙想研报后台抓取去重: 记录正在抓取的缓存 key, 防止 12s 轮询重复起后台线程。
_miaoxiang_inflight = set()


class FinAgentAPI:
    """Backend API for the web dashboard."""

    @staticmethod
    def _is_market_hours() -> bool:
        """Check if currently in trading hours (for real-time vs cached data)."""
        from datetime import time as dt_time
        now = datetime.now().time()
        return dt_time(9, 25) <= now <= dt_time(15, 5)

    @staticmethod
    def get_dashboard_data() -> dict:
        """Get dashboard data — only fast sqlite3 endpoints (no SQLAlchemy)."""
        result = {
            "status": "ok",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "market": {}, "portfolio": {}, "trading_day": {},
            "db_stats": {}, "briefing": {}, "sectors": {}, "daemon": {}, "safe_mode": {},
            "attribution": {},
        }
        # Only call fast (sqlite3-based) methods
        result["market"] = FinAgentAPI._get_market_snapshot()
        result["db_stats"] = FinAgentAPI._get_db_stats()
        result["sectors"] = FinAgentAPI._get_sector_heatmap()
        result["briefing"] = FinAgentAPI._get_latest_briefing()
        result["trading_day"] = FinAgentAPI._check_trading_day()
        try: result["daemon"] = FinAgentAPI.get_daemon_status()
        except: pass
        try: result["safe_mode"] = FinAgentAPI._get_safe_mode_status()
        except: pass
        try: result["attribution"] = FinAgentAPI._get_attribution()
        except: pass
        return result

    @staticmethod
    def _get_attribution() -> dict:
        """收益归因(账户 vs 沪深300, 判断 alpha vs beta)。"""
        from src.analysis.attribution import AttributionAnalyzer
        a = AttributionAnalyzer()
        return {
            "main_paper": a.analyze("main_paper"),
            "portfolio_2": a.analyze("portfolio_2"),
        }

    @staticmethod
    def _get_cashflow() -> dict:
        """7日资金流规划(负债端 CIO) — 三层现金需求预测 + GC007 锁定建议。"""
        from datetime import date as _date
        from src.agent.cash_flow_planner import forecast as _cf_forecast
        return _cf_forecast(_date.today())

    @staticmethod
    def _get_safe_mode_status() -> dict:
        """Check if orchestrator is in safe mode (data freshness sentinel)."""
        try:
            global _orchestrator_instance
            if _orchestrator_instance is not None:
                return {
                    "active": _orchestrator_instance.safe_mode,
                    "triggered_at": str(_orchestrator_instance._safe_mode_triggered_at) if _orchestrator_instance._safe_mode_triggered_at else None,
                    "last_data": str(_orchestrator_instance._last_data_timestamp) if _orchestrator_instance._last_data_timestamp else None,
                }
        except Exception:
            pass
        return {"active": False}

    @staticmethod
    def _bounded_sina_quotes(symbols: list[str], timeout: float = _QUOTE_FETCH_TIMEOUT):
        """Live quotes via sina→tencent→mootdx, hard-bounded by a daemon thread.

        Returns a DataFrame or None. The daemon thread may keep running past
        `timeout` to warm the on-disk cache for the next request.

        ⭐ 2026-10-06（账本 `A115`）：实现下沉到 `src/utils/bounded_call.py`。
        ⚠ **本方法原来没有在册表** ⇒ 卡死的线程会**无界累积**（准则 13：准入 ≠ 清理）。
        ⚠ 而它原来的 docstring 写「bounded to the underlying ~15s-per-source timeouts,
          so at most ~45s」—— ⭐ **那个前提正是 `A115` 证伪的那一条**
          （`urlopen(timeout=)` 在 Windows SSL read 卡死时**不生效**；曾卡 21 分钟）。
        """
        df = _bounded_sina_call(
            lambda: _sina(True, 300).get_stock_quotes(symbols),
            "web-dashboard-quotes", timeout)
        if df is None or (hasattr(df, "empty") and df.empty):
            return None
        return df

    @staticmethod
    def _quotes_from_db(symbols: list[str]):
        """Last close + change_pct from stock_daily as an offline fallback."""
        import sqlite3 as _sql
        import pandas as _pd
        try:
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            rows = []
            for code in symbols:
                r = conn.execute(
                    "SELECT close, change_pct FROM stock_daily WHERE code=? "
                    "ORDER BY date DESC LIMIT 1", (str(code),)).fetchone()
                if r and r[0] is not None:
                    rows.append({"code": str(code), "name": str(code),
                                 "price": float(r[0]),
                                 "change_pct": float(r[1] or 0)})
            conn.close()
            return _pd.DataFrame(rows)
        except Exception:
            return _pd.DataFrame()

    @staticmethod
    def _get_quotes(symbols: list[str]):
        """Return ({code: {name, price, change_pct}}, source).

        Order: fresh TTL cache → bounded live fetch → stale cache → DB close.
        """
        key = tuple(sorted(set(str(s) for s in symbols)))
        now = time.time()
        if _quote_cache.get("key") == key and now - _quote_cache.get("ts", 0) < _QUOTE_TTL:
            return _quote_cache["data"], _quote_cache.get("source", "Sina实时")
        # Only attempt a live fetch once per TTL window.
        if now - _quote_cache.get("attempt_ts", 0) >= _QUOTE_TTL:
            _quote_cache["attempt_ts"] = now
            df = FinAgentAPI._bounded_sina_quotes(list(key), _QUOTE_FETCH_TIMEOUT)
            if df is not None and len(df):
                d = {}
                for _, r in df.iterrows():
                    code = str(r["code"])
                    try:
                        price = round(float(r.get("price")), 2)
                    except (TypeError, ValueError):
                        price = 0.0
                    try:
                        chg = round(float(r.get("change_pct")), 2)
                    except (TypeError, ValueError):
                        chg = 0.0
                    d[code] = {"name": str(r.get("name", code)),
                               "price": price, "change_pct": chg}
                if d:
                    _quote_cache.update(key=key, data=d, ts=now, source="Sina实时")
                    return d, "Sina实时"
        # Stale cache (same key) beats a fresh DB read.
        if _quote_cache.get("key") == key and _quote_cache.get("data"):
            return _quote_cache["data"], "Sina实时(缓存)"
        # Offline: last close from stock_daily.
        db = FinAgentAPI._quotes_from_db(list(key))
        d = {}
        for _, r in db.iterrows():
            d[str(r["code"])] = {"name": str(r.get("name", str(r["code"]))),
                                 "price": round(float(r["price"]), 2),
                                 "change_pct": round(float(r.get("change_pct", 0)), 2)}
        _quote_cache.update(key=key, data=d, ts=now, source="DB收盘(离线)")
        return d, "DB收盘(离线)"

    @staticmethod
    def _get_market_snapshot() -> dict:
        """Market snapshot — cached quotes (bounded Sina fetch + DB-close fallback)."""
        quotes, source = FinAgentAPI._get_quotes(_ALL_QUOTE_SYMBOLS)
        stocks = []; etfs = []
        for code in _MARKET_SYMBOLS:
            item = quotes.get(code)
            if not item:
                continue
            rec = {"code": code, "name": item["name"],
                   "price": item["price"], "change_pct": item["change_pct"]}
            if code[0] in ('1', '5'):
                etfs.append(rec)
            else:
                stocks.append(rec)
        return {"stocks": stocks, "etfs": etfs, "total": len(stocks) + len(etfs),
                "source": source, "fetch_time": datetime.now().strftime("%H:%M:%S")}

    @staticmethod
    def _get_portfolio(portfolio_name: str = "main_paper") -> dict:
        """Get portfolio with REAL-TIME prices from Sina.
        Supports portfolio switching: main_paper (50K) or portfolio_2 (500K)."""
        import sqlite3 as _sql
        db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
        try:
            conn = _sql.connect(db)
            row = conn.execute(
                "SELECT id, name, cash, initial_capital FROM sim_portfolios WHERE name=?",
                (portfolio_name,)).fetchone()
            if not row:
                row = conn.execute(
                    "SELECT id, name, cash, initial_capital FROM sim_portfolios WHERE is_active=1").fetchone()
            if not row:
                conn.close(); return {"error": "No portfolio found", "total_value": 0}
            pf_id, pf_name, pf_cash, pf_initial = row
            pos_rows = conn.execute(
                "SELECT p.symbol, p.total_qty, p.avg_cost, p.current_price, p.market_value, "
                "COALESCE(s.name, p.symbol) as sname FROM sim_positions p "
                "LEFT JOIN stocks s ON s.code=p.symbol "
                "WHERE p.portfolio_id=? AND p.total_qty>0", (pf_id,)).fetchall()
            # Monthly turnover = total buy this month / initial capital
            month_start = f"{date.today().year}-{date.today().month:02d}-01"
            buy_total = conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM sim_trades WHERE portfolio_id=? "
                "AND direction='BUY' AND executed_at >= ?", (pf_id, month_start)).fetchone()[0]
            conn.close()
            positions = []
            for sym, qty, cost, price, mval, sname in pos_rows:
                qty = float(qty or 0); cost = float(cost or 0)
                price = float(price or cost or 0); mval = float(mval or qty*price or 0)
                pnl = mval - qty * cost if qty > 0 else 0
                pnl_pct = (pnl / (cost * qty) * 100) if cost > 0 and qty > 0 else 0
                positions.append({
                    "symbol": sym, "name": sname, "qty": qty, "cost": round(cost, 2),
                    "price": round(price, 2), "value": round(mval, 2), "pnl_pct": round(pnl_pct, 1),
                })
            # Try real-time prices via Sina, fallback to DB
            symbols = [p["symbol"] for p in positions]
            rt_prices = {}
            try:
                q = _bounded_sina_call(
                    lambda: _sina(False, 300).get_stock_quotes(symbols),
                    "web-portfolio-quotes")
                if q is not None and len(q) > 0:
                    for _, r in q.iterrows():
                        rt_prices[str(r["code"])] = {"price": float(r["price"]), "chg": float(r.get("change_pct",0))}
            except: pass
            if rt_prices:
                for p in positions:
                    sym = p["symbol"]
                    if sym in rt_prices:
                        rt = rt_prices[sym]
                        p["price"] = round(rt["price"], 2)
                        qty = p["qty"]
                        p["value"] = round(qty * rt["price"], 2)
                        if p["cost"] > 0:
                            p["pnl_pct"] = round((rt["price"] - p["cost"]) / p["cost"] * 100, 1)
                pos_value = sum(p["value"] for p in positions)
                total = pf_cash + pos_value
            else:
                pos_value = sum(p["value"] for p in positions)
                total = pf_cash + pos_value
            turnover = round(float(buy_total) / float(pf_initial) * 100, 1) if pf_initial > 0 else 0
            source = "实时" if rt_prices else "DB"
            return {
                "name": pf_name, "cash": round(pf_cash, 2),
                "positions_value": round(pos_value, 2),
                "total_value": round(total, 2),
                "return_pct": round((total / pf_initial - 1) * 100, 2) if pf_initial > 0 else 0,
                "turnover_pct": turnover, "num_positions": len(positions), "positions": positions,
                "source": source,
            }
        except Exception as e:
            return {"error": str(e), "total_value": 0}

    @staticmethod
    def _check_trading_day() -> dict:
        try:
            import pandas as pd
            cal = _bounded_sina_call(lambda: _sina(True).get_trade_calendar(),
                                     "web-trade-calendar", _WEB_CALENDAR_TIMEOUT)
            today = date.today()
            today_str = today.strftime("%Y-%m-%d")
            if cal is not None and len(cal) > 0:
                # Column 0 is trade_date in YYYY-MM-DD format
                trade_dates = set(cal.iloc[:, 0].astype(str).str.strip())
                is_trading = today_str in trade_dates
                # Find next trading day
                next_trade = None
                dt_series = pd.to_datetime(pd.Series(list(trade_dates))).sort_values()
                if is_trading:
                    mask = dt_series > pd.Timestamp(today_str)
                else:
                    mask = dt_series >= pd.Timestamp(today_str)
                future = dt_series[mask]
                if len(future) > 0:
                    next_trade = future.iloc[0].strftime("%Y-%m-%d")
                return {
                    "is_trading_day": is_trading,
                    "today": today_str,
                    "next_trading_day": next_trade,
                    "source": "Sina交易日历",
                    "total_trading_days": len(trade_dates),
                }
        except Exception as e:
            pass
        today = date.today()
        is_trading = today.weekday() < 5
        return {"is_trading_day": is_trading, "today": str(today),
               "next_trading_day": None, "source": "周末推算(非精确)",
               "total_trading_days": 0}

    @staticmethod
    def _get_db_stats() -> dict:
        try:
            import os, sqlite3
            db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
            sz = round(os.path.getsize(db) / 1024 / 1024, 1) if os.path.exists(db) else 0
            c = sqlite3.connect(db)
            n = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            c.close()
            return {"size_mb": sz, "tables": n, "path": db}
        except Exception:
            return {"size_mb": 0, "tables": 0, "path": ""}

    @staticmethod
    def _get_latest_briefing() -> dict:
        """Get today's briefings from agent memory DB."""
        import sqlite3 as _sql
        today = date.today()
        result = {"date": str(today), "morning": "", "midday": "", "evening": "",
                  "has_ai": False, "is_today": True}
        try:
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            rows = conn.execute(
                "SELECT llm_model, market_summary FROM daily_briefings WHERE date=? "
                "ORDER BY generated_at DESC LIMIT 3", (str(today),)).fetchall()
            conn.close()
            for model, summary in rows:
                model = model or ""
                if "morning" in model: result["morning"] = summary or ""
                elif "midday" in model: result["midday"] = summary or ""
                else: result["evening"] = summary or ""
                if "deepseek" in model or "LLM" in model: result["has_ai"] = True
        except Exception:
            pass
        return result

    @staticmethod
    def run_daily_pipeline() -> dict:
        try:
            from src.data.pipeline import DailyPipeline
            with DailyPipeline() as pl:
                result = pl.run(target_date=date.today())
            return {"status": "ok", "result": str(result)[:500]}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    @staticmethod
    def search_stocks(keyword: str, limit: int = 20) -> list:
        """Search stocks by code or name, with real-time quotes."""
        if not keyword or len(keyword) < 1:
            return []
        import sqlite3 as _sql
        try:
            kw = f"%{keyword}%"
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            rows = conn.execute(
                "SELECT code, name, market FROM stocks WHERE code LIKE ? OR name LIKE ? LIMIT ?",
                (kw, kw, limit)).fetchall()
            conn.close()
            results = [{"code": r[0], "name": r[1], "market": r[2]} for r in rows]
            # Fetch real-time prices
            if results:
                try:
                    codes = [r["code"] for r in results]
                    q = _bounded_sina_call(
                        lambda: _sina(False, 300).get_stock_quotes(codes),
                        "web-search-quotes")
                    if q is not None and len(q) > 0:
                        pmap = {}
                        for _, r in q.iterrows():
                            pmap[str(r["code"])] = (float(r["price"]), float(r.get("change_pct",0)))
                        for item in results:
                            if item["code"] in pmap:
                                item["price"] = round(pmap[item["code"]][0], 2)
                                item["change_pct"] = round(pmap[item["code"]][1], 2)
                except: pass
            return results
        except Exception:
            return []

    @staticmethod
    def get_single_quote(symbol: str) -> dict:
        """Get real-time quote for a single stock + external chart links."""
        if not symbol:
            return {"error": "No symbol"}
        try:
            df = _bounded_sina_call(
                lambda: _sina(False).get_stock_quotes([symbol]),
                "web-single-quote")
            if df is None or len(df) == 0:
                return {"symbol": symbol, "error": "No data"}
            r = df.iloc[0]
            is_etf = symbol[0] in ("5","1") and len(symbol) == 6
            # ⚠⚠ 2026-10-03 修（交易所前缀普查闸的登记项）：北交所码（4x/8x/92x）原被发成 sz。
            #   ⭐ 四个 URL 当场复算（⛔ 不是转述 09-27 的结论）：新浪 sz920001 ⇒ 404 ⛔ /
            #     bj920001 ⇒ 200 ✅（sh600519 对照 200）；东财 sz920001 ⇒ 302→xinsanban ✅ /
            #     bj920001 ⇒ 404 ⛔ ⇒ 两个供应商方向相反 ⇒ 只能改新浪这处，别统一改。
            #   ⚠ 判据按类别：symbol[0] in ("4","8") or symbol[:2] == "92"
            #     （与 src/agent/attribution.py 的 _is_beijing_exchange 逐字一致）；被普查闸钉住 ✓
            mkt = "sh" if symbol[0] in ("6","5") else "sz"
            mkt_sina = "bj" if (symbol[0] in ("4","8") or symbol[:2] == "92") else mkt
            if is_etf:
                link_sina = f"https://finance.sina.com.cn/fund/quotes/{symbol}/bc.shtml"
                link_em = f"https://fund.eastmoney.com/{symbol}.html"
            else:
                link_sina = f"https://finance.sina.com.cn/realstock/company/{mkt_sina}{symbol}/nc.shtml"
                link_em = f"https://quote.eastmoney.com/{mkt}{symbol}.html"
            return {
                "code": str(r["code"]), "name": str(r["name"]),
                "price": round(float(r["price"]), 3),
                "open": round(float(r["open"]), 3),
                "high": round(float(r["high"]), 3),
                "low": round(float(r["low"]), 3),
                "prev_close": round(float(r["prev_close"]), 3),
                "change_pct": round(float(r["change_pct"]), 2),
                "volume": int(float(r.get("volume", 0))),
                "amount": round(float(r.get("amount", 0)), 2),
                "links": {
                    "sina": link_sina,
                    "eastmoney": link_em,
                },
            }
        except Exception as e:
            return {"symbol": symbol, "error": str(e)}

    @staticmethod
    def get_batch_quotes(symbols_str: str) -> list:
        """Get real-time quotes for multiple symbols (comma-separated)."""
        symbols = [s.strip() for s in symbols_str.split(",") if s.strip()]
        if not symbols:
            return []
        try:
            df = _bounded_sina_call(
                lambda: _sina(False, 300).get_stock_quotes(symbols),
                "web-batch-quotes")
            if df is None or len(df) == 0:
                return []
            return [{"code": str(r["code"]), "name": str(r.get("name","")),
                     "price": round(float(r["price"]),3),
                     "change_pct": round(float(r.get("change_pct",0)),2)}
                    for _, r in df.iterrows()]
        except Exception:
            return []

    @staticmethod
    def get_scheduler_status() -> dict:
        """Get scheduler status from the running scheduler instance."""
        global _scheduler_instance
        if _scheduler_instance is not None:
            return _scheduler_instance.get_status()
        return {"running": False, "note": "Scheduler not started"}

    @staticmethod
    def get_bilibili_knowledge() -> dict:
        try:
            from src.agent.bilibili_learner import BilibiliLearner
            learner = BilibiliLearner(cache_enabled=True)
            # Only load from cache, don't fetch live (network may block)
            cached = learner._load_cache()
            if cached:
                topics = list(cached.keys())[:5]
                return {"status": "cached", "topics": topics,
                       "videos": sum(len(v) for v in cached.values())}
            return {"status": "empty", "note": "Bilibili API may be blocked on this network"}
        except Exception as e:
            return {"status": "error", "error": str(e)[:100]}

    @staticmethod
    def _run_bounded(fn, timeout: float):
        """Run fn in a daemon thread; return (result, timed_out). Re-raises on exception.

        Bounds slow Eastmoney/Sina learning fetches so the dashboard never blocks
        > timeout; the daemon thread keeps running to warm the on-disk cache for
        the next request.
        """
        res = {}
        def _call():
            try:
                res["value"] = fn()
            except Exception as e:
                res["error"] = e
        t = threading.Thread(target=_call, daemon=True)
        t.start()
        t.join(timeout=timeout)
        if t.is_alive():
            return None, True
        if "error" in res:
            raise res["error"]
        return res.get("value"), False

    @staticmethod
    def get_ant_insights() -> dict:
        try:
            from src.agent.ant_learner import AntLearner
            learner = AntLearner(cache_enabled=True)
            report, timed_out = FinAgentAPI._run_bounded(learner.daily_learning_report, 10.0)
            if timed_out:
                return {"status": "timeout",
                        "note": "基金学习报告抓取超时(>10s), 后台续采, 稍后刷新",
                        "managers_analyzed": 0, "top_sectors": [], "trend_summary": "",
                        "wisdom": "数据采集中, 稍后刷新", "timestamp": datetime.now().isoformat()}
            return {"status": "ok", **report}
        except Exception as e:
            return {"status": "error", "error": str(e)[:200]}

    @staticmethod
    def get_sina_learning() -> dict:
        try:
            from src.agent.sina_learner import SinaLearner
            sl = SinaLearner(cache_enabled=True)
            report, timed_out = FinAgentAPI._run_bounded(sl.daily_learning_report, 10.0)
            if timed_out:
                return {"status": "timeout",
                        "note": "新浪学习报告抓取超时(>10s), 后台续采, 稍后刷新",
                        "timestamp": datetime.now().isoformat()}
            return {"status": "ok", **report}
        except Exception as e:
            return {"status": "error", "error": str(e)[:200]}

    @staticmethod
    def get_miaoxiang_research(codes: Optional[list[str]] = None) -> dict:
        """妙想 MCP 研报评级/目标价/盈利预测 (替代死掉的 GetHotReport/fundgz)。

        降级链: 妙想 MCP 缓存(6h) → 妙想后台抓取(慢 ~22s/查询) → analyst_rating
        巨潮兜底(本地已回补 2016, 即时)。默认取当前持仓前 5 只; 也可
        ?codes=600519,000858。reports 字段统一: code/name/title/summary/date/
        source/rating/target_price。
        """
        try:
            if not codes:
                codes, names = FinAgentAPI._miaoxiang_holding_codes()
            else:
                names = {}
            if not codes:
                etf = FinAgentAPI._miaoxiang_etf_holding_names()
                if etf:
                    return {"status": "empty",
                            "note": f"持仓均为 ETF/基金({', '.join(etf[:3])}), 券商无个股研报; 可 ?codes=600519 查个股"}
                return {"status": "empty",
                        "note": "无持仓, 可 ?codes=600519,000858 显式指定标的"}
            codes = codes[:5]
            key = ",".join(sorted(codes))

            # 1) 妙想缓存命中 → 直接返回
            cached = FinAgentAPI._miaoxiang_cache_get(key)
            if cached is not None:
                return cached

            # 2) 本地兜底(巨潮 analyst_rating) — 即时, 永不空白
            fallback = FinAgentAPI._analyst_rating_fallback(codes, names)

            # 3) 妙想可用 → 后台抓取(补研报摘要/盈利预测, 去重防 12s 轮询重复起线程), 先返回本地兜底
            from src.data.sources.miaoxiang_client import MiaoxiangClient
            available = MiaoxiangClient(timeout=30.0).available
            fetching = key in _miaoxiang_inflight
            if available and not fetching:
                threading.Thread(
                    target=FinAgentAPI._miaoxiang_fetch,
                    args=(codes, names, key), daemon=True).start()
                return {"status": "pending",
                        "source": "analyst_rating(巨潮兜底)",
                        "note": "妙想研报后台抓取中(MCP ~20s/查询), 当前显示本地评级兜底, 约 1-2 分钟后刷新",
                        "count": len(fallback), "reports": fallback}

            # 4) 已在抓 或 妙想不可用 → 只用兜底
            return {"status": "ok",
                    "source": "analyst_rating(巨潮兜底)",
                    "note": ("妙想研报抓取中, 当前显示本地评级兜底" if fetching
                             else "妙想 MCP 未配置/不可用, 显示本地评级兜底"),
                    "count": len(fallback), "reports": fallback}
        except Exception as e:
            return {"status": "error", "error": str(e)[:200]}

    @staticmethod
    def _miaoxiang_holding_codes() -> tuple[list[str], dict]:
        """当前持仓(市值降序)前 5 只个股 → (codes, {code: name})。

        过滤 ETF/基金/债券(代码 5/1 开头): 券商无这类标的的个股研报,
        妙想 NL 搜索会返回关键词相关但内容错配的研报(甚至串入别的 ETF 代码)。
        """
        import sqlite3 as _sql
        try:
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            rows = conn.execute(
                "SELECT p.symbol, COALESCE(s.name,p.symbol) FROM sim_positions p "
                "LEFT JOIN stocks s ON s.code=p.symbol "
                "WHERE p.total_qty>0 AND substr(p.symbol,1,1) NOT IN ('5','1') "
                "ORDER BY p.market_value DESC LIMIT 5"
            ).fetchall()
            conn.close()
            return [r[0] for r in rows], {r[0]: r[1] for r in rows}
        except Exception:
            return [], {}

    @staticmethod
    def _miaoxiang_etf_holding_names() -> list[str]:
        """ETF/基金持仓名(代码 5/1 开头), 用于提示"无券商个股研报"。"""
        import sqlite3 as _sql
        try:
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            rows = conn.execute(
                "SELECT DISTINCT COALESCE(s.name, p.symbol) FROM sim_positions p "
                "LEFT JOIN stocks s ON s.code=p.symbol "
                "WHERE p.total_qty>0 AND substr(p.symbol,1,1) IN ('5','1')"
            ).fetchall()
            conn.close()
            return [r[0] for r in rows if r[0]]
        except Exception:
            return []

    @staticmethod
    def _analyst_rating_fallback(codes: list[str], names: dict = None) -> list[dict]:
        """备用源: analyst_rating 表(巨潮, 已回补 2016)最近研报评级/目标价区间。

        妙想挂了/慢/无 key 时兜底, 即时返回。字段与妙想 reports 对齐
        (title/source 取机构名, target_price 取 max_price 或 min-max 区间)。
        """
        import sqlite3 as _sql
        names = names or {}
        reports = []
        try:
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            for code in codes:
                c = str(code)
                rows = conn.execute(
                    "SELECT org_name, rating, max_price, min_price, report_date "
                    "FROM analyst_rating WHERE code=? AND report_date IS NOT NULL "
                    "ORDER BY report_date DESC LIMIT 3", (c,)).fetchall()
                for org, rating, mx, mn, rdate in rows:
                    tp = None
                    if mx is not None:
                        try:
                            hi = round(float(mx), 2)
                            lo = round(float(mn), 2) if mn is not None else hi
                            tp = str(hi) if abs(hi - lo) < 0.01 else f"{lo}-{hi}"
                        except (TypeError, ValueError):
                            tp = str(mx)
                    reports.append({
                        "code": c,
                        "name": names.get(c) or c,
                        "title": org or "机构",
                        "summary": "",
                        "date": str(rdate or "")[:10],
                        "source": org or "机构",
                        "rating": rating,
                        "target_price": tp,
                    })
            conn.close()
        except Exception:
            pass
        return reports

    @staticmethod
    def _miaoxiang_prewarm():
        """盘后预热: 起后台线程抓持仓研报到缓存, 次日 dashboard 打开即有数据。

        不阻塞 post_market(MCP 慢 ~44s 首查), 结果落磁盘缓存 6h。
        """
        try:
            codes, names = FinAgentAPI._miaoxiang_holding_codes()
            if not codes:
                return
            key = ",".join(sorted(codes))
            threading.Thread(
                target=FinAgentAPI._miaoxiang_fetch,
                args=(codes, names, key), daemon=True).start()
            print(f"  [Scheduler] 妙想研报预热已启动(后台): {len(codes)} 只持仓")
        except Exception as e:
            print(f"  [Scheduler] 妙想研报预热启动失败: {e}")

    @staticmethod
    def _miaoxiang_fetch(codes: list[str], names: dict, key: str):
        """后台抓取妙想研报并写缓存(独立 client, 线程安全, in-flight 去重)。"""
        global _miaoxiang_inflight
        if key in _miaoxiang_inflight:
            return
        _miaoxiang_inflight.add(key)
        try:
            from src.data.sources.miaoxiang_client import MiaoxiangClient
            client = MiaoxiangClient(timeout=30.0)
            if not client.available:
                FinAgentAPI._miaoxiang_cache_set(key, {"status": "unavailable",
                    "note": "妙想 MCP 未配置", "count": 0, "reports": []}, ttl=3600)
                return
            reports = []
            for code in codes:
                label = names.get(code) or code
                try:
                    res = client.research_news(f"{label} {code} 最新研报 评级 目标价")
                    for r in MiaoxiangClient.rows(res)[:3]:
                        summary = str(r.get("摘要") or r.get("内容") or "")
                        reports.append({
                            "code": code,
                            "name": names.get(code) or r.get("标题", ""),
                            "title": r.get("标题"),
                            "summary": summary[:400],
                            "date": r.get("发布时间"),
                            "source": r.get("来源"),
                            "rating": FinAgentAPI._extract_rating(summary),
                            "target_price": FinAgentAPI._extract_target_price(summary),
                        })
                except Exception as e:
                    reports.append({"code": code, "error": str(e)[:120]})
            FinAgentAPI._miaoxiang_cache_set(key, {
                "status": "ok", "source": "妙想MCP(东方财富)",
                "count": len(reports), "reports": reports})
        finally:
            _miaoxiang_inflight.discard(key)

    @staticmethod
    def _miaoxiang_cache_path() -> Path:
        try:
            from src.utils.config_loader import get_data_dir
            d = get_data_dir() / "cache"
        except Exception:
            d = Path("./data/cache")
        d.mkdir(parents=True, exist_ok=True)
        return d / "miaoxiang_research.json"

    @staticmethod
    def _miaoxiang_cache_get(key: str):
        try:
            p = FinAgentAPI._miaoxiang_cache_path()
            if not p.exists():
                return None
            data = json.loads(p.read_text(encoding="utf-8"))
            entry = data.get(key)
            if not entry:
                return None
            if time.time() - entry.get("ts", 0) > entry.get("ttl", 6 * 3600):
                return None
            return entry.get("payload")
        except Exception:
            return None

    @staticmethod
    def _miaoxiang_cache_set(key: str, payload, ttl: float = 6 * 3600):
        try:
            p = FinAgentAPI._miaoxiang_cache_path()
            data = {}
            if p.exists():
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    data = {}
            data[key] = {"ts": time.time(), "ttl": ttl, "payload": payload}
            p.write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def _extract_rating(text: str) -> Optional[str]:
        """从研报摘要抽取评级关键词。"""
        for kw in ("买入", "强烈推荐", "强推", "增持", "推荐", "优于大市", "跑赢行业",
                   "中性", "谨慎推荐", "减持", "卖出", "回避"):
            if kw in text:
                return kw
        return None

    @staticmethod
    def _extract_target_price(text: str) -> Optional[str]:
        """从研报摘要抽取目标价 (数字+元)。"""
        m = re.search(r"目标价[^\d]{0,12}([\d][\d,.]*)\s*元", text)
        if m:
            return m.group(1)
        return None

    @staticmethod
    def get_performance_goals() -> dict:
        """Track monthly returns and set progressive targets."""
        try:
            from src.data.storage.database import get_session
            from src.data.storage.models import SimPortfolio, SimPosition, SimDailySnapshot
            from datetime import date
            s = get_session()
            result = {}
            for pf_name in ['main_paper', 'portfolio_2']:
                p = s.query(SimPortfolio).filter(SimPortfolio.name == pf_name).first()
                if not p: continue
                initial = p.initial_capital
                # Total value = cash + positions
                positions = s.query(SimPosition).filter(
                    SimPosition.portfolio_id == p.id, SimPosition.total_qty > 0
                ).all()
                pos_val = sum((pos.market_value or 0) for pos in positions)
                total = p.cash + pos_val
                total_ret = round((total / initial - 1) * 100, 2) if initial > 0 else 0
                # Monthly return
                month_start = date.today().replace(day=1)
                snaps = s.query(SimDailySnapshot).filter(
                    SimDailySnapshot.portfolio_id == p.id,
                    SimDailySnapshot.date >= month_start
                ).order_by(SimDailySnapshot.date).all()
                month_ret = 0.0
                if len(snaps) >= 2:
                    month_ret = round((snaps[-1].total_value / snaps[0].total_value - 1) * 100, 2)
                elif len(snaps) == 1:
                    month_ret = round((total / snaps[0].total_value - 1) * 100, 2)
                # Progressive goals
                target = 1.0
                if total_ret > 5: target = 2.0
                if total_ret > 15: target = 3.0
                result[pf_name] = {
                    "name": pf_name, "total_return_pct": total_ret,
                    "monthly_return_pct": round(month_ret, 2),
                    "target_monthly_pct": target, "initial": initial,
                }
            s.close()
            return result
        except Exception as e:
            return {"error": str(e)}

    @staticmethod
    def get_comparison() -> dict:
        """Get dual-portfolio comparison with all 5 iron rules."""
        try:
            from src.simulation.dual_portfolio import DualPortfolioManager
            dpm = DualPortfolioManager()
            return dpm.get_comparison()
        except Exception as e:
            return {"error": str(e)}

    @staticmethod
    def get_trade_history(limit: int = 20, portfolio: str = "all") -> list:
        """Get today's trade history from DB (sqlite3)."""
        import sqlite3 as _sql
        try:
            today = str(date.today())
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            q = "SELECT t.direction, t.symbol, COALESCE(s.name,t.symbol), pf.name, t.quantity, t.price, t.amount, t.commission, t.executed_at FROM sim_trades t LEFT JOIN stocks s ON s.code=t.symbol LEFT JOIN sim_portfolios pf ON pf.id=t.portfolio_id WHERE t.executed_at LIKE ?"
            params = [today + '%']
            if portfolio != 'all':
                q += " AND pf.name=?"
                params.append(portfolio)
            rows = conn.execute(q + " ORDER BY t.executed_at DESC LIMIT ?", params + [limit]).fetchall()
            conn.close()
            return [{"direction": r[0], "symbol": r[1], "name": r[2], "portfolio": r[3] or '?',
                     "quantity": r[4], "price": round(float(r[5] or 0), 2),
                     "amount": round(float(r[6] or 0), 0), "commission": round(float(r[7] or 0), 2),
                     "time": (r[8] or '')[11:19] if r[8] else ""} for r in rows]
        except Exception:
            return []

    @staticmethod
    def get_daily_pnl(portfolio_name: str = "main_paper", year: int = 2026, month: int = 8) -> dict:
        """Get daily P&L for a portfolio in a given month (sqlite3)."""
        import sqlite3 as _sql
        try:
            sm = f"{year}-{month:02d}-01"
            em = f"{year+1}-01-01" if month==12 else f"{year}-{month+1:02d}-01"
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            pf = conn.execute("SELECT id, initial_capital FROM sim_portfolios WHERE name=?",
                            (portfolio_name,)).fetchone()
            if not pf: conn.close(); return {"days": []}
            pf_id, initial = pf
            # Prior month-end value
            prior = conn.execute(
                "SELECT total_value FROM sim_daily_snapshots WHERE portfolio_id=? AND date<? "
                "ORDER BY date DESC LIMIT 1", (pf_id, sm)).fetchone()
            prev_val = prior[0] if prior else initial
            # This month's snapshots
            rows = conn.execute(
                "SELECT date, total_value FROM sim_daily_snapshots WHERE portfolio_id=? "
                "AND date>=? AND date<? ORDER BY date", (pf_id, sm, em)).fetchall()
            conn.close()
            days = []
            for d, tv in rows:
                dpnl = tv - prev_val; dret = dpnl/prev_val*100 if prev_val>0 else 0
                days.append({"day": int(str(d)[-2:]), "value": round(tv,2), "pnl": round(dpnl,2), "ret": round(dret,2)})
                prev_val = tv
            return {"days": days, "initial": initial, "name": portfolio_name}
        except Exception as e:
            return {"days": [], "error": str(e)}

    @staticmethod
    def get_ml_status() -> dict:
        """Get ML model training status — reads from saved model metadata."""
        try:
            import os
            from src.ml.trainer import load_model_meta
            # 生产日线模型是 ml_model_real.pt(predictor.py:22 DAILY_MODEL_PATH)。
            # 旧 ml_model_v4.pt 是 legacy ModelTrainer 的 200 只样本模型(2026-08-09),
            # 泄漏 test 0.607 会让仪表盘误报「日线 60.7%」。08-28 已改读真实部署模型。
            daily = r"<EXCLUDED_DATA_ROOT>\models\ml_model_real.pt"
            minute = r"<EXCLUDED_DATA_ROOT>\models\ml_model_minute.pt"
            result = {"daily": None, "minute": None}
            if os.path.exists(daily):
                meta = load_model_meta(daily)
                result["daily"] = {
                    "accuracy": meta.get("test_acc", 0.0),
                    "stocks": meta.get("stocks") or meta.get("samples", 0),
                    "type": meta.get("type", "Deep LSTM"),
                }
            if os.path.exists(minute):
                meta = load_model_meta(minute)
                sz = round(os.path.getsize(minute) / 1024, 1)
                result["minute"] = {
                    "accuracy": meta.get("test_acc", 0.0),
                    "stocks": meta.get("stocks", 0),
                    "type": meta.get("type", "LSTM 5min"),
                    "size_kb": sz,
                }
            result["trained"] = bool(result["daily"] or result["minute"])
            return result
        except Exception:
            return {"trained": False}

    @staticmethod
    def get_daemon_status() -> dict:
        global _daemon_instance, _state_lock
        with _state_lock:
            inst = _daemon_instance
        if inst is not None:
            return inst.status
        return {"status": "not_started"}

    @staticmethod
    def get_liveness() -> dict:
        """轻量存活性探针(供外部 watchdog 用): 零 DB/IO, 只读 daemon 心跳。
        frozen 覆盖三种失败模式:
          ① 冻结(_running=True 且心跳停 >300s, _daemon_frozen)
          ② 停止未重启(_running=False 且心跳停 >600s 且非盘后时段, _daemon_stopped_stale)
        08-25 教训: watchdog 只查端口 LISTENING, 查不出「端口在但 daemon 冻结/进程挂起/被 stop 后未重启」,
        故暴露此端点让独立 watchdog 也能判心跳新鲜度。

        ⭐ 2026-10-06(账本 `77` / `T-0`): 额外透出**只读**字段 `post_market_active`
        (`_post_market_active()` 的当前值, 与上面 frozen 判定用的是**同一个**谓词, 只算一次)。
        ⚠ 为什么: **进程外**的 `watchdog.bat` 有它自己的三条重启路, 而它一处盘后判定都没有
        ⇒ 盘后采集(写库)正在跑时被 kill+restart ⇒ 与盘后任务并发写库(`database is locked`)。
        ⇒ 让外部 watchdog 能从这一个端点读到盘后状态, 从而**跳过**该 tick 的重启。
        ⚠ 这只是**读**; 它不改变本函数的任何判定(纯附加)。"""
        global _daemon_instance, _state_lock
        _pm = _post_market_active()
        with _state_lock:
            inst = _daemon_instance
        if inst is None:
            return {"alive": False, "frozen": False, "last_tick": None,
                    "post_market_active": _pm,
                    "note": "daemon_not_started"}
        lt = inst._status.get("last_tick")
        frozen = (_daemon_frozen(inst)
                  or (_daemon_stopped_stale(inst) and not _pm))
        return {"alive": True, "frozen": frozen, "last_tick": lt,
                "post_market_active": _pm,
                "now": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

    @staticmethod
    def _get_sector_heatmap() -> dict:
        """Get sector performance from representative leading stocks per sector.
        Each sector tracked by its 1-2 leading stocks (龙头股), giving genuine
        sector-level performance that matches what traders see on Sina Finance."""
        # Sector → leading stock codes (行业龙头股, real industry leaders)
        sector_stocks = {
            "白酒":   ["600519","000858"],  # 贵州茅台, 五粮液
            "银行":   ["600036","000001"],  # 招商银行, 平安银行
            "证券":   ["600030","300059"],  # 中信证券, 东方财富
            "保险":   ["601318"],           # 中国平安
            "医药":   ["600276","300015"],  # 恒瑞医药, 爱尔眼科
            "半导体": ["688981","002415"],  # 中芯国际, 海康威视
            "新能源": ["300750","601012"],  # 宁德时代, 隆基绿能
            "家电":   ["000333","000651"],  # 美的集团, 格力电器
            "汽车":   ["002594","000625"],  # 比亚迪, 长安汽车
            "地产":   ["000002"],           # 万科A
            "电力":   ["600900"],           # 长江电力
            "消费":   ["600887","000568"],  # 伊利股份, 泸州老窖
            "有色":   ["600111","002475"],  # 北方稀土, 立讯精密(消费电子)
            "军工":   ["600893"],           # 航发动力
            "通信":   ["600050","000063"],  # 中国联通, 中兴通讯
        }
        price_map, source = FinAgentAPI._get_quotes(_ALL_QUOTE_SYMBOLS)
        if not price_map:
            return {"sectors": [], "source": source}
        sectors = []
        for sector_name, codes in sector_stocks.items():
            changes = [price_map[c]["change_pct"] for c in codes if c in price_map]
            if changes:
                sectors.append({"name": sector_name,
                                "change_pct": round(sum(changes)/len(changes), 2),
                                "stocks": ",".join(codes)})
        sectors.sort(key=lambda x: -x["change_pct"])
        advance_count = sum(1 for s in sectors if s["change_pct"] > 0)
        return {
            "sectors": sectors,
            "advance": advance_count,
            "decline": len(sectors) - advance_count,
            "source": source,
            "fetch_time": datetime.now().strftime("%H:%M:%S"),
        }

    @staticmethod
    def get_recent_memories(limit: int = 10) -> list:
        try:
            from src.agent.memory import AgentMemory
            mem = AgentMemory()
            # 修 08-21: 加 7 天时间窗, 面板只显示近一周记忆(配合日期显示辨新旧)
            return mem.get_recent(limit=limit, days=7)
        except Exception:
            return []

    @staticmethod
    def get_today_trades_for_review() -> list:
        """今天 sim_trades → review_system 审计所需 trade dict 列表。

        修 08-21: daily_review 原硬编码空列表 → BehaviorAuditor/ExperienceEncoder
        死代码。此处把今日真实成交喂给审计器。
        pnl 用 (卖出价 - 买入加权均价) 近似已实现盈亏(仅 SELL 记, BUY 记 0)。
        注意: 不能查 sim_positions(全平仓后该行被删), 用 BUY 历史重建成本价。
        A股 T+1: 今日 SELL 的成本来自历史 BUY, 加权均价即系统 avg_cost 口径。
        """
        import sqlite3 as _sql
        try:
            today = str(date.today())
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            conn.row_factory = _sql.Row
            rows = conn.execute(
                "SELECT t.direction, t.symbol, t.quantity, t.price, t.amount, "
                "       pf.name AS account, "
                "       (SELECT COALESCE(SUM(b.quantity*b.price)/NULLIF(SUM(b.quantity),0), 0) "
                "        FROM sim_trades b "
                "        WHERE b.portfolio_id = t.portfolio_id AND b.symbol = t.symbol "
                "          AND b.direction = 'BUY' AND b.executed_at < t.executed_at) AS avg_cost "
                "FROM sim_trades t "
                "LEFT JOIN sim_portfolios pf ON pf.id = t.portfolio_id "
                "WHERE t.executed_at LIKE ? ORDER BY t.executed_at ASC",
                (today + '%',),
            ).fetchall()
            trades = []
            for r in rows:
                direction = r["direction"]
                price = float(r["price"] or 0)
                qty = float(r["quantity"] or 0)
                avg_cost = float(r["avg_cost"] or 0)
                pnl = round((price - avg_cost) * qty, 2) if direction == "SELL" and avg_cost > 0 else 0.0
                trades.append({
                    "direction": direction,
                    "symbol": r["symbol"],
                    "account": r["account"] or "?",
                    "quantity": qty,
                    "price": price,
                    "amount": float(r["amount"] or 0),
                    "pnl": pnl,
                    "followed_rules": True,  # 自动化规则下单默认守规则
                    "stop_loss_hit": False,
                    "take_profit_hit": False,
                    "reason": "",
                })
            conn.close()
            return trades
        except Exception:
            return []


#: ⭐⭐ 账本 `T-6`（2026-10-01）：两处「等标志」的忙等**无上界** ⇒ 到本阈值**升级出声一次**。
#: ⛔ **它【不】决定「要不要跳过」** —— ⚠ 顾问逐字否掉了裸跳过：这两处等待是**串行屏障**，
#:   跳过会让后续写库任务与仍在运行的上游**并发写同一张表**（`backfill_qfq_daily` **写**
#:   `stock_daily_qfq`、而 `factor_pnl` **读**同一张表）⇒ ⚠ 会重演 09-08 的 `database-is-locked` 实伤 ✓
#: ⛔ 也 **不** 复位标志（⚠ 那是**已记录的实伤**：误清 post_market 标志 ⇒ health_monitor 提前重启
#:   daemon + qfq_daily 提前起子进程撞库）✓
#: ⚠ 标度（⛔ 不是拍的）：被等的事件里**最长**的是 `factor_pnl` 的子进程
#:   `subprocess.run(..., timeout=3600)` ⇒ ⭐ 取 **2× 它 = 7200s**，与顾问给的公式
#:   `max(2×预算, 预算+1800s)` 在这条路径上**同值** ✓
#: ⛔ **别放大到 24h**（顾问逐字：「上界不要拍 24h」）—— ⚠ 那会让升级晚于它该说话的时刻 ✓
WAIT_ESCALATE_S = 7200


def _notify_async(title: str, body: str) -> None:
    """⭐ 在**一次性 daemon 线程**里推飞书 —— ⚠ 让【调度线程不等它】。

    ## ⚠ 为什么必须另起线程，⛔ 不是内联调 `send`

    本仓 `trading_daemon._bounded_fetch` 的 docstring 逐字：
    > ⚠ **必须是「调用方侧的截止」**：`urlopen(timeout=15)` 在 **Windows SSL read 卡死时不生效**
    > （本文件 08-25 事故注释），**只有另起线程才真能封顶**。

    ⭐ `Notifier.send` 内部是 `urlopen(..., timeout=10)` ⇒ ⚠ **按上面那条，它不构成真正的上界** ✓
    ⇒ ⭐ 若内联调用，就把一个**可能卡死的网络调用**放在了**调度线程**上 ——
    ⚠ 而那正是本仓 `N13` 那一族（tick 路径上的同步无界网络调用），
    且**本仓有专门的登记闸** `tests/test_tick_path_network_registry.py` **当场就会报它**（本次实测：它报了）✓
    ⇒ ⭐ 搬进一次性线程后，**调度线程立即返回**，`send` 也不再出现在那个循环体里 ✓

    ⛔ 失败静默 —— 形状照本文件既有三处告警：⭐ **一个告警不该把被监控的东西弄挂** ✓
    """
    def _run() -> None:
        try:
            from src.utils.notify import get_notifier
            get_notifier().send(title, body)
        except Exception:
            pass

    import threading
    threading.Thread(target=_run, name="notify-escalate", daemon=True).start()


def wait_should_escalate(elapsed_s: float) -> bool:
    """⭐ 判据本体（**纯函数 ⇒ 可拿已知坏样本喂靶**）——账本 `T-6`。

    ⭐ 它只回答一件事：**到点了要不要升级出声**。⛔ 不管「跳过」、⛔ 不管「复位标志」 ✓
    ⚠ 反向（必须同时成立）：⭐ **没到阈值 ⇒ 必须【不】升级**（⚠ 否则它就变成噪音源）✓
    """
    return elapsed_s >= WAIT_ESCALATE_S


#: ⭐ `status` 变成 `"trading"` 之后，`last_scan` 仍为 `None` 多久才算【真未扫描】。
#: ⚠ 标度理由（实测）：`trading_daemon.SCAN_INTERVAL = 60` / `SCAN_INTERVAL_ACTIVE = 45`，
#:   且 `:626` 置 `status="trading"` 后**同一 tick 内**才跑扫描、`:1054` 才写 `last_scan`
#:   ⇒ ⭐ 正常情形下 `last_scan is None` 只持续 **< 1 tick（60s）** ⇒ 本值取 **600s = 10×节拍** ✓
#: ⛔ 别放大成小时级：⚠ 那会把「真停摆」也放行（本仓「单向断言对放松方向失明」那一族）✓
TRADING_SCAN_GRACE_S = 600


def daemon_unscanned_is_abnormal(d: dict, now: float | None = None) -> bool:
    """⭐ 判据本体（**纯函数 ⇒ 可拿已知坏样本喂靶**）——账本 `T-5` ／ 原 `H2` ／ `#35`。

    ## 缺陷（原判据逐字）
    `elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15`
    —— ⚠ **没有时长维度** ⇒ daemon 刚切 `trading` 时 `last_scan` **必为 `None`**
    （它只在扫描完成时写）⇒ ⭐ **每个交易日开盘瞬间固定扣 15 分**（假阳性，且**只可能**产生假阳性）。

    ## 修法
    要求 `status == "trading"` 已持续 **> `TRADING_SCAN_GRACE_S`**（`trading_daemon` 每 tick 维护
    的 `status_since`）⇒ ⭐ **开盘瞬间不再扣**，而**真停摆仍扣**（⛔ 这是必须的反向，否则新门槛会
    变成**永不触发**）。

    ## ⚠ 判不了时不扣（有意，⚠ 方向要说清）
    `status_since` 缺失／非数（🌰 daemon 还没跑过第一 tick）⇒ 返回 `False`（**不扣分**）。
    ⭐ 理由：⭐ 扣分走的是**告警通道**，而本仓有实伤教训 —— **假阳性会把告警训成噪音**
    （见 `scheduler.py` 关于 `failed` 的那段）。⚠ 代价 = **启动后第一 tick 之前不扣**（≤60s）✓
    ⛔ 但 ⚠ 这**不是**「判不了就没事」：本函数只回答「**该不该扣分**」，
    真正的存活性另有 `/api/liveness` 的 `frozen` 那一支在管 ✓
    """
    if not isinstance(d, dict):
        return False
    if d.get("status") != "trading":
        return False
    if d.get("last_scan") is not None:
        return False
    since = d.get("status_since")
    if not isinstance(since, (int, float)):
        return False
    return ((now if now is not None else time.time()) - since) > TRADING_SCAN_GRACE_S


def _score_scheduler_events(s: dict) -> tuple[int, list[str]]:
    """调度四项的 `/api/health` 扣分 —— 纯函数，**为了能被已知坏样本喂靶**（W36 / #80 残余二）。

    ## 为什么抽成纯函数（2026-09-26）
    原来它内联在 `APIHandler` 的 health 分支里，**不可单测** —— 仓内已有先例
    `tests/test_health_daemon_frozen_guard.py` 的 docstring 自己承认：
    「打分是 HTTP handler 里的**内联代码**，当前**不可单测**（要抽 `_score_daemon()` 纯函数才行）
     ⇒ 它只能证明「那行在」，**证明不了「真的会扣分」**」。
    W36 的判据要的正是**后者**（「拿已知坏样本喂一遍证明它会红」）⇒ 抽出本函数，
    让「坏样本 ⇒ 扣分 + 出 issue」与「好样本 ⇒ 不扣分」**两个方向都能断言**。

    ## 四项的来源与分工（⛔ 别把下面两组混为一谈）
    - `failed_today` / `stuck_today`（**既有的**两条）：handler 跑了并报 `failed`，
      或 status 卡 `running` 超过该事件自己的预算。
    - `loop_stuck` / `missing_today`（**W36 本轮新接线的两条**）：`scheduler.get_status()`
      早在 `#80` 就**算好了**，但**零消费方** ⇒ 健康分对它们全盲。
      `is_loop_stuck` 的 docstring 逐字点名它要堵的洞就是「卡住时 health 仍报 100」；
      `missing_events` 的对应句是「今日事件全空、handler 一个没跑, health 仍报 score 100」
      ⇒ ⭐ **在此扣分是【接线】，⛔ 不是新增判据**。

    ## ⛔ 为什么**不**把 `empty_today` / `unverified_today` 一起接进来
    `scheduler.py` 在产出这两个字段的地方**逐字声明**过：
    「⚠ 为什么**不**并进 failed_today: 这两类**不**扣 /api/health 分
      (else 每天都会误报空枪, 告警被训成噪音)。但不并入 ≠ 可以看不见」。
    ⭐ 那个理由成立（幂等采集器「本次无新增」是**正常**结果，扣分会每天误报）
    ⇒ 本条**按该声明执行**：只接 `loop_stuck` / `missing_today`，⛔ 不动那两个。
    ⚠ 扣分口径与既有两条一致（各 −25，见 health 块其余项 −10/−20/−30 的梯度）。
    """
    _deduct = 0
    _issues: list[str] = []
    _failed = (s or {}).get("failed_today") or []
    _stuck = (s or {}).get("stuck_today") or []
    if _failed:
        _deduct += 25; _issues.append(f"调度事件失败: {','.join(_failed)}")
    if _stuck:
        _deduct += 25; _issues.append(f"调度事件中途死亡(卡在running): {','.join(_stuck)}")
    if (s or {}).get("loop_stuck"):
        _deduct += 25
        _issues.append(
            "调度循环心跳停滞(线程活着但循环不推进): 已 %.1fs > 阈值 %ss"
            % (s.get("loop_age_sec") or -1, s.get("heartbeat_stale_sec")))
    _missing = (s or {}).get("missing_today") or []
    if _missing:
        _deduct += 25; _issues.append(f"调度事件该跑未跑: {','.join(_missing)}")
    return _deduct, _issues


class APIHandler(SimpleHTTPRequestHandler):
    """HTTP handler with API endpoints + static file serving."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def do_GET(self):
        try:
            self._handle_request()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass  # 客户端断开(仪表盘超时/刷新) — 正常, 静默
        except Exception as e:
            try:
                self._send_json({"error": str(e)}, cache_seconds=0)
            except OSError:
                pass  # 客户端已断开, 错误响应也发不出

    def _handle_request(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        # API routes: shorter cache during market hours
        in_market = FinAgentAPI._is_market_hours()
        api_cache = 5 if in_market else 30
        if path == "/api/dashboard":
            self._send_json(FinAgentAPI.get_dashboard_data(), cache_seconds=api_cache)
        elif path == "/api/market":
            self._send_json(FinAgentAPI._get_market_snapshot(), cache_seconds=api_cache)
        elif path == "/api/portfolio":
            pname = params.get("portfolio", ["main_paper"])[0]
            self._send_json(FinAgentAPI._get_portfolio(pname))
        elif path == "/api/trading_day":
            self._send_json(FinAgentAPI._check_trading_day(), cache_seconds=3600)
        elif path == "/api/run_daily":
            self._send_json(FinAgentAPI.run_daily_pipeline())
        elif path == "/api/memories":
            self._send_json(FinAgentAPI.get_recent_memories(
                limit=int(params.get("limit", [10])[0])))
        elif path == "/api/briefing":
            self._send_json(FinAgentAPI._get_latest_briefing())
        elif path == "/api/search":
            keyword = params.get("q", [""])[0].strip()
            limit = int(params.get("limit", [20])[0])
            self._send_json(FinAgentAPI.search_stocks(keyword, limit), cache_seconds=15)
        elif path == "/api/quote":
            symbol = params.get("symbol", [""])[0].strip()
            if "," in symbol:
                self._send_json(FinAgentAPI.get_batch_quotes(symbol), cache_seconds=10)
            else:
                self._send_json(FinAgentAPI.get_single_quote(symbol), cache_seconds=10)
        elif path == "/api/scheduler":
            self._send_json(FinAgentAPI.get_scheduler_status())
        elif path == "/api/memory_audit":
            # 记忆内容正确性审计。?date=YYYY-MM-DD 可指定日, 默认今天。
            # 现算而非读日志 —— 日志只证明"跑过", 这里要的是"现在是否干净"。
            try:
                from src.agent.memory_auditor import MemoryAuditor
                _d = (parse_qs(urlparse(self.path).query).get("date") or [None])[0]
                self._send_json(MemoryAuditor().audit(_d), cache_seconds=60)
            except Exception as e:
                self._send_json({"error": f"{type(e).__name__}: {e}"})
        elif path == "/api/bilibili":
            self._send_json(FinAgentAPI.get_bilibili_knowledge())
        elif path == "/api/ant_fortune":
            self._send_json(FinAgentAPI.get_ant_insights(), cache_seconds=60)
        elif path == "/api/sina_learn":
            self._send_json(FinAgentAPI.get_sina_learning(), cache_seconds=60)
        elif path == "/api/miaoxiang/research":
            codes = [c.strip() for c in params.get("codes", [""])[0].split(",") if c.strip()]
            self._send_json(FinAgentAPI.get_miaoxiang_research(codes or None), cache_seconds=300)
        elif path == "/api/cashflow":
            self._send_json(FinAgentAPI._get_cashflow(), cache_seconds=3600)
        elif path == "/api/compare":
            self._send_json(FinAgentAPI.get_comparison())
        elif path == "/api/goals":
            self._send_json(FinAgentAPI.get_performance_goals())
        elif path == "/api/pnl":
            self._send_json(FinAgentAPI.get_daily_pnl(
                portfolio_name=params.get("portfolio", ["main_paper"])[0],
                year=int(params.get("year", [str(date.today().year)])[0]),
                month=int(params.get("month", [str(date.today().month)])[0])))
        elif path == "/api/ml":
            self._send_json(FinAgentAPI.get_ml_status())
        elif path == "/api/trades":
            self._send_json(FinAgentAPI.get_trade_history(
                limit=int(params.get("limit", [20])[0]),
                portfolio=params.get("portfolio", ["all"])[0]))
        elif path == "/api/daemon":
            self._send_json(FinAgentAPI.get_daemon_status())
        elif path == "/api/liveness":
            self._send_json(FinAgentAPI.get_liveness())
        elif path == "/api/health":
            score = 100
            issues = []
            try:  # Data freshness
                import sqlite3 as _s
                c = _s.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                latest = c.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
                c.close()
                from datetime import date as _d
                # stock_daily.date 是 'YYYY-MM-DD' 文本(非 'YYYYMMDD'), 旧代码按 [:4][4:6][6:8] 切片会 int('8-') 抛错
                # ⚠ 2026-09-26 修（账本 `#79`）：判据抽到 `data_freshness_stale()` —— 见它的 docstring
                #   （为什么不能只看天数、为什么必须传 `today - 1 天`、失败时为什么退回旧口径）。
                _stale, _why = data_freshness_stale(latest, _d.today())
                if _stale: score -= 20; issues.append(_why)
            except: score -= 20; issues.append("数据检查失败")
            try:  # Daemon heartbeat
                d = FinAgentAPI.get_daemon_status()
                if d.get("status") in ("not_started","crashed"): score -= 30; issues.append("守护进程离线")
                # last_scan 仅盘中扫描时更新; market_closed/午休/未开盘时 None 属正常, 只有 trading 状态该扫未扫才算异常
                # ⚠⚠ 2026-10-01 修（账本 `T-5`／原 `H2`／`#35`）：**原判据没有时长维度**
                #   ⇒ `daemon` 刚切 `trading` 时 `last_scan` 必为 `None` ⇒ **每个交易日开盘瞬间固定扣 15**。
                #   ⇒ ⭐ 判据抽到 `daemon_unscanned_is_abnormal()`（纯函数，**可拿已知坏样本喂靶**）；
                #     它要求 `status == "trading"` 已持续 > `TRADING_SCAN_GRACE_S`（600s）。
                #   ⭐ **反向必须一起喂**：真停摆**仍要**扣 15 —— ⛔ 否则新门槛会变成「永不触发」✓
                elif daemon_unscanned_is_abnormal(d): score -= 15; issues.append("守护未扫描")
                # ⚠ 2026-09-20 修 #78（fix-guard-infra 诊断 + team-lead 落地）：
                #   上面两条**都不读 `last_tick`** ⇒ daemon **冻结**时 `status` 仍是 `trading`、
                #   `last_scan` 是「陈旧但非 None」⇒ **两条扣分都不触发 ⇒ health 报 100**，
                #   静默窗口 = 300s(冻结阈值) + ≤30s(monitor 节拍) = **≤330s**。
                #   ⇒ 复用 `/api/liveness` 的 `frozen`（**项目已校准的同一真相**：同 300s/600s 阈值、
                #     同 `_post_market_active()` 豁免）—— **不在这里再定一套阈值**（那会造第二个事实源，
                #     正是本项目反复踩的那类缺陷），且这样两个端点**结构上不可能再互相矛盾**。
                #   ⚠ 放在 **elif 链尾**（不是独立 if）：`crashed` 时 `_daemon_frozen` 也可能为真
                #     ⇒ 独立 if 会**双重扣分(−60)**。链式结构性地避免了这一点。
                #   ⚠ `get_liveness()` 是 **零 DB/IO** 的轻量探针 ⇒ 在 health 里调用无代价。
                elif FinAgentAPI.get_liveness().get("frozen"):
                    score -= 30; issues.append("守护冻结/停止未重启(心跳停滞)")
            except: score -= 30; issues.append("守护检查失败")
            try:  # Strategy weights
                from src.agent.strategist import Strategist
                w = Strategist()._strategy_weights
                # 0.0 = 有意停用(ml_minute/ml_daily 判死下线), 不算异常; 只检查活跃策略(>0)
                active = [v for v in w.values() if v > 0]
                if active and (max(active) > 2.5 or min(active) < 0.3): score -= 10; issues.append("策略权重异常")
            except: pass
            try:  # 调度事件是否真跑完 —— 原来 health 完全不查这个
                # 调度器「已触发」的标记打在 handler 执行**之前**, 所以 events_today
                # 有记录不代表跑完了。08-28 实测: 今日事件全空、handler 一个没跑,
                # health 仍报 score 100 —— 存活性检查查不出正确性问题的又一例。
                s = FinAgentAPI.get_scheduler_status() or {}
                # ⚠ 2026-09-26（W36）：四项判分逻辑已抽到模块级 `_score_scheduler_events()`
                #   —— 内联时**不可单测**（仓内先例 `test_health_daemon_frozen_guard.py`
                #   自己承认「只能证明那行在，证明不了真的会扣分」），而 W36 的判据要后者。
                #   ⛔ 那条 `except: pass` 保持原样：health 打分**永不许**因调度查询失败而中断。
                _deduct, _iss = _score_scheduler_events(s)
                score -= _deduct; issues.extend(_iss)
            except: pass
            try:  # 新浪 K线反爬(HTTP 456)配额/封禁 —— 从"事后翻日志"变成"当场可查"
                # 背景: money.finance.sina.com.cn 的 K线接口对单 IP 连续约 4000 次返 456,
                # 改前 `except Exception: return 空` 一把抓 ⇒ 456 与「该代码无数据」无法区分,
                # 被封时链只会静默降级。现在计数/熔断状态在此暴露。
                from src.data.sources.sina_client import get_sina_kline_stats as _kstats
                _k = _kstats()
                _health_status["sina_kline"] = _k
                if _k.get("circuit_open"):
                    score -= 20
                    issues.append(f"新浪K线被反爬熔断(冷却余 {_k.get('cooldown_remaining_s')}s)")
                elif _k.get("http_456"):
                    # 累计 456 > 0 说明本进程生命周期内**被封过**; 未冷却中说明已自行恢复
                    score -= 10
                    issues.append(f"新浪K线本进程累计触发 456 ×{_k['http_456']}(最近 {_k.get('last_456_ts')})")
            except: pass
            self._send_json({
                "status": "ok", "timestamp": datetime.now().isoformat(),
                "daemon": FinAgentAPI.get_daemon_status(),
                "scheduler": FinAgentAPI.get_scheduler_status(),
                "health": _health_status,
                "score": max(0, score), "issues": issues,
            })
        elif path == "/api/deadzone":
            # 观察层死区带状态(09-09): 只读 observation_deadzone_state(deadzone 子进程盘后写入)
            # + 死亡证 JSON。纯读, 不触发任何交易。返回每因子状态机 state/consec/oos_sr/SE/anchor。
            try:
                import sqlite3 as _sql
                from src.simulation.execution_ledger import DB as _DB
                _dz_c = _sql.connect(_DB); _dz_c.execute("PRAGMA busy_timeout=3000")
                try:
                    _dz_rows = _dz_c.execute(
                        "SELECT factor,state,consec_out,consec_in,anchor,oos_sr,oos_se,"
                        "n_bets,last_date,death_reason,updated_at "
                        "FROM observation_deadzone_state ORDER BY factor").fetchall()
                except _sql.OperationalError:
                    _dz_rows = []          # 表尚未建(deadzone 一次都没跑过)
                finally:
                    _dz_c.close()
                factors = [{"factor": r[0], "state": r[1], "consec_out": r[2], "consec_in": r[3],
                            "anchor": r[4], "oos_sr": r[5], "oos_se": r[6], "n_bets": r[7],
                            "last_date": r[8], "death_reason": r[9], "updated_at": r[10]}
                           for r in _dz_rows]
                deaths = []
                _dz_deaths = Path(__file__).parent.parent / "docs" / "observation-deadzone-deaths.json"
                try:
                    if _dz_deaths.exists():
                        deaths = json.load(open(_dz_deaths, encoding="utf-8"))
                except Exception:
                    pass
                self._send_json({"factors": factors, "deaths": deaths,
                                 "updated_at": datetime.now().isoformat()}, cache_seconds=30)
            except Exception as e:
                self._send_json({"error": f"{type(e).__name__}: {e}"})
        elif path == "/" or path == "":
            # Serve index.html
            self.path = "/index.html"
            super().do_GET()
        else:
            # Serve static files
            super().do_GET()

    def _send_json(self, data, cache_seconds: int = 0):
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        if cache_seconds > 0:
            self.send_header("Cache-Control", f"max-age={cache_seconds}")
        else:
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass  # Silence HTTP logs


_health_status = {"daemon": "stopped", "scheduler": "stopped", "last_check": None}

import logging as _logging
_health_logger = _logging.getLogger("finagent.health")

def data_freshness_stale(latest, today, calendar=None) -> tuple[bool, str]:
    """数据新鲜度判据（`stock_daily.MAX(date)` 是否已陈旧）。

    ⚠⚠ 2026-09-26 修（账本 `#79`）：**原来只看「天数 > 2」⇒ 周一必然误报 −20。**
    周一早上 `MAX(date)` 是上周五 ⇒ `days_old = 3 > 2` ⇒ 固定扣分（长假同理）。
    ⭐ 实测（只读跑 `_load_cache()`，模拟未来 8 个周一）：**8/8 全部触发**。

    ## ⚠⚠ 这里有一个坑：`prev_trading_day(today)` 在**周一返回周一自己**

    `TradingCalendar.prev_trading_day(d)` 的语义是「**on or before** d」
    ⇒ ⭐ `prev_trading_day(today)` 在周一时 **== today**。

    ⚠⚠ **而「照字面改」的失败方式，是【形状 × 锚点】两轴的，⛔ 不是形状一轴。**
    （⭐ 我第一版只写了形状轴、且两条都在**错误锚点**那一行 —— 取证分身补齐了第 4 格。）

    | 锚点 | 形状 A：`days_old > 2` | 形状 B：`latest < expect` |
    |---|---|---|
    | ⛔ 错误锚点：`prev_trading_day(today)` | **普通周一**恒 0 ⇒ ⛔ **永不触发**（⚠ 长假后的周一除外：那时「expect」被推到节前，`days_old` 会 > 2，⭐ 实测 6 个周一里 **1/6** 触发） | 周一 `上周五 < 周一` ⇒ ⚠ **仍然触发**（⭐ 实测 **5/6**） |
    | ✅ 正确锚点：`prev_trading_day(today − 1天)` | ⚠ **仍然触发** ⇒ ⛔ **就是原缺陷**（⭐ 实测 **6/6**） | `latest == expect` ⇒ ✅ **修好**（⭐ 实测 **0/6**） |

    ⚠ **第 4 格（正确锚点 × 形状 A）不是假想 —— 它就是本函数的 `except` 兜底：**
    日历取不到时返回 `(days_old > 2, …)` ⇒ ⭐ **那条路上走的就是这一格**，
    而它的表现**不是「永不触发」，而是「没修、且没有任何新症状」**。

    ⇒ ✅ 只有**形状 B + 正确锚点**这一格是修法。
    ⚠ 我把**四格都写出来**，是因为：只写「形状 A ⇒ 永不触发」的话，
    下一个人会拿**正确锚点**去配形状 A，以为得到了一个安全的 no-op ——
    ⭐ **而拿回来的是原 bug，且没有任何新症状**。

    ## 失败方向（故意的）

    日历取不到时**退回旧的天数口径**，⛔ 不是「不报」——
    否则这个守卫会**静默失能**（本仓准则 18：单向守卫只在它见过的那个方向上有效）。

    Returns: `(是否陈旧, 给用户看的原因)`
    """
    from datetime import date as _d, timedelta as _td
    _latest_d = _d.fromisoformat(str(latest))
    days_old = (today - _latest_d).days
    try:
        if calendar is None:
            from src.utils.calendar import get_calendar
            calendar = get_calendar()
        # ⚠⚠ 2026-09-26 修（账本 `#127④` 的**消费者侧** —— 那边给 `TradingCalendar` 加了
        #   `is_fallback` 标志，而**当时零消费者**；本函数就是它 docstring 点名的那一个，`#79`）：
        #   ⭐ **兜底日历【不抛异常】⇒ 它原样走进了 `expect` 那条「看起来正常」的路**，
        #   ⚠ 于是**判据用了兜底日历、而输出里看不出用了它**。
        #
        # ⚠⚠ **我第一版修法是错的，记下来**：我一度把「兜底」当成「日历取不到」、
        #   直接**退回天数口径**。⛔ 那更坏：兜底日历**只在【节假日附近】错**
        #   （它把节假日当交易日 ⇒ 长假后的周一算错「上一交易日」），
        #   ⭐ **而普通周一它是【对的】** —— 偏偏「天数口径」在普通周一**必然误报**
        #   （`days_old = 3 > 2`，⭐ 那正是 `#79` 修掉的 −20）。
        #   ⇒ ⛔ 那样一改 = **每次降级时都拿【已知会误报的旧口径】换掉【大部分时候是对的】的日历**。
        #
        # ⇒ ✅ 正解是【标注，⛔ 不是替换】：**判据仍用日历**（它是更好的口径），
        #   ⭐ 但**把「降级」写进返回的原因串** —— 原因串是人读的那一项，
        #   所以「用了兜底日历」与「日历正常」在输出上**不再不可区分**。
        #   ⭐ 这也让 `is_fallback` 有了一条**真的被消费到输出里**的路径（⛔ 不是只被测试读）。
        _degraded = ""
        if getattr(calendar, "is_fallback", False):
            _degraded = ("；⚠ 日历已降级为兜底(不含节假日) ⇒ 临近长假时「上一交易日」可能算错，"
                         "本判据请打折看")
        expect = calendar.prev_trading_day(today - _td(days=1))
        return (_latest_d < expect,
                f"数据{_latest_d}早于上一交易日{expect}(今{days_old}天){_degraded}")
    except Exception as _e:
        # ⚠ 这一支**保持不变**（docstring「失败方向（故意的）」）：真取不到时退回天数口径，
        #   ⛔ 不是「不报」—— 否则守卫会静默失能（准则 18）。⚠ 只补一句**为什么**。
        return (days_old > 2,
                f"数据{days_old}天未更新（⚠ 日历不可用，已退回天数口径："
                f"{type(_e).__name__}: {_e}）")


def _daemon_frozen(inst) -> bool:
    """检测 daemon 卡死: 线程仍存活(is_alive True)但心跳 last_tick 停滞 >5 分钟。
    仅 _running 且已设置过 last_tick 时判冻结。"""
    if not getattr(inst, "_running", False):
        return False
    lt = inst._status.get("last_tick")
    if not lt:
        return False
    try:
        last = datetime.strptime(lt, "%Y-%m-%d %H:%M:%S")
    except Exception:
        return False
    return (datetime.now() - last).total_seconds() > 300


def _daemon_stopped_stale(inst, threshold_sec: int = 600) -> bool:
    """daemon 被 stop(_running=False) 且心跳 last_tick 停滞 >threshold_sec 秒。
    08-25 教训: post_market 中间异常会让 daemon 停在 stop 状态过夜(次日早盘无 daemon),
    而旧逻辑只判「崩溃(_running=True 线程死)」和「冻结(_running=True 心跳停)」,
    漏掉「停止后未按预期重启」。与 _daemon_frozen 互补: 那判「活着但卡死」, 这判「死了但该活」。"""
    if getattr(inst, "_running", False):
        return False
    lt = inst._status.get("last_tick")
    if not lt:
        return False
    try:
        last = datetime.strptime(lt, "%Y-%m-%d %H:%M:%S")
    except Exception:
        return False
    return (datetime.now() - last).total_seconds() > threshold_sec


# 盘后流水线是否正在运行(跨线程: scheduler 线程写, health_monitor 线程读)。
# 用显式标志而非硬编码 15:00-16:00 窗口: stock_daily 全市场串行采集常跑过 16:00
# (09-03 曾到 19:22), 硬窗口一过 health_monitor 就把「为盘后 stop 的 daemon」误判为
# 「停止未重启」而 start(), 与还在跑的盘后采集并发写库 → database is locked(09-04)。
_post_market_running = False
# ⭐⭐ 2026-09-27（账本 `#150` / `D3`）：**给它一个上界** —— 上面这个标志原来是**裸布尔、无 TTL**，
#   一旦卡在 True（finally 没跑到 / 进程被杀 / 竞态），`_post_market_active()` 就**永远返回 True**
#   ⇒ ⚠ **三条重启路（`stopped_stale` / `crashed` / `frozen`）被一起永久豁免**
#   ⇒ ⛔ **一只真死掉的 daemon 永远不会被自动拉起、且没有任何症状**。
#   ⚠ TTL 的取法（⛔ 不是取整到 4h/6h —— 台账 `#150` 逐字：「4h 恰好卡在刀口」）：
#     依据 = 注释自记的**最坏时长 4h17m**（09-03 采集到 19:22 − 排程 15:05）
#     ⇒ 取 **8h ≈ 1.9× 最坏**，**余量 ≈ 3h43m**。
#   ⚠ 超时后**不是静默复位**：`_post_market_active()` 会**响亮告警**（见该函数），
#     因为「标志卡住」本身是一个必须被看见的事件（本仓：静默失败比失败更坏）。
POST_MARKET_TTL = timedelta(hours=8)
_post_market_running_since: Optional[datetime] = None

# 因子P&L追踪子进程是否正在运行(跨线程: factor_pnl handler 起止处翻转, qfq_daily 读)。
# qfq_daily 写 stock_daily_qfq, factor_pnl 读同一张表, 两者并发会 database is locked。
_factor_pnl_running = False


def _post_market_running_live(now: datetime = None) -> bool:
    """⭐ 标志**在有效期内**吗（⚠ **含 TTL**，⛔ **不含** 15:00–16:00 硬窗口）。

    ## 为什么单独抽这一个（⚠ 2026-09-27，是【我自己当天的半个修复】逼出来的）

    我今天给 `_post_market_active()` 加了 TTL（见 `POST_MARKET_TTL`），⚠ **但同一个文件里
    `:3056` 的 `while _post_market_running or _factor_pnl_running:` 读的是【裸标志】**
    ⇒ ⭐ **那个等待【绕过】了 TTL** ⇒ ⚠ **标志卡 True 时它仍然无限等**
    ⇒ ⭐ **同一个标志、两种判定，而我只改了其中一处**（准则 23：判据该用在哪几处，得枚举）。

    ⚠ 这里**刻意不含**硬窗口：`:3056` 等的是「盘后/因子P&L 子进程还在跑吗」——
    ⚠ 那是**运行事实**，⛔ 不是「现在是不是盘后时段」⇒ ⭐ 把它换成 `_post_market_active()`
    会让等待在 **15:00–16:00 提前结束**，⚠ **那是行为变更** ⇒ 故只复用 TTL 那半。
    """
    if not _post_market_running:
        return False
    if _post_market_running_since is None:
        return True                    # ⚠ 老路径没记时间戳时保守当「仍在跑」（⛔ 不改变既有语义）
    return ((now or datetime.now()) - _post_market_running_since) <= POST_MARKET_TTL


def _post_market_active(now: datetime = None) -> bool:
    """盘后流水线时段: daemon 被 stop 属正常(避免组合竞争), 不应判「停止未重启」。
    看显式运行标志(_post_market_running, scheduler 在 post_market 起止处翻转),
    兜底 15:00-16:00 硬窗口(仅交易日)。

    ⭐⭐ 2026-09-27（账本 `#150`）：标志现在是**有上界的** —— 见 `POST_MARKET_TTL`。
    超时 ⇒ ⛔ **不再豁免**（并把 flag 视为卡住）· ⚠ **且响亮告警**（⛔ 不静默）。
    """
    _pm = _post_market_running
    if _pm and _post_market_running_since is not None:
        _age = (now or datetime.now()) - _post_market_running_since
        if _age > POST_MARKET_TTL:
            # ⚠ 标志卡住：**不豁免**（让三条重启路恢复工作）· ⛔ 不静默
            _health_logger.warning(
                "post_market 标志卡住: _post_market_running 已 True %s > TTL %s ⇒ "
                "本次**不豁免**重启路（⛔ 不是静默复位：这个标志本该在 finally 里被清）",
                _age, POST_MARKET_TTL)
            return False
    if _pm:
        return True
    from datetime import time as _t
    now = now or datetime.now()
    if now.weekday() >= 5:
        return False
    return _t(15, 0) <= now.time() <= _t(16, 0)


# 盘中分钟采集心跳告警状态(去重用)
_minute_heartbeat = {"last_alert": None}


def _minute_heartbeat_stale(now: datetime, last_ts: Optional[str]) -> tuple:
    """纯函数(可单测): 判断全宇宙分钟采集是否停摆。
    now=当前时间, last_ts=最近一次全宇宙快照时间戳("YYYY-MM-DD HH:MM" 或 ":MM:SS")
    或 None。
    返回 (是否停摆, 描述)。全宇宙快照实际每 5~7 分钟一帧(含 Sina 抓取 ~30s +
    daemon 5 分钟节流漂移), 阈值设 12 分钟(>2 个完整周期)才判停摆, 避免旧 6 分钟
    阈值在健康采集下频繁"擦肩误报"(2026-08-26 已证实: 113 快照零断层仍告警)。"""
    if last_ts is None:
        return True, "今日无全宇宙快照"
    # ⭐ #202（2026-10-09）：写者补了 `:00`（`minute_collector.py` 的 `minute_key`）
    #   ⇒ 原来只吃无秒形的 `strptime(…,"%Y-%m-%d %H:%M")` 会对带秒串抛
    #   "unconverted data remains: :00" ⇒ 而下面 except 判【不停摆】⇒ ⚠ 告警会
    #   **静默失明**（这正是 :1795 那句「08-24 早盘宕掉后采集静默停摆」要防的）。
    #   ⇒ 截到分钟精度（本函数算的就是 gap_min）⇒ 两种格式都吃。
    try:
        last_dt = datetime.strptime(last_ts[:16], "%Y-%m-%d %H:%M")
    except Exception:
        return False, ""
    gap_min = (now - last_dt).total_seconds() / 60.0
    if gap_min > 12:
        return True, f"已 {gap_min:.0f} 分钟无全宇宙快照"
    return False, ""


def _check_minute_heartbeat(now: datetime = None,
                            db_path: str = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"):
    """盘中守护: 交易时段内若全宇宙分钟采集停摆(>12 分钟无快照), 告警。
    解决 08-24 教训: 早盘 web_server/daemon 宕掉后全宇宙采集静默停摆,
    之前要等盘后 22:31 体检(validate_minute_coverage)才暴露, 丢一整个早盘。
    now/db_path 可注入以便单测(模拟停摆)。"""
    from datetime import time as _dt_time
    now = now or datetime.now()
    if now.weekday() >= 5:  # 周末不查
        return
    # ⚠ 2026-09-25 加：**休市日也不查**。原来只挡周末（上一行），于是**节假日**
    #   （如 2026-09-25 中秋，恰逢周五）照样往下走、按【钟点】判「交易时段」
    #   ⇒ 没有分钟数据 ⇒ 判「采集停摆」⇒ 每 10 分钟推一次飞书（当日 09:40-11:20 实测 11 条）。
    #   ⚠ 复用本仓**已有的权威源** `TradingScheduler._is_trading_day`（`scheduler.py:756`：
    #     带 20s 硬超时 + 600s 退避 + 只缓存成功答案）⇒ ⛔ **不在此直接调
    #     `get_trade_calendar()`** —— akshare 内部 requests 不暴露 timeout，
    #     那正是 backlog #80 治过的「调度线程永久停摆」。
    #   ⚠ fail-safe：scheduler 还没起来 / 抛异常 ⇒ **保持原行为**（只挡周末）⇒ 无回归。
    try:
        _sched = _scheduler_instance
        if _sched is not None and not _sched._is_trading_day(now.date()):
            return
    except Exception as _e_cal:
        _health_logger.debug("Minute heartbeat: trading-day check unavailable: %s", _e_cal)
    t = now.time()
    in_trading = ((_dt_time(9, 30) <= t <= _dt_time(11, 30))
                  or (_dt_time(13, 0) <= t <= _dt_time(15, 0)))
    if not in_trading:
        return
    # 开盘后首个全宇宙快照需 ~30s 采集 + 5 分钟节流, 前 10 分钟是正常冷启动期, 不告警。
    if t <= _dt_time(9, 40) or (_dt_time(13, 0) <= t <= _dt_time(13, 10)):
        return

    today = now.strftime("%Y-%m-%d")
    try:
        import sqlite3 as _sql
        c = _sql.connect(db_path)
        row = c.execute(
            "SELECT MAX(timestamp) FROM ("
            "  SELECT timestamp, COUNT(*) n FROM minute_bars "
            "  WHERE timestamp LIKE ? GROUP BY timestamp HAVING n > 5000"
            ")", (today + "%",)).fetchone()
        c.close()
    except Exception as e:
        _health_logger.warning("Minute heartbeat check failed: %s", e)
        return
    last_ts = row[0] if row and row[0] else None
    _health_status["minute_heartbeat"] = {"last_full_snapshot": last_ts}

    stale, gap_desc = _minute_heartbeat_stale(now, last_ts)
    if not stale:
        return

    # 去重: 同一停摆周期最多每 10 分钟告警一次(health monitor 30s 一轮, 避免刷屏)。
    last_alert = _minute_heartbeat.get("last_alert")
    if last_alert:
        try:
            if (now - datetime.strptime(last_alert, "%Y-%m-%d %H:%M")).total_seconds() < 600:
                return
        except Exception:
            pass
    _minute_heartbeat["last_alert"] = now.strftime("%Y-%m-%d %H:%M")

    _health_logger.warning("Minute collection stalled: %s (last=%s)", gap_desc, last_ts)
    try:
        from src.utils.notify import get_notifier
        get_notifier().send(
            "分钟采集停摆告警",
            f"{today} {now.strftime('%H:%M')} 盘中 {gap_desc}, 最近全宇宙快照 {last_ts} — 检查 web_server/daemon 是否存活",
        )
    except Exception:
        pass


def _health_monitor():
    """Background thread: auto-restart crashed daemon/scheduler."""
    global _daemon_instance, _scheduler_instance, _health_status
    import time as _time
    while True:
        _time.sleep(30)  # Check every 30s
        _health_status["last_check"] = datetime.now().strftime("%H:%M:%S")
        try:
            # Check + restart daemon.
            # 判定「真崩溃」依据线程是否已死: 故意 stop() 会让 _running=False 且线程结束,
            # 不应误判为崩溃重启; 真崩溃是 _running 仍 True 但线程已死(未捕获异常杀线程)。
            if _daemon_instance is None:
                # ⚠ #74 修复（2026-09-19）：原实现在这里**整块跳过** ⇒ 实例为 None
                #   （启动时构造/start 抛异常，只 print 一行）时**永远无守护**。
                #   ⇒ 现在改为**重建**，并走 `_spawn_daemon()`（唯一创建点 + 退避）。
                #   退避由 `_spawn_daemon` 内部管；这里每次只调一次，不自己循环。
                _ok, _why = _spawn_daemon()
                if not _ok:
                    _health_status["daemon"] = f"NO-INSTANCE ({_why})"
                else:
                    _health_logger.warning("Daemon 实例缺失 ⇒ 已重建（原为 None）")
            if _daemon_instance is not None:
                th = getattr(_daemon_instance, "_thread", None)
                # ⭐⭐ 2026-09-27（账本 `D3` / `#77`）：**`crashed`/`frozen` 也加盘后豁免** ——
                #   原来**只有** `stopped_stale` 带 `and not _post_market_active()`，
                #   ⇒ ⚠ 盘后 `post_market` 一开始就 `stop()` daemon ⇒ `_running=False`，
                #     而**竞态窗内**该 daemon 可能已是 `crashed`/`frozen` ⇒ 被误重启 ⇒
                #     与还在跑的盘后采集并发写库（⭐ 正是 09-04 `database is locked` 那个形状）。
                #   ⚠ 「加哪个谓词」台账欠定（`_post_market_active()` ≠ `_post_market_running`）⇒
                #     ⭐ **本处取 `_post_market_active()`**：与 `stopped_stale` **同一个**，
                #     三条路共用一套判据（⛔ 不造第二个事实源）。
                #   ⚠ 可达性：正常盘后两支**结构上为假** ⇒ 只在竞态窗可达 ⇒
                #     ⭐ 回归锁必须**显式构造那个窗**（否则修与未修同形、测不出来）。
                crashed = (th is not None and not th.is_alive()
                           and _daemon_instance._running
                           and not _post_market_active())
                frozen = (_daemon_frozen(_daemon_instance)
                          and not _post_market_active())
                stopped_stale = (not _daemon_instance._running
                                 and _daemon_stopped_stale(_daemon_instance)
                                 and not _post_market_active())
                if crashed or frozen or stopped_stale:
                    _health_logger.warning(
                        "Daemon %s — auto-restarting",
                        "crashed" if crashed else ("frozen" if frozen else "stopped"))
                    try:
                        if frozen:
                            _daemon_instance.force_restart()
                        else:
                            _daemon_instance.start()
                    except Exception:
                        pass
                _health_status["daemon"] = _daemon_instance._status.get("status", "?")
            # Check + restart scheduler (same thread-alive detection as daemon)
            # ⭐⭐ 2026-09-30（账本 `#147`）：**原来这里【没有 else】** ——
            #   ⚠ `if _scheduler_instance is not None:` 之后直接就是那条「线程死了就重启」的支
            #   ⇒ ⭐ **实例为 `None`（= 构造失败）时整块被跳过** ⇒ 永久无调度且**静默**
            #     （`_health_status["scheduler"]` 会停在初始值 `"stopped"`，与「还没起」不可区分）✓
            #   ⭐ 而下面那条支**只管「实例在、线程死了」**（`_running` 仍 True）⇒ ⭐ 两件事 ✓
            #   ⇒ 本笔补 `else`：**实例为 None ⇒ 走唯一创建点重建**（与 daemon 那半 `:1691` 同形）✓
            if _scheduler_instance is None:
                _ok_s, _why_s = _spawn_scheduler()
                if _ok_s:
                    _health_logger.warning("Scheduler 实例缺失 ⇒ 已重建（原为 None）")
                else:
                    _health_status["scheduler"] = f"NO-INSTANCE ({_why_s})"
            else:
                sth = getattr(_scheduler_instance, "_thread", None)
                if (sth is not None and not sth.is_alive()
                        and _scheduler_instance._running):
                    _health_logger.warning("Scheduler crashed — auto-restarting")
                    try: _scheduler_instance.start()
                    except: pass
                _health_status["scheduler"] = "running" if _scheduler_instance._running else "stopped"
            # 盘中分钟采集心跳告警(全宇宙快照停摆即告警)
            try:
                _check_minute_heartbeat()
            except Exception as _e_mh:
                _health_logger.error("Minute heartbeat error: %s", _e_mh)
        except Exception as e:
            _health_logger.error("Health monitor error: %s", e)


def _setup_file_logging():
    """落盘日志: web_server 崩溃 traceback 之前全丢在最小化控制台, 现在写入 web_server.log。
    含未捕获异常钩子(主线程 + daemon 线程), 保证任何崩溃都留下 traceback。
    """
    import logging as _logging
    import logging.handlers as _lh
    _log_path = Path(__file__).resolve().parent.parent / "web_server.log"
    _root = _logging.getLogger()
    if not any(getattr(h, "baseFilename", None) == str(_log_path) for h in _root.handlers):
        _fh = _lh.RotatingFileHandler(_log_path, maxBytes=10 * 1024 * 1024,
                                      backupCount=3, encoding="utf-8")
        _fh.setFormatter(_logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
        _root.setLevel(_logging.INFO)
        _root.addHandler(_fh)

    def _excepthook(exc_type, exc, tb):
        _logging.getLogger("finagent").critical(
            "Uncaught exception in thread %s", threading.current_thread().name,
            exc_info=(exc_type, exc, tb))
    sys.excepthook = _excepthook

    def _threading_excepthook(args):
        # threading.excepthook 只传 1 个 ExceptHookArgs 对象(sys.excepthook 传 3 元组);
        # 直接复用 3 参 _excepthook 会 TypeError(missing 2 args), 把线程崩溃的真实异常吞掉
        # (09-14 qfq 超时即被此 bug 掩盖, 只留 "Exception in threading.excepthook")。
        _excepthook(args.exc_type, args.exc_value, args.exc_traceback)
    threading.excepthook = _threading_excepthook  # Python 3.8+: daemon 线程未捕获异常也落盘


def _redirect_stdout_to_file():
    """把 structlog + print 输出落盘(原本只进最小化控制台, 进程一死就丢)。

    08-25 教训: post_market 崩在 stop→start 之间, 但 news/scraper 等模块的 structlog
    [debug]/[info] 全走 stdout, 只显示在控制台, 进程被 kill 后无从查证。用 sys.stdout
    重定向即可捕获 —— structlog 的 PrintLogger 在调用时才取当前 sys.stdout, 不缓存构造
    时的旧对象(已实测验证)。web_server.log 是普通 logging(RotatingFileHandler), 不受影响。

    08-25 起按日命名 web_server.stdout.YYYY-MM-DD.log(每进程启动写当日文件), 便于
    「每日保存 + 检查 + 保留 3 天」: 由 FinAgent_LogArchive 计划任务每日清理 >3 天旧文件。
    """
    _out_path = Path(__file__).resolve().parent.parent / (
        f"web_server.stdout.{datetime.now().strftime('%Y-%m-%d')}.log"
    )
    try:
        _fh = open(_out_path, "a", encoding="utf-8", buffering=1)  # 行缓冲, 崩溃也留痕
        sys.stdout = _fh
        sys.stderr = _fh
    except OSError:
        pass  # 落盘失败不阻断服务启动, 顶多退回控制台


_instance_lock_fd = None   # 进程期内持有；模块级以防被 GC 关掉

# 单实例锁文件路径 —— **提到模块级是为了可测**（2026-09-19）：
# 测试要能把它指到 tmp 路径。否则「生产 web_server 在跑」时 `.web_server.lock` 被占，
# 子进程 `msvcrt.locking(LK_NBLCK)` 抛 `PermissionError` ⇒ 单实例守卫的两条测试**必红**。
# 但红的原因**不是锁坏了，是服务开着** —— 一个「生产一跑就报红」的守卫会被当噪声忽略，
# 比没有守卫更糟（实测触发：PID 12768 监听 8888，锁文件 mtime 2026-09-19 21:43）。
# 同类纠正见 tests/test_single_instance_lock.py 的前置条件说明。
_LOCK_PATH = Path(__file__).parent.parent / ".web_server.lock"


def _acquire_instance_lock() -> bool:
    """**真锁**（非探测）的单实例闸门 —— 见 #76 的 TOCTOU。

    ## 为什么不能用 `_port_already_serving` 当闸门

    那是**探测**：`connect()` 能连上 ⇒ 以为有人。但探测与「本进程继续启动」之间
    有**时间窗**（TOCTOU）：两个进程可以**都**通过探测 ⇒ 都起 `TradingDaemon`
    ⇒ **对同一账户重复下单**。代码注释自己也写了「必须在起守护之前检查」——
    **检查解决不了竞态，锁才行**。

    ## 为什么用 `msvcrt.locking`（Windows）

    · **内核级原子** ⇒ 无 TOCTOU ✓
    · **进程死亡时由 OS 自动释放** ⇒ **不会留陈旧锁**（这正是「用 PID 文件」的经典坑：
      进程崩了留下 PID 文件，下次启动被误判成「已有实例」而**拒绝启动**）✓

    ## 失败方向很重要

    · 拿不到锁 ⇒ 说明**确有**另一实例 ⇒ 拒绝启动（宁可 dashboard 挂，也不双实例下单）✓
    · **取锁机制本身出错**（如非 Windows 无 msvcrt）⇒ **返回 True 放行**，由后面的
      端口探测兜底 —— **绝不能让「锁的实现有问题」变成「服务起不来」**。
    """
    global _instance_lock_fd
    try:
        import msvcrt
        fd = os.open(str(_LOCK_PATH), os.O_CREAT | os.O_RDWR)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)   # 非阻塞；已被占则抛 OSError
        _instance_lock_fd = fd                    # **持有到进程结束**，不关
        return True
    except OSError:
        return False                              # 被别的实例持有 ⇒ 拒绝启动
    except Exception:
        return True                               # 锁机制不可用 ⇒ 放行，交给端口探测


def _port_already_serving(port: int = PORT) -> Optional[int]:
    """端口 8888 是否已有进程在监听, 返回其 PID(没有则 None)。

    Windows 的 SO_REUSEADDR 允许**两个进程同时 bind 同一端口**(Linux 不允许), 而
    HTTPServer 默认 allow_reuse_address=True → 第二个 web_server 不会 bind 失败,
    会静默启动**第二个 TradingDaemon**, 对同一账户重复下单。08-28 实测:
    裸 python(3.14) 起的实例没起守护, 但把 HTTP 抢走了, health 全被它答。
    必须用「端口是否已有人占」做单实例闸门, 而不是依赖 bind 抛错。
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.0)
    try:
        s.connect(("127.0.0.1", port))
        return port  # 能连上 = 有人已经在服务
    except OSError:
        return None
    finally:
        s.close()


def _qfq_baostock_run(py: str, timeout_s: int = 14400, stall_min: int = 20,
                      poll_s: int = 60) -> tuple[bool, str]:
    """运行 baostock 前复权追加(独立子进程), 带「停滞检测 + 超时」双闸。

    返回 (ok, msg): ok=False 时 msg=失败/被 kill 原因; ok=True 时 msg=输出尾部。

    停滞检测: qfq_daily 窗口内 stock_daily_qfq 唯一写者是本子进程(post_market/factor_pnl
    已按调用方 while 闸门结束), 故「表总行数」是干净进度信号。20min 无新增 → baostock 数据
    投递层挂起(09-14 实测只写 115/6864 就卡死) → kill。4h 超时兜底(全宇宙追加 ~2h 余量)。

    隔离(用户硬要求): baostock 熔断器(baostock_client._CB_*)是本子进程内存态, kill 即销毁,
    绝不跨进程污染 tushare 兜底子进程; tushare 脚本也不 import baostock_client, 零共享。
    """
    import subprocess
    import sqlite3
    DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    proc = subprocess.Popen(
        [py, "backfill_qfq_daily.py"],
        cwd=r"C:/Users/<USER>\finagent",
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace",
    )

    def _rows() -> int:
        try:
            con = sqlite3.connect(DB, timeout=3)
            n = con.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
            con.close()
            return n
        except Exception:
            return -1  # DB 锁/异常: 本次轮询读不到, 不计入停滞(不误杀)

    t0 = time.time()
    last_n = _rows()
    last_growth = time.time()
    killed = None
    ret = None
    while True:
        ret = proc.poll()
        if ret is not None:
            break  # 子进程自然结束(成功或非 0)
        cur = _rows()
        if cur > last_n:
            last_n = cur
            last_growth = time.time()
        elif cur >= 0 and time.time() - last_growth > stall_min * 60:
            killed = f"停滞({stall_min}min 无新增行, 疑似 baostock 挂起)"
            break
        if time.time() - t0 > timeout_s:
            killed = "超时(4h)"
            break
        time.sleep(poll_s)

    if killed:
        proc.kill()
        try:
            proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        return False, killed

    out, err = proc.communicate()
    if ret == 0:
        tail = "\n".join((out or "").strip().splitlines()[-3:])
        return True, tail
    err_lines = (err or "").strip().splitlines()
    return False, (err_lines[-1] if err_lines else f"exit {ret}")


def _qfq_tushare_fallback(py: str, days: int = 5) -> tuple[bool, str]:
    """tushare 兜底(独立子进程独立熔断): 秒填 99.8% 股票 qfq(只缺 11 边缘股 + 基金[因子剔])。

    ⚠⚠ 2026-10-09 修 (**用户逐字授权**:「改成两步调用: 先 `--days N` 取数, 再 `--commit`
      合并; 两步都 `rc=0` 才算成功」): 原形状是**一次调用** `--days N --commit` ——
      ⛔ **那是 100% 静默空转**。根因 = `backfill_qfq_tushare.py:251-260` 是 `if/elif` 链：
      带 `--commit` 就走 `:256` ⇒ **只跑 `commit()+stats()`，`backfill()` 从不执行**
      ⇒ 它只是把【冻结在旧日期的暂存表】`stock_daily_qfq_new` 用 `INSERT OR IGNORE`
      重并一遍(⛔ **0 新行**) ⇒ `rc=0` ⇒ 本函数判成功 ⇒ 调度器打印
      「tushare 兜底完成(99.8% 股票)」**并发出成功通知**。
      ⚠ 实测后果(2026-10-09)：baostock 16:30 挂起后，10-09 的 `stock_daily_qfq`
      停在 **2,236/7,097 = 31.51%**，而兜底**一路报绿** —— 整条自愈链零告警，
      只有数据新鲜度哨兵抓到(`rc=3`)。
      ⚠ 那个错的一行式是**从 `docs/evidence-20260919-d-urgent.md:159` 抄来的**，
        而该文件 `:20-22` **逐字写着正确的两步** ⇒ 「说明里有」⛔ 不等于「调用方按它做」。

    ⇒ 现形状 = 脚本自己 docstring 声明的两步(`backfill_qfq_tushare.py:16-17`)：
      ① `--days N` 把目标日期**取进暂存表**；② `--commit` 把暂存表**并进主表**。
      ⚠ **两步都 `rc==0` 才返回 True**；⛔ 任一步非 0 ⇒ 立即 `return False`(带上是哪一步)。

    隔离: tushare 脚本用 tushare 自己的 _pro/_pull 重试退避, 不 import baostock_client,
    与 baostock 熔断器零共享状态。--days 覆盖 baostock 可能的多日宕机缺口(仍 ~1min)。
    """
    import subprocess

    def _run_stage(extra: list) -> tuple:
        """跑一步；⛔ 不在内部吞 `TimeoutExpired`(交给调用方统一处理)。"""
        r = subprocess.run(
            [py, "backfill_qfq_tushare.py", *extra],
            cwd=r"C:/Users/<USER>\finagent",
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=1200,  # 20min(~1min 正常, 留足 tushare 限频退避余量)
        )
        return r.returncode, (r.stdout or ""), (r.stderr or "")

    try:
        rc1, out1, err1 = _run_stage(["--days", str(days)])   # ① 取数 → 暂存表
        if rc1 != 0:
            _el = (err1 or "").strip().splitlines()
            return False, "tushare 取数失败: " + (_el[-1] if _el else "exit %s" % rc1)
        rc2, out2, err2 = _run_stage(["--commit"])            # ② 暂存表 → 主表
        if rc2 != 0:
            _el2 = (err2 or "").strip().splitlines()
            return False, "tushare 合并失败: " + (_el2[-1] if _el2 else "exit %s" % rc2)
    except subprocess.TimeoutExpired:
        return False, "tushare 兜底超时(20min)"
    tail = "\n".join((out1 + "\n" + out2).strip().splitlines()[-3:])
    return True, tail


def _run_mairui_pool_event(module: str, label: str, table: str, log_name: str,
                           steps: list) -> dict:
    """跑一个 mairui 池采集器(**子进程隔离**) → 返回 A16 产出声明 dict。

    ⚠ **三个** mairui 池事件(`mairui_ztgc` / `mairui_dtgc` / `mairui_zbgc`)共用本函数 ——
    它们的机制**逐字相同**(子进程 + 日志 + rc 记账 + soft), 只有模块名/标签/表名不同
    ⇒ 抄三份 = 下次只改一处的经典失败形状(准则 17「半个修复」/23「该用在哪几处」)。

    设计要点(逐条有出处, 见调用处的长注释):
      · **subprocess 隔离**: 400 日缺口回补可能跑 7-10min, 进程内跑会占住 handler 线程。
      · **rc 是唯一可信的产出信号**: 行数落在**子进程**的库里, 进程内数不到。
      · **不 raise(soft)**: 观察层(record-only)数据; 判据 = **失败能不能自己回来**
        (`web_server.py` 里 zzshare_semantic 分支末尾逐字写着这句)。这些池的采集器都会跑
        **无参数默认模式**(扫 index_daily 全区间 + done 集合过滤) ⇒ 本次落下的一次缺口
        下次跑会自动补齐 ⇒ 可自愈 ⇒ soft 可辩护。⛔ 别把它改成 raise: 那只是把
        「可自愈的延迟」变成「不可恢复的告警」, 反而更坏。
        ⚠ dtgc/zbgc 另在**前面**多跑一步 `--days 30`(理由见调用处) ⇒ 它们的 `steps` 是两步。
      · **soft ≠ ok**(A16): `rc != 0` / 超时 / 异常 ⇒ `produced=0` ⇒ `empty`
        (非 ok, 也不扣 health 分)。⛔ 不许无条件报 `OUTCOME_NO_COUNT`。

    `steps` = 每步的 CLI 参数列表(如 `[["--days","30"], []]`); 逐步跑, **任一步非 0 即整体非 ok**。
    """
    import subprocess
    from src.agent.scheduler import OUTCOME_NO_COUNT
    py = (sys.executable if "Python311" in sys.executable
          else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
    cwd = str(Path(__file__).parent.parent)
    log = Path(cwd) / "logs" / log_name
    print(f"  [Scheduler] {label}: {module.rsplit('.', 1)[-1]}(默认增量续跑, 断层自愈)")
    rcs = []
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8", errors="replace") as _f:
        for extra in (steps or [[]]):
            try:
                _f.write(f"\n===== {datetime.now().isoformat()} scheduler {label} "
                         f"{' '.join(extra) if extra else '(默认)'} =====\n")
                _f.flush()
                _memcap = [py, "-X", "utf8", "-m", "src.utils.mem_guard",
                           "--max-rss-mb", "2000", "--"]
                _r = subprocess.run(
                    _memcap + [py, "-X", "utf8", "-m", module] + list(extra),
                    cwd=cwd, stdout=_f, stderr=subprocess.STDOUT,
                    timeout=1500)
                rcs.append(_r.returncode)
                print(f"  [Scheduler] {label} {' '.join(extra) or '(默认)'} "
                      f"rc={_r.returncode}")
            except subprocess.TimeoutExpired:
                # 幂等可续: 超时只是没采完, 已落的日期次日会被 done 集合跳过
                rcs.append(-1)
                print(f"  [Scheduler] {label} {' '.join(extra) or '(默认)'} "
                      f"超时(1500s) — 幂等可续, 次日继续")
            except Exception as e:
                rcs.append(-2)
                print(f"  [Scheduler] {label} 失败(观察层,不阻断): {e}")
                try:
                    from src.utils.notify import get_notifier
                    get_notifier().send(f"{label}采集失败", str(e)[:300])
                except Exception:
                    pass
    print(f"  [Scheduler] {label} rc={rcs} (log: {log})")
    return {
        "produced": OUTCOME_NO_COUNT if (rcs and all(rc == 0 for rc in rcs)) else 0,
        "target": f"{table}(子进程 rc={rcs})",
        "note": (f"子进程 rc={rcs}; 行数查询 SELECT MAX(trade_date) FROM {table}; "
                 f"日志 logs/{log_name}"),
    }


def run_server():
    """Start the web dashboard server + trading daemon with auto-recovery."""
    # ⭐ **本进程 = 生产**（2026-10-10 · 账本 A131）——
    #   把此后本进程内每一次 LLM 调用在 `llm_calls.origin` 上标成 `production`。
    #   ⚠ 为什么在【入口】声明一次而不是在 103 个构造点数：见 `llm_client.set_default_origin` 的理由。
    #   ⚠ 放在 `run_server()`（而不是 `__main__` 守卫）里 ⇒ ⭐ **被别人 import 后调用也算生产**。
    #   ⛔ 若忘了这一句 ⇒ 本进程的调用落 `unknown` ⇒ 「生产通路还活着吗」那道闸会转红
    #     （**失败可见**，⛔ 不是悄悄通过）—— 这正是我们要的失败方向。
    try:
        from src.agent.llm_client import set_default_origin
        set_default_origin("production")
    except Exception as _e:                       # ⚠ 不静默、但⛔ 不因此拒绝启动
        print(f"[llm_calls] 标记生产来源失败(不影响启动)：{type(_e).__name__}: {_e}")
    _redirect_stdout_to_file()
    # ── 单实例闸门（**两道**）──────────────────────────────────
    # ⚠ #76 修复（2026-09-19）：原来只有**端口探测**，那是「检查」不是「锁」，
    #   两个进程可以**都**通过探测 ⇒ 都起 TradingDaemon ⇒ **重复下单**（TOCTOU）。
    #   ⇒ 第一道改为**内核级文件锁**（`_acquire_instance_lock`，无竞态、进程死自动释放）；
    #     第二道保留端口探测作兜底（锁机制不可用时仍有一层）。
    #   拒绝启动 = 宁可 dashboard 挂掉, 也不能起两个下单循环。
    if not _acquire_instance_lock():
        print(f"[FATAL] 已被另一个 web_server 实例持有单实例锁 —— 拒绝启动。")
        print("  防双 TradingDaemon 重复下单。若确认是残留, 见 watchdog.bat 的 killrestart。")
        return
    if _port_already_serving(PORT):
        print(f"[FATAL] 端口 {PORT} 已被占用 —— 已有一个 web_server 在跑。")
        print("  拒绝启动第二个实例(防双 TradingDaemon 重复下单)。")
        print("  若这是旧实例残留, 先 kill 掉再重启: 见 watchdog.bat 的 killrestart。")
        return
    _setup_file_logging()
    # Pre-initialize SQLAlchemy engine in MAIN thread so background daemon threads
    # can use the sessionmaker without blocking
    try:
        from src.data.storage.database import get_engine, get_session
        _eng = get_engine()
        _sess = get_session()
        _sess.close()
        print("  DB Engine: ready (NullPool, main-thread initialized)")
    except Exception as e:
        print(f"  DB Engine: pre-init failed ({e})")
    WEB_DIR.mkdir(parents=True, exist_ok=True)

    # Start health monitor thread
    health_thread = threading.Thread(target=_health_monitor, daemon=True)
    health_thread.start()

    # Start trading daemon in background
    global _daemon_instance, _state_lock
    ok, err = _spawn_daemon()
    if ok:
        print("  Trading Daemon: 500 stocks, every 90s")
    else:
        # ⚠ 不静默：留痕 + 写 _health_status，让守护与外部都能看见（原实现只 print 一行）
        print(f"  Trading Daemon: skipped ({err})")

    # Start trading scheduler in background
    global _scheduler_instance
    try:
        from src.agent.scheduler import (TradingScheduler, prevent_sleep, allow_sleep,
                                         schedule_banner)

        def on_schedule_event(event_name: str, description: str):
            """Handle scheduled trading events — accumulate learning.

            ⚠⚠ **A16(2026-09-23) 新增契约 —— 每个分支末尾必须 `return` 一个产出声明**:
                return {"produced": <落库行数 int>, "target": "<写到哪>", "note": "..."}
                return {"produced": OUTCOME_NO_COUNT, "target": ..., "note": "<证据在哪>"}
            `scheduler.judge_outcome` 据此判状态: **不声明 ⇒ `unverified`(默认拒绝)**、
            声明 0 ⇒ `empty`、>0 ⇒ `ok`。**没有声明就没有 ok。**

            为什么: 改前 scheduler 是「handler 不抛异常 ⇒ 记 `ok`」, 而 09-23 实测
            `itick_daily` 两批 klines 全 401 → 被 `increment()` 内部 `except: continue`
            吞掉 → 0 条 → handler 正常 return → **状态报 `ok`, 字段主动误导**。

            `OUTCOME_NO_COUNT` 只给**真的没有可数行数**的事件(子进程事件/复合复盘),
            且**必须**带非空 `note` 写明证据在哪 —— 图省事塞 no-count 正是本项要消灭的东西。
            """
            from datetime import date
            from src.agent.scheduler import OUTCOME_NO_COUNT
            today = date.today()
            global _daemon_instance
            print(f"\n  [Scheduler] {event_name}: {description}")

            # Lazy-cached LLM client (replaces fragile dir() hack)
            def _get_llm():
                if not hasattr(on_schedule_event, '_cached_llm'):
                    from src.agent.llm_client import LLMClient
                    on_schedule_event._cached_llm = LLMClient(provider="deepseek")
                return on_schedule_event._cached_llm

            try:
                if event_name == "pre_market":
                    from src.agent.briefing import BriefingGenerator
                    from src.agent.llm_client import LLMClient
                    _produced = 0   # A16 产出声明累计(晨报字符 + 打新指令条)
                    idx = _bounded_sina_call(
                        lambda: _sina(False, 300).get_index_quotes(["000001", "399001", "399006"]),
                        "web-sched-premarket-index")
                    idx_str = f"上证{idx.iloc[0]['price']:.0f}({idx.iloc[0]['change_pct']:+.2f}%)" if idx is not None and len(idx)>0 else "无数据"
                    # 海外宏观观察层(贵金属/利率/通胀) — record-only, 补「海外宏观→A股情绪」盲区(09-12)
                    try:
                        from src.data.overseas_macro import format_briefing_line, record_overseas_macro
                        _om_line = format_briefing_line()
                        if _om_line:
                            idx_str += "\n" + _om_line
                        record_overseas_macro()
                    except Exception as _om_e:
                        # ⚠ 2026-09-20 修：原为 `except Exception: pass` —— 实测该表自 2026-09-12
                        # 建立起**每个交易日的写入都在抛错**（活表 16 列 vs SCHEMA/INSERT 18 列，
                        # 缺 au_futures_close/ag_futures_close，而 `CREATE TABLE IF NOT EXISTS`
                        # 对已存在的表是空操作 ⇒ 后加的列从未迁移）⇒ **5 个交易日静默丢失、零告警**。
                        # 观察层这行数据**不可自愈**（贵金属/美债是实时快照）⇒ 必须响。
                        # 但**不阻断 pre_market**（简报少一行宏观仍可用）⇒ 对齐 mairui_ztgc 的
                        # record-only 策略：**记 ERROR + 通知，不上抛**。
                        _logging.getLogger("finagent.overseas_macro").error(
                            "海外宏观观察层写入失败（该日数据永久缺失）: %s", _om_e)
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send(
                                f"⚠ 海外宏观观察层写入失败（该日观察数据将永久缺失）: "
                                f"{type(_om_e).__name__}: {_om_e}")
                        except Exception:
                            pass
                    # Get news headlines — multi-source for authenticity
                    news_str = ""
                    try:
                        from src.data.news.scraper import scrape_all_sources
                        articles = scrape_all_sources(sources=["sina", "cls"], max_per_source=8)
                        # Filter out stale/promo content and require freshness
                        filtered = [a for a in articles if a.get("title","") and
                            len(a.get("title","")) > 15 and
                            not any(w in a.get("title","") for w in
                                ("点击", "Choice", "妙想", "广告", "推广", "关于我们"))]
                        # Add source attribution
                        news_items = []
                        for a in filtered[:8]:
                            src_tag = {"sina": "新浪", "cls": "财联社", "eastmoney": "东财"}.get(
                                a.get("source", ""), a.get("source", ""))
                            news_items.append(f"[{src_tag}]{a.get('title','')[:80]}")
                        news_str = "; ".join(news_items)
                    except: pass
                    try:
                        from src.agent.llm_router import route_model
                        llm = LLMClient(provider=route_model("briefing"), task="briefing")
                        gen = BriefingGenerator(llm_client=llm)
                        brief = gen.generate_morning_briefing(news_str, idx_str)
                        gen.save_briefing(brief, today, "morning")
                        print(f"  [Scheduler] Morning briefing: {len(brief)} chars")
                        _produced += len(brief)   # A16 产出声明
                        # 晨报推飞书(09-10 接线): 此前晨报只 save 到 dashboard 从不推飞书, 盘前飞书仅「执行轨打新」一条。
                        # 与 orchestrator 盘后「每日简报」对称, 飞书每天盘前多收一条「盘前简报」。
                        try:
                            from src.utils.notify import get_notifier
                            ok = get_notifier().send(f"盘前简报 {today}", brief)
                            print(f"  [Scheduler] 晨报推送: {'成功' if ok else '失败(无通道或飞书 code!=0)'}")
                        except Exception as e_push:
                            print(f"  [Scheduler] 晨报推送异常: {e_push}")
                        # Inject risk level into daemon
                        risk = "high" if "风险" in idx_str or "跌" in idx_str[:10] else ("low" if "涨" in idx_str[:10] else "normal")
                        if _daemon_instance: _daemon_instance.set_risk_level(risk)
                    except Exception as e:
                        print(f"  [Scheduler] Morning briefing failed: {e}")

                    # === 执行轨打新(盘前): 申购截止 15:00, 必须在盘前出指令(09-06 G1 修复) ===
                    # 打新只需今日 IPO 列表 + 账户市值额度(均盘前可得), 不需收盘数据。
                    # 幂等(exec_events), 重复调用安全。
                    try:
                        from src.agent.execution_pipeline import (
                            run_premarket, render_premarket_instructions)
                        pre = run_premarket(today)
                        pre_instr = render_premarket_instructions(pre, today)
                        print(f"  [Scheduler] 执行轨打新: {len(pre.get('recorded', []))} 只")
                        _produced += len(pre.get("recorded", []))   # A16 产出声明
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("执行轨盘前打新", pre_instr)
                        except Exception:
                            pass
                    except Exception as e_ipo:
                        print(f"  [Scheduler] 执行轨打新失败: {e_ipo}")

                    # A16 产出声明: 晨报字符数 + 盘前打新指令条数。
                    # ⚠ 两个 try 各自吞异常(晨报少一行宏观仍可用) ⇒ 被吞的失败**只**表现
                    #   为计数为 0 ⇒ status="empty", **不再**是 ok。
                    return {"produced": _produced,
                            "target": "晨报字符数+盘前打新指令数"}

                elif event_name == "auction_collect":
                    # ── 集合竞价快照每日采集 → 观察层累积 (forward-only, API 无历史) ──
                    # 9:25 竞价撮合后(9:30 触发)采 final 快照落 observation_auction 表,
                    # (date,thscode) 主键幂等。~55-70 批×100只 ≈ 40-60s 轻量, 走进程内。
                    # 失败上抛→scheduler 记 failed(诚实), 批内失败已在 collector 跳过不阻断。
                    try:
                        from src.agent.auction_collector import collect
                        res = collect(str(today))
                        print(f"  [Scheduler] 集合竞价采集: 宇宙={res['universe']} "
                              f"批={res['batches']} 取回={res['fetched']} 落库={res['inserted']}")
                    except Exception as e:
                        print(f"  [Scheduler] 集合竞价采集失败: {e}")
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("集合竞价采集失败", str(e)[:300])
                        except Exception:
                            pass
                        raise
                    # A16 产出声明: 集合竞价快照的落库行数。
                    # ⚠ 异常已在上面 raise ⇒ 能走到这里 `res` 一定是 dict; 用 `.get` 是为了
                    #   采集器日后改返回键时退化成 0(⇒ empty), 而不是 KeyError 假 failed。
                    # ⚠⚠ **故意不**在下面的字符串里写那张表的**字面表名**:
                    #   本文件是 `freshness_sentinel.find_producers` 的**接线扫描源**
                    #   (规则① 「表名**出现**即算证据」, 只剔注释不剔字符串), 而该表在
                    #   扫描器的**已知假阴性清单** `PRODUCER_SCAN_FALSE_NEGATIVE` 里。
                    #   ⇒ 在**字符串**里提一次, 就会把它从「假阴性」变成「命中」,
                    #     从而打红 `tests/test_no_producer_guard.py` 的**闭合式断言**
                    #     (09-23 实测踩到: observation_auction / observation_factor_pnl 两张)。
                    #   表名见 `src/agent/auction_collector.py` 的 `TABLE`。
                    return {"produced": int(res.get("inserted", 0)),
                            "target": "集合竞价快照落库行数"}

                elif event_name == "zzshare_semantic":
                    # ── zzshare 语义数据每日采集 → 观察层累积 (record-only, 供 LLM 研究员参考) ──
                    # 盘后 18:30 采: 涨停原因/板块爆点/AI报告/热搜/板块排行, 落 observation_* 表,
                    # 主键幂等。轻量(~20 次 HTTP), 进程内跑。
                    # ⭐ 2026-10-09 改为**缺口扫描自愈**: `catchup()` = ①采今天 + ②补历史断层。
                    #   ⚠ 改前只采「今天」—— 观察层是 record-only(不可重算), 漏一天那天就
                    #     永远造不回来。现按本仓自己的判据「失败能不能自己回来」= 能。
                    #   ⚠ 本事件**仍 raise**: `catchup` 内部「失败即停、下轮幂等续」⇒ 上抛只是
                    #     让 scheduler 记 failed(诚实), ⛔ 不再是因为「不可恢复」。
                    try:
                        from src.agent.zzshare_semantic_collector import catchup as _zz_catchup
                        _zz = _zz_catchup()
                        print(f"  [Scheduler] zzshare语义采集(缺口扫描): 本批写入 {_zz} 行")
                        # 情绪温度观察层落库(数值化 0-100: 涨停/晋级/赚钱效应/最高连板)。
                        # record-only, 幂等, 不碰执行账本。与 zzshare 同属 18:30 盘后观察层。
                        from src.analysis.short_term_sentiment import (
                            record_sentiment_observation,
                            record_seal_quality_observation,
                            record_daban_opportunity_observation,
                        )
                        _st = record_sentiment_observation()
                        _sq = record_seal_quality_observation()
                        _do = record_daban_opportunity_observation()
                        print(f"  [Scheduler] 情绪温度落库: {'ok' if _st else 'skip'}, "
                              f"封板质量落库: {'ok' if _sq else 'skip'}, "
                              f"打板机会落库: {'ok' if _do else 'skip'}")
                    except Exception as e:
                        print(f"  [Scheduler] zzshare语义采集失败: {e}")
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("zzshare语义采集失败", str(e)[:300])
                        except Exception:
                            pass
                        raise
                    # A16 产出声明: observation_* 各表写入行数合计(本批含缺口补齐)。
                    return {"produced": int(_zz or 0),
                            "target": "observation_* 语义表落库行数合计"}

                elif event_name == "limit_board":
                    # ── ApocData 连板天梯(/limit-step) → limit_board_ladder(每日快照) ──
                    # 1 次配额/日; 轻量(1 HTTP + 1 落库, 实测秒级) ⇒ **进程内跑**, 不开子进程。
                    # ⭐ 2026-10-09 改为**缺口扫描自愈**(`catchup`): 扫 index_daily 真实交易日
                    #   减去本表已采日期, **逐日补齐** ⇒ 漏一天不再永久丢失。
                    #   ⚠ 改前只有「拉最新一天」一条路(判词原文:「没有任何机制会**自动**补
                    #     ⇒ 不可自愈 ⇒ 必须 fail-loud」)—— 那句话**现在不成立了**, 故一并改。
                    #   ⛔ 仍 raise: 但**理由变了** —— 不再是「不可恢复所以必须喊」, 而是
                    #     `catchup` 内部「失败即停、下轮幂等续」⇒ 上抛只是让 scheduler
                    #     记 failed(诚实)。⚠ 这是**有意保留**, 别照旧注释以为它还不可自愈。
                    #   ⚠ 与 mairui_ztgc 的 soft 仍**不同**(一个是进程内轻量、一个是子进程重活),
                    #     但**判据相同**且现在**两者都满足**: 「失败能不能自己回来」= 能。
                    try:
                        from src.data.market.limit_board_ladder import catchup as _catchup_ladder
                        _n = _catchup_ladder()
                        print(f"  [Scheduler] 连板天梯(缺口扫描): 本批写入 {_n} 行")
                    except Exception as e:
                        print(f"  [Scheduler] 连板天梯失败: {e}")
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("连板天梯采集失败", str(e)[:300])
                        except Exception:
                            pass
                        raise
                    # A16 产出声明: limit_board_ladder 本批落库行数(含缺口补齐)。
                    return {"produced": int(_n or 0),
                            "target": "limit_board_ladder 落库行数"}

                elif event_name == "announcements":
                    # ── ApocData 公告**原料**采集 → apocdata_announcements ──
                    # 逐股(1 股 1 次, 实测 /announcements 无全市场模式); 池子 = 当日
                    # pre_gate_signals ∪ limitup_pool_daily; 模块内硬上限 150 并**响亮报数**。
                    # 进程内跑(86 只 ≈ 2min; 非重活, 不必开子进程)。
                    # 失败**上抛**: 无参数默认模式只覆盖「当天」的池子, 而池子是**按日的**
                    #   ⇒ 今天没采到, 明天跑的是明天的池子 ⇒ **那天不会自动回来**
                    #   ⇒ 不可自愈 ⇒ 必须 fail-loud(判据同 zzshare_semantic / limit_board)。
                    #   ⚠ 与 mairui_ztgc 的 soft 有意不同: 那个扫 index_daily 全区间 ⇒ 可自愈。
                    # ⚠ 三段是**一条管线**，顺序必需；**逐段打印**，失败时能分辨断在哪一段：
                    #   ① collect()        —— ApocData 元数据（逐股，走 200/日 配额）
                    #   ② fetch_contents() —— 巨潮 PDF 自取 + pdftotext（**不耗 ApocData 配额**）
                    #   ③ parse_pending()  —— DeepSeek 语义解析（摘要/重要性/情感）
                    # ②③ 都是「有就做、没有就跳过」，且各自幂等（content/summary 为空才做）。
                    try:
                        from src.data.market.announcements_apocdata import (
                            collect as _collect_ann, fetch_contents as _fetch_ann)
                        _n = _collect_ann()
                        print(f"  [Scheduler] 公告①元数据: 写入 {_n} 行")
                        _c = _fetch_ann()
                        print(f"  [Scheduler] 公告②正文: 取到 {_c} 篇")
                        from src.agent.announcement_parser import parse_pending as _parse_ann
                        _p = _parse_ann()
                        print(f"  [Scheduler] 公告③解析: 解析 {_p} 篇")
                    except Exception as e:
                        print(f"  [Scheduler] 公告管线失败: {type(e).__name__}: {e}")
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("公告原料采集失败", str(e)[:300])
                        except Exception:
                            pass
                        raise
                    # A16 产出声明: ①元数据落库行数才是「今天采到几家公告」。
                    # ⚠ ②正文/③解析是「有就做」的派生步(去重/已解析直接跳过) ⇒ 0 篇
                    #   **不代表失败**, 计进去会产生系统性假 empty ⇒ 不计入。
                    return {"produced": int(_n or 0),
                            "target": "apocdata_announcements 元数据行数",
                            "note": "②正文/③解析为派生步(0 篇可合法), 见各自 print"}

                elif event_name == "mairui_ztgc":
                    # ── mairui 历史涨停池(T+1 定稿) → limitup_pool_mairui(封单资金 zj) ──
                    # 设计文档 docs/mairui-scheduling-plan.md「方案 A」的落地; 判据与取舍见
                    # docs/evidence-20260919-mairui-liveness.md ①。要点:
                    #   · subprocess 隔离(同 factor_pnl/qfq_daily 范式): 400 日缺口回补可能跑
                    #     7-10min, 进程内跑会占住 handler 线程。
                    #   · **用无参数默认模式, 不用方案 A 里的 `--days 3`**: 默认模式扫描
                    #     index_daily 全区间 + done 集合过滤 ⇒ 断层自愈; `--days 3` 只覆盖
                    #     6 个自然日, 补不了 >3 交易日的断层(正是 348 天那种情形)。
                    #     稳态两者都是 1 请求/交易日, 故默认模式严格更优。
                    #   · **不 raise**: 观察层(record-only)数据, 失败只记日志+通知。
                    #     ⚠ **这不是与 zzshare_semantic 的「失败上抛」不一致, 别来「修」它**
                    #     (2026-09-20 team-lead 裁决)。判据是**失败能不能自己回来**, 不是「哪个 handler」:
                    #       · zzshare_semantic 的 record_* 写的是**某一天的观察行** —— 那天一过,
                    #         这一天的观察**永远造不回来** ⇒ 不可恢复 ⇒ 必须 fail-loud。
                    #       · 本事件用**无参数默认模式**(见上一条)扫描 index_daily 全区间 +
                    #         done 集合过滤 ⇒ 本次落下的断层**下次跑会自动补齐** ⇒ 可自愈
                    #         ⇒ soft 是可辩护的。
                    #     ⇒ 若把它改成 raise, 只是把「可自愈的延迟」变成「不可恢复的告警」,
                    #       反而更坏。故此处显式写出**理由**而非只留结论 —— 只留结论的
                    #       「不一致」会被下一个人当成 bug 修掉, 而那恰恰会把可自愈变成不可恢复。
                    #   · 采集器自带 30min 时间锁 + 500/天 配额账本, 并发/超额时自行跳过。
                    # ⚠ 机制(子进程/日志/rc 记账/soft)已抽到模块级 `_run_mairui_pool_event`
                    #   —— 三个 mairui 池事件共用; 上面那几条是**本事件特有**的理由, 留着。
                    return _run_mairui_pool_event(
                        "src.data.market.limitup_pool_mairui", "mairui涨停池",
                        "limitup_pool_mairui", "mairui_ztgc.log", [[]])

                elif event_name in ("mairui_dtgc", "mairui_zbgc"):
                    # ── mairui 历史**跌停池/炸板池**(T+1 定稿) → limitup_pool_dtgc / _zbgc ──
                    # 2026-10-09 接入调度(用户逐字授权「把 limitup_pool_dtgc / limitup_pool_zbgc
                    #   挂进 src/agent/scheduler.py 的 SCHEDULE」); 接线前两张表的采集器 docstring
                    #   写着「⛔ 本次**未接线** scheduler.py / web_server.py（**Lead 复核后再挂**）」。
                    # 机制与 mairui_ztgc **同形**(soft + 子进程 + rc 记账) ⇒ 见 `_run_mairui_pool_event`;
                    #   本事件**特有**的一点是**两步**(理由见 scheduler.py SCHEDULE 里该条的注释):
                    #   ① `--days 30` —— `plan()` 的批次是**按日期升序取前 N**, 而两表建表时
                    #      实测**未采 1600(dtgc) / 1594(zbgc) 个交易日** > 单批上限 400
                    #      ⇒ 只跑默认模式的话**要 4 天才排到「最近」**, 那几天表尾不动
                    #      ⇒ 哨兵(容差 1)会连续 FAIL。
                    #   ② 无参数默认模式 —— 从最早(2020-01-01)起排干历史断层(幂等可续)。
                    #   ⚠ 两步都发请求 ⇒ 都在同一个 mairui 当日配额窗口里, 由采集器自己的
                    #     `_LOCK_RESOURCE="mairui_quota"` 窗口锁串行; 故本事件的时刻必须与
                    #     mairui_ztgc(18:40) 以及彼此**隔开**(撞锁 = 后来者跳过并 rc=0)。
                    # ⚠ 表名/模块名**写字面量**(⛔ 不拆 event_name 拼): 本文件是
                    #   `freshness_sentinel.find_producers` 的**接线扫描源**(规则①「表名出现
                    #   即算证据」)⇒ 这两个字面量就是它们「有生产者」的证据; 拼出来的字符串
                    #   虽然也含同名子串, 但漏写一位就变成**静默零命中**(=假阴性)。
                    _POOL = {
                        "mairui_dtgc": ("src.data.market.limitup_pool_dtgc",
                                        "limitup_pool_dtgc", "mairui跌停池"),
                        "mairui_zbgc": ("src.data.market.limitup_pool_zbgc",
                                        "limitup_pool_zbgc", "mairui炸板池"),
                    }[event_name]
                    return _run_mairui_pool_event(
                        _POOL[0], _POOL[2], _POOL[1], f"{event_name}.log",
                        [["--days", "30"], []])

                elif event_name == "panda_credit":
                    # ── PandaAI 每日算力巡检（账本 A74；2026-09-27 从 session cron 改挂日任务）──
                    # ⚠ 为什么改挂: 原驱动是一条 recurring session cron, 7 天后自动过期
                    #   (≈2026-10-01) ⇒ 到期即【静默断】。与 zzshare_semantic 同型
                    #   (scheduler.py 的 SCHEDULE 里那条注释: "唯一驱动是随会话死掉的 session cron")。
                    # ⚠ 只巡检, ⛔ 不带 --spend —— 花钱政策需用户点名, 脚本自身也只到「计划」为止。
                    #   本分支因此**不产生任何外部副作用**(只读余额/队列 + 追加本地日志)。
                    import subprocess
                    py = (sys.executable if "Python311" in sys.executable
                          else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
                    _plog = Path(__file__).parent.parent / "logs" / "panda_credit_daily.log"
                    # ⚠ 产出信号 = **脚本自己那本日志的【字节增量】**（脚本在 main() 末尾
                    #   追加一行 JSON）⇒ 进程内**数得到** ⇒ 不用 no-count。
                    #   A16 逐字: 「图省事塞 no-count 正是本项要消灭的东西」。
                    _psize0 = _plog.stat().st_size if _plog.exists() else 0
                    _prc = None
                    print("  [Scheduler] PandaAI 算力巡检(只读; ⛔ 不花算力)")
                    try:
                        _r = subprocess.run(
                            [py, "-X", "utf8", str(Path(__file__).parent.parent
                                                   / "scripts" / "panda_credit_daily.py"), "--json"],
                            cwd=str(Path(__file__).parent.parent),
                            capture_output=True, text=True, timeout=120)
                        _prc = _r.returncode
                        _tail = (_r.stdout or "").strip().splitlines()
                        print(f"  [Scheduler] PandaAI 巡检 rc={_prc} {(_tail[-1] if _tail else '')[:300]}")
                    except subprocess.TimeoutExpired:
                        _prc = -1
                        print("  [Scheduler] PandaAI 巡检超时(120s)")
                    except Exception as e:
                        _prc = -2
                        print(f"  [Scheduler] PandaAI 巡检失败(观察层,不阻断): {e}")
                    _psize1 = _plog.stat().st_size if _plog.exists() else 0
                    _pgrew = 1 if _psize1 > _psize0 else 0
                    return {
                        "produced": _pgrew if _prc == 0 else 0,
                        "target": "logs/panda_credit_daily.log 追加行数",
                        "note": (f"只读巡检(⛔ 未花算力), 子进程 rc={_prc}; "
                                 f"字节 {_psize0}->{_psize1}; "
                                 "produced=0 有两种: ①脚本读不到余额(它自己 return 2) "
                                 "②日志写失败(它内部 except OSError, 只打印 warn) —— "
                                 "⛔ 都**不是**'今天没有算力到期'"),
                    }

                elif event_name == "summary_consistency":
                    # ── 因子总结一致性检查（账本 `10`；2026-10-06 接入调度器）──
                    # ⚠ **只读**：子进程跑 `scripts/check_summary_consistency.py`（4 条算术
                    #   不变量：代码侧因子清单 ↔ DB `factor_registry` **双向**加总），⛔ 不写库。
                    # ⚠【为什么用子进程而不是进程内 import】：本服务是**长驻**进程，而
                    #   `check_summary_consistency.py` / `factor_library` / `factor_registry`
                    #   都是**磁盘上的**文件 —— 进程内 import 过一次就住在 `sys.modules`，
                    #   之后磁盘上改了**它看不见** ⇒ 检查会对**旧代码**通过（正是本条要防的漂移）。
                    #   ⭐ 子进程每轮从磁盘重起 ⇒ 量到的就是**当下那份**。
                    #   同族教训 [[work-style-edited-is-not-loaded]]：改了文件 ≠ 跑着的那份变了。
                    import subprocess
                    py = (sys.executable if "Python311" in sys.executable
                          else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
                    _scpy = Path(__file__).parent.parent / "scripts" / "check_summary_consistency.py"
                    _sclog = Path(__file__).parent.parent / "logs" / "summary_consistency.log"
                    print("  [Scheduler] 因子总结一致性检查(只读; 代码清单 ↔ factor_registry)")
                    _sc_rc = None
                    _sc_out = ""
                    try:
                        _r = subprocess.run(
                            [py, "-X", "utf8", str(_scpy)],
                            cwd=str(Path(__file__).parent.parent),
                            capture_output=True, text=True, timeout=180)
                        _sc_rc = _r.returncode
                        _sc_out = ((_r.stdout or "") + (_r.stderr or "")).strip()
                    except subprocess.TimeoutExpired:
                        _sc_rc = -1
                        _sc_out = "⛔ 子进程超时(180s) —— 本轮【没有结论】"
                    except Exception as e:
                        _sc_rc = -2
                        _sc_out = f"⛔ 子进程起不来({type(e).__name__}: {e}) —— 本轮【没有结论】"
                    # ⭐ 先落证据、再判 rc —— 失败时证据也必须已经在盘上
                    #   （否则「一致性检查失败了」这句话在日志里查无实据）。
                    try:
                        _sclog.parent.mkdir(parents=True, exist_ok=True)
                        with open(_sclog, "a", encoding="utf-8", errors="replace") as _f:
                            _f.write(f"\n===== {datetime.now().isoformat()} "
                                     f"scheduler summary_consistency rc={_sc_rc} =====\n")
                            _f.write(_sc_out + "\n")
                    except OSError as _e:
                        print(f"  [Scheduler] ⚠ 一致性检查日志写失败({_e}) —— 结论仍在状态里")
                    _sctail = _sc_out.splitlines()[-1] if _sc_out else ""
                    print(f"  [Scheduler] 一致性检查 rc={_sc_rc} {_sctail[:200]}")
                    # ⚠⚠ rc != 0 ⇒ **raise**（⇒ `failed`：扣健康分 + 告警）。
                    #   判据**逐字取自本文件 `mairui_ztgc` 分支那段已裁注释**：
                    #   「判据是**失败能不能自己回来**, 不是「哪个 handler」」——
                    #     · 漂移**不会自己消失**：没有任何东西会去补登记表（账本 `10` 实测它
                    #       「持续了若干天」）⇒ **不可自愈** ⇒ 与 `zzshare_semantic` 同类
                    #       （那天一过就永远造不回来）⇒ **必须 fail-loud** ✓
                    #   ⛔ 也**不能**声明 `produced=0`：那判 `empty`，而 `empty` **不告警** ——
                    #      那正是「把真矛盾静默成 0 产出」⇒ 与 A16 要消灭的形状同族。
                    #   ⛔ 更不能「append 一行日志然后 produced=1」：把「我写了一条审计」与
                    #      「检查通过」混同 ⇒ PASS/FAIL 都判 ok ⇒ 自欺
                    #      （外部顾问 2026-10-06 亦明确不同意这个写法）。
                    if _sc_rc != 0:
                        raise RuntimeError(
                            f"factor summary inconsistency (rc={_sc_rc}); "
                            f"见 logs/summary_consistency.log; 末行: {_sctail[:300]}")
                    # rc == 0 ⇒ 通过。⚠ 显式声明 no-count + 写明证据路径（no-count 的硬要求）。
                    #   ⛔ 不能用 `produced=N`：本事件**不落任何库表**，任何整数都是在
                    #   谎称「落库行数」（同 `mairui_ztgc` 成功分支的取舍）。
                    return {
                        "produced": OUTCOME_NO_COUNT,
                        "target": "只读一致性检查(⛔ 未写任何库)",
                        "note": ("rc=0 四组加总自洽; 证据 logs/summary_consistency.log; "
                                 "重跑判据 python scripts/check_summary_consistency.py ⇒ rc=0"),
                    }

                elif event_name == "factor_generation":
                    # ── 因子生成闭环(立项B P1)；2026-10-08 用户裁决 `MC-3`=**排期** ──
                    # 授权：`docs/anchor/MECH-FROZEN.md` **第六次解冻**。设计见
                    # `docs/factor-generation-loop-design.md`，跑的是 `scripts/run_factor_generation.py`。
                    # ⚠【产出面】**只写仓内** `generated_factors/`（审计 jsonl + rejected/ + survived/）。
                    #   ⛔ 不写任何生产库、⛔ 不自动接线 `factor_hypotheses`/执行账本 ——
                    #   设计 §4.8 逐字「**不自动 promote，不自动接线**」（survive 要人审）。
                    # ⚠【为什么子进程】：① 重活（全市场 df 载入 + parquet + 每条候选一次沙箱
                    #   子进程 + 回测）不进长驻服务的内存；② 与 `summary_consistency` 同一理由 ——
                    #   长驻进程 import 过就住在 `sys.modules`，磁盘上改了它**看不见**
                    #   （[[work-style-edited-is-not-loaded]]）⇒ 子进程每轮从磁盘重起，
                    #   量到的就是**当下那份** ✓
                    import subprocess
                    py = (sys.executable if "Python311" in sys.executable
                          else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
                    _fg_root = Path(__file__).parent.parent
                    # ⚠⭐【产出数怎么数 —— 数**那个文件的行数增量**，⛔ 不数进程内的 return 值】：
                    #   `generate()` 返回的 records **含 `skipped_completed`**（幂等续跑跳过的那批），
                    #   而那种记录**不落审计**（`generate` 的 ① 分支只 append 到 records、
                    #   **不调** `_audit`）⇒ 拿 records 当产出行数会**虚报**。
                    #   ⭐ 审计 jsonl 才是「真跑完了几条候选」的唯一落盘事实。
                    # ⚠ 且路径必须**传给子进程的是同一个绝对路径**（见 `--out-dir`）——
                    #   否则「我量的那份」与「它写的那份」是两份（[[work-style-roundtrip-...]]同族：
                    #   别用两处各自计算去【预测】它们相等）。
                    _fg_out = _fg_root / "generated_factors"
                    _fg_audit = _fg_out / "generation_audit.jsonl"

                    def _audit_lines() -> int:
                        try:
                            with open(_fg_audit, encoding="utf-8", errors="replace") as _f:
                                return sum(1 for _ in _f)
                        except OSError:
                            return 0

                    _fg_before = _audit_lines()
                    print(f"  [Scheduler] 因子生成闭环: 子进程 run_factor_generation "
                          f"--count 5（审计行数基线 {_fg_before}）", flush=True)
                    try:
                        # RSS ceiling: the whole-market backtest has tried to
                        # allocate 4.4-4.9 GiB on this 8 GB laptop; cap the
                        # child tree instead of letting the OS kill the box.
                        # R0b F1（裁决：不修，降级声明）：生成闭环的面板没有列裁剪/采样版
                        # （生成因子是任意代码，可能读任意原始列）⇒ 本机 16GB、常态
                        # available 不足 ⇒ cap 12000 + floor 13000 会让它**有意** defer。
                        # `scripts.run_budgeted` 把 rc 76/77/80 映射为 exit 0 + `DEFERRED ...`
                        # ⇒ scheduler 不会把「有意的 defer」记成 failed/告警。
                        # ⛔ 不声称已修复；直到有窗口化/采样版生成面板。
                        _fg_budget = [py, "-X", "utf8", "-m",
                                      "scripts.run_budgeted",
                                      "--cap-mb", "12000",
                                      "--min-free-mb", "13000", "--"]
                        _fr = subprocess.run(
                            _fg_budget + [
                                py, "-X", "utf8", "-m",
                                "scripts.run_factor_generation",
                                "--count", "5", "--out-dir", str(_fg_out)],
                            cwd=str(_fg_root),
                            capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=2700,   # 45min（设计基线 ~1-2min/批，留足一次性载入代价）
                        )
                    except subprocess.TimeoutExpired:
                        print("  [Scheduler] 因子生成闭环超时(45min) — 子进程已终止", flush=True)
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("因子生成闭环超时", "45min 未完成, 子进程已终止")
                        except Exception:
                            pass
                        raise   # 上抛 ⇒ scheduler 记 failed
                    _fg_out_txt = ((_fr.stdout or "") + (_fr.stderr or "")).strip()
                    _fg_tail = _fg_out_txt.splitlines()[-1] if _fg_out_txt else ""
                    # ⭐ 先落证据、再判 rc —— 失败时证据也必须已在盘上（同 summary_consistency）
                    try:
                        _fgl = _fg_root / "logs" / "factor_generation.log"
                        _fgl.parent.mkdir(parents=True, exist_ok=True)
                        with open(_fgl, "a", encoding="utf-8", errors="replace") as _f:
                            _f.write(f"\n===== {datetime.now().isoformat()} "
                                     f"scheduler factor_generation rc={_fr.returncode} =====\n")
                            _f.write(_fg_out_txt + "\n")
                    except OSError as _e:
                        print(f"  [Scheduler] ⚠ 因子生成日志写失败({_e}) —— 结论仍在状态里")
                    if _fr.returncode != 0:
                        # ⚠ rc != 0 ⇒ raise（⇒ failed：扣健康分 + 告警）。
                        #   判据同 `mairui_ztgc`/`summary_consistency` 那段已裁注释：
                        #   **「失败能不能自己回来」** —— 生成管线炸了**不会自己好**
                        #   （它不在任何重试路径上）⇒ 必须 fail-loud，⛔ 不许声明
                        #   `produced=0`（那判 `empty`，而 `empty` **不告警** ⇒ 把真故障静默成 0 产出）。
                        raise RuntimeError(
                            f"factor generation failed (rc={_fr.returncode}); "
                            f"见 logs/factor_generation.log; 末行: {_fg_tail[:300]}")
                    _fg_after = _audit_lines()
                    _fg_n = max(0, _fg_after - _fg_before)
                    print(f"  [Scheduler] 因子生成闭环完成: 新增审计 {_fg_n} 条"
                          f"（{_fg_before}→{_fg_after}）{_fg_tail[:160]}", flush=True)
                    # A16 产出声明：`produced` = **审计 jsonl 的行数增量**（= 真跑完几条候选）。
                    # ⚠ 0 是**合法**结果（LLM 本轮没给出可用假设）⇒ 判 `empty`（可见但**不告警**），
                    #   ⛔ 不强行凑一个非零数（那才是自欺）。
                    return {"produced": _fg_n,
                            "target": "generated_factors/generation_audit.jsonl",
                            "note": f"审计行 {_fg_before}→{_fg_after}; 证据 logs/factor_generation.log; "
                                    f"重跑判据 wc -l generated_factors/generation_audit.jsonl"}

                elif event_name == "factor_researcher_propose":
                    # ── 因子研究员闭环(提案→作弊审计→回测→落库)；⭐ 2026-10-14 用户批准
                    #    「把 factor_researcher.run() 接入排期」。授权面 = 用户逐字要求本身。
                    # ⚠【与 factor_generation 是**两套子系统**】：后者只写仓内 `generated_factors/`；
                    #   本事件跑 `src.agent.factor_researcher --propose N`，**写生产库 `factor_hypotheses`**
                    #   并喂 MC-1 消费者（`docs/reverse-candidates.jsonl`，仅 reversed_significant 落）。
                    # ⚠【它解除的是 Q2「反向计价」对象的休眠】：`run()` 是 `_backtest_one`→`_verdict`→
                    #   `direction_signal` 的唯一通路，此前**不在任何自动路径** ⇒ 库里 verdict 全不带
                    #   direction_signal ⇒ MC-1 消费者恒无输入（对象已造、线已接、【入口饿着】）。
                    # ⚠【为什么子进程】：同 factor_generation —— 重活不进长驻服务内存；
                    #   且长驻进程 import 过就住 `sys.modules`，磁盘改了看不见 ⇒ 每轮从磁盘重起。
                    import subprocess
                    _py = (sys.executable if "Python311" in sys.executable
                           else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
                    _frr_root = Path(__file__).parent.parent
                    _frr_n = 3
                    print(f"  [Scheduler] 因子研究员闭环: 子进程 factor_researcher "
                          f"--propose {_frr_n}", flush=True)
                    try:
                        # R0b F2: 列裁剪 + 1/5 日筛查 + close_nom 契约。实测 fundamental
                        # 家族的裁剪回测树峰值 4163MB（prove_researcher_backtest,
                        # debt_to_asset）⇒ cap 4500（不是 4000）；地板 5000MB。
                        # `scripts.run_budgeted` 把 rc 76/77/80（free-memory 不足 /
                        # 无 psutil / 研究环境不满足）映射为 exit 0 + `DEFERRED ...`
                        # ⇒ 本机常态 available < 5000 时是**有意的 defer**，不是 failed。
                        _frr_budget = [_py, "-X", "utf8", "-m",
                                       "scripts.run_budgeted",
                                       "--cap-mb", "4500",
                                       "--min-free-mb", "5000", "--"]
                        _frr = subprocess.run(
                            _frr_budget + [
                                _py, "-X", "utf8", "-m",
                                "src.agent.factor_researcher",
                                "--propose", str(_frr_n)],
                            cwd=str(_frr_root),
                            capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=2400,   # 40min（全市场 df 载入 + 3 条提案/回测，留足余量）
                        )
                    except subprocess.TimeoutExpired:
                        print("  [Scheduler] 因子研究员闭环超时(40min) — 子进程已终止", flush=True)
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("因子研究员闭环超时", "40min 未完成, 子进程已终止")
                        except Exception:
                            pass
                        raise   # 上抛 ⇒ scheduler 记 failed
                    _frr_txt = ((_frr.stdout or "") + (_frr.stderr or "")).strip()
                    _frr_tail = _frr_txt.splitlines()[-1] if _frr_txt else ""
                    # ⭐ 先落证据、再判 rc —— 失败时证据也必须已在盘上（同 factor_generation）
                    try:
                        _frrl = _frr_root / "logs" / "factor_researcher.log"
                        _frrl.parent.mkdir(parents=True, exist_ok=True)
                        with open(_frrl, "a", encoding="utf-8", errors="replace") as _f:
                            _f.write(f"\n===== {datetime.now().isoformat()} "
                                     f"scheduler factor_researcher_propose rc={_frr.returncode} =====\n")
                            _f.write(_frr_txt + "\n")
                    except OSError as _e:
                        print(f"  [Scheduler] ⚠ 因子研究员日志写失败({_e}) —— 结论仍在状态里")
                    if _frr.returncode != 0:
                        # rc != 0 ⇒ raise（⇒ failed：扣健康分 + 告警）。判据同 factor_generation：
                        # 「失败能不能自己回来」—— 研究员炸了不会自己好（不在任何重试路径上）⇒ fail-loud。
                        raise RuntimeError(
                            f"factor researcher failed (rc={_frr.returncode}); "
                            f"见 logs/factor_researcher.log; 末行: {_frr_tail[:300]}")
                    # A16 产出声明：`produced` = 子进程逐行打印的**落库行**（`  [<id>] ...`，
                    #   每条落库打一行，与 stdout 逐字节对应；⛔ 不数进程内 return 值）。
                    #   ⚠ 0 合法（LLM 本轮没给出可用假设 / 全被作弊闸拦）⇒ 判 empty（可见不告警）。
                    import re as _re
                    _frr_landed = sum(1 for _ln in (_frr.stdout or "").splitlines()
                                      if _re.match(r"^\s*\[\d+\]\s", _ln))
                    print(f"  [Scheduler] 因子研究员闭环完成: 落库 {_frr_landed} 行 "
                          f"{_frr_tail[:160]}", flush=True)
                    return {"produced": _frr_landed,
                            "target": "factor_hypotheses 落库行数(+ docs/reverse-candidates.jsonl)",
                            "note": f"证据 logs/factor_researcher.log; "
                                    f"重跑判据 python -m src.agent.factor_researcher --report"}

                elif event_name == "futures_daily":
                    # ── 期货主连日线每日更新 → futures_daily 表 (tqsdk 主连, ~9s 轻量) ──
                    # 期货只进监控层/观察层(au/ag 宏观避险 + IF/IC/IH/IM 期现基差), 不直接交易。
                    # tqsdk 是观察层数据源 → 失败不 raise, 避免每日报 failed。
                    # ⚠ 2026-10-06 订正: 原文写「trial 09-29 到期后 auth 会失败」—— 该前提作废
                    #    (到期后账号落到免费版仍可认证取数, 见 src/data/market/futures_daily.py)。
                    #    「失败不 raise」这条策略**仍然保留** —— 理由换成一个更一般的: 观察层不阻断主链。
                    total = 0   # A16: 异常路径必须让它保持 0(否则 UnboundLocalError 会把
                                #      「观察层失败」变成 failed —— 那是**收紧**了原有策略, 不是本次授权)
                    try:
                        from src.data.market.futures_daily import update
                        res = update()
                        total = sum(res.values())
                        print(f"  [Scheduler] 期货主连日线更新: {total} 条")
                    except Exception as e:
                        print(f"  [Scheduler] 期货主连日线更新失败(观察层,不阻断): {e}")
                    # A16 产出声明: futures_daily 落库行数。
                    return {"produced": int(total),
                            "target": "futures_daily 落库行数",
                            "note": "0 = 当次无新数据 或 上游失败(观察层不阻断)"}

                elif event_name == "itick_daily":
                    # ── itick 全球行情每日增量 → itick_daily 表 (贵金属/美元指数/全球股指) ──
                    # 观察层数据(海外 regime/避险传感器历史序列), 不直接交易。批量 klines 2 次调用
                    # (forex+indices 各一批), 幂等。免费源 5次/分限速, 增量只 2 次调用很轻。
                    total = 0   # A16: 同 futures_daily —— 异常路径保持 0
                    try:
                        from src.data.market.itick_daily import increment
                        res = increment()
                        total = sum(res.values())
                        print(f"  [Scheduler] itick全球行情增量: {total} 条")
                    except Exception as e:
                        print(f"  [Scheduler] itick全球行情增量失败(观察层,不阻断): {e}")
                    # A16 产出声明 —— **这行就是主症状的活样本**。
                    # 09-23 实测: 两批 klines 全 401 → 被 `increment()` 内部
                    # `except: continue` 吞掉 → 返回 {} → total=0 被 print 出来 →
                    # handler 正常 return → 旧代码无条件记 **ok**(状态字段主动误导)。
                    # 现在 total=0 ⇒ status="empty"(非 ok); 异常路径 total 保持 0 ⇒ 同样非 ok。
                    return {"produced": int(total),
                            "target": "itick_daily 落库行数",
                            "note": "增量只取最新≤10 根; 0 = 当次无新数据 或 上游被吞掉的失败"}

                elif event_name == "mid_day":
                    from src.agent.briefing import BriefingGenerator
                    from src.agent.llm_client import LLMClient
                    _produced = 0   # A16 产出声明累计(午报字符数)
                    idx = _bounded_sina_call(
                        lambda: _sina(False, 300).get_index_quotes(["000001", "399001", "399006"]),
                        "web-sched-midday-index")
                    # ── 构建丰富的 market_data: 指数 + 板块 + 融资 + 隔夜外盘 ──
                    parts = []
                    if idx is not None and len(idx) > 0:
                        for _, r in idx.iterrows():
                            parts.append(f"{r['name']}{float(r['price']):.0f}({float(r['change_pct']):+.2f}%)")
                    # 板块领涨领跌
                    try:
                        from src.agent.sina_learner import SinaLearner
                        sl = SinaLearner(cache_enabled=True)
                        movers = sl.learn_market_movers()
                        for ins in movers.get("insights", []):
                            parts.append(ins)
                    except Exception:
                        pass
                    # 融资融券杠杆情绪
                    try:
                        from src.data.margin_fetcher import get_margin_fetcher
                        mc = get_margin_fetcher().get_margin_change(5)
                        parts.append(f"融资余额5日变化{mc:+.2f}%")
                    except Exception:
                        pass
                    # 隔夜外盘
                    try:
                        from src.data.overnight import fetch_overnight_sentiment
                        ov = fetch_overnight_sentiment()
                        parts.append(f"A50期货{ov['a50_change']:+.2f}%")
                    except Exception:
                        pass
                    market_data = "；".join(parts)
                    try:
                        from src.agent.llm_router import route_model
                        llm = LLMClient(provider=route_model("briefing"), task="briefing")
                        gen = BriefingGenerator(llm_client=llm)
                        brief = gen.generate_midday_briefing(market_data)
                        gen.save_briefing(brief, today, "midday")
                        print(f"  [Scheduler] Midday briefing: {len(brief)} chars")
                        _produced += len(brief)   # A16 产出声明
                    except Exception as e:
                        print(f"  [Scheduler] Midday briefing failed: {e}")
                    # A16 产出声明: 午报字符数(生成/落库失败被上面吞掉 ⇒ 0 ⇒ 非 ok)。
                    return {"produced": _produced, "target": "午间简报字符数"}

                elif event_name == "post_market":
                    # 标记盘后流水线已启动: health_monitor 据此在整个流水线期间(即使跑过
                    # 16:00)不把「为盘后 stop 的 daemon」误判为「停止未重启」而重启(09-05 修复)。
                    global _post_market_running, _post_market_running_since
                    _post_market_running = True
                    # ⭐ 2026-09-27（`#150`）：记下**何时**置 True ⇒ 供 `_post_market_active()` 判 TTL
                    _post_market_running_since = datetime.now()
                    # Hold the system awake for the entire post-market pipeline.
                    # Without this, the machine can sleep mid-collection (the
                    # 15:10 keep-awake cutoff ended before the serial full-market
                    # stock_daily fetch finished), truncating the batch.
                    prevent_sleep()
                    # === STOP TRADING DAEMON FIRST (avoid race on portfolios) ===
                    if _daemon_instance is not None:
                        try:
                            _daemon_instance.stop()
                            print("  [Scheduler] Trading daemon stopped for post-market processing")
                        except Exception:
                            pass

                    # === FETCH DAILY MARKET DATA (index + stock daily) ===
                    _mkt_stocks = 0   # A16 产出声明: 当日全市场日线行数(fetch 失败则保持 0)
                    _hp = {}          # A97 甲: 历史污染哨兵结果(fetch 失败则保持空)
                    try:
                        from src.data.pipeline import DailyPipeline
                        with DailyPipeline() as pl:
                            mkt_result = pl.fetch_market_data(today)
                            print(f"  [Scheduler] Market data: indices={mkt_result.get('indices',0)}, stocks_new={mkt_result.get('stocks_master',0)}")
                            _mkt_stocks = int(mkt_result.get("stocks_daily", 0) or 0)
                            # A97 甲：历史污染哨兵的结果**必须被看见**（⛔ 只打日志 = 没接线）
                            _hp = mkt_result.get("history_pollution") or {}
                            print(f"  [Scheduler] History pollution: scanned={_hp.get('scanned')}, "
                                  f"new={_hp.get('new_count', 0)}, total={_hp.get('candidates_total', 0)}")
                        # 推送采集完成
                        try:
                            from src.utils.notify import get_notifier
                            _hp_msg = ""
                            if (_hp or {}).get("new_count"):
                                _hp_msg = (f" | ⚠ 历史污染新增 {_hp['new_count']} 个候选: "
                                           + ", ".join(_hp.get("new", [])[:3]))
                            get_notifier().send(
                                "数据采集完成",
                                f"全市场日线: {mkt_result.get('stocks_daily', 0)} 只 | 指数: {mkt_result.get('indices', 0)} 个"
                                + _hp_msg,
                            )
                        except Exception:
                            pass
                    except Exception as e_dp:
                        print(f"  [Scheduler] Market data fetch failed: {e_dp}")
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("数据采集失败", str(e_dp))
                        except Exception:
                            pass

                    # === 分钟数据覆盖度体检(防全宇宙采集失效, 断层当天暴露) ===
                    try:
                        from src.ml.minute_collector import MinuteBarCollector
                        cov = MinuteBarCollector().validate_minute_coverage(str(today))
                        _health_status["minute_coverage"] = cov
                        if cov["status"] == "DEGRADED":
                            _health_logger.warning("Minute coverage degraded: %s", cov)
                            print(f"  [Scheduler] ⚠️ 分钟覆盖异常: {cov['codes']}只/均{cov['avg_bars_per_code']}bar")
                            try:
                                from src.utils.notify import get_notifier
                                get_notifier().send(
                                    "分钟数据覆盖异常",
                                    f"{cov['day']} 只采 {cov['codes']}只(均{cov['avg_bars_per_code']}bar) — 全宇宙分钟采集可能失效",
                                )
                            except Exception:
                                pass
                        else:
                            print(f"  [Scheduler] 分钟覆盖正常: {cov['codes']}只/均{cov['avg_bars_per_code']}bar")
                    except Exception as e_cov:
                        print(f"  [Scheduler] Minute coverage check failed: {e_cov}")

                    # 公司行动(分红送转)入账 — 除息日现金分红/送股入账, 修复红利股纸面收益低估
                    # (09-05 缺陷#2)。须在 snapshot 之前, 否则当日快照漏记分红现金。
                    # 幂等(corporate_actions 表), 多处调用/重复调用安全。
                    try:
                        from src.simulation.corporate_action import apply_all_active
                        ca = apply_all_active(today, dry_run=False)
                        for r in ca:
                            if r.get("n"):
                                print(f"  [Scheduler] 公司行动 {r['account']}: {r['n']} 笔入账")
                    except Exception as e_ca:
                        print(f"  [Scheduler] 公司行动入账失败: {e_ca}")

                    # === 执行轨每日流水线(打新/红利调仓/逆回购/结算 + 真金指令) ===
                    # 09-05 Phase 2 落地: 执行账本(ExecutionLedger)独立于研究轨的两套
                    # paper 账户, 时间驱动确定性动作, 与上方公司行动(研究轨)不冲突。
                    # 打新/结算/逆回购在账本内幂等(exec_events/exec_dividend_state/
                    # redeemed), 红利调仓仅月末触发; 依赖 scheduler 的「先标记」语义
                    # 保证每日只跑一次(见 scheduler._tick 长注释)。
                    try:
                        from src.agent.execution_pipeline import run_daily
                        exec_report = run_daily(today)
                        print(f"  [Scheduler] 执行轨流水线完成 ({len(exec_report)} chars)")
                        # 真金指令(顶部块)推送, 未来合规通道可复制进券商终端
                        instr = exec_report.split("\n\n", 1)[0] if exec_report else ""
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("执行轨真金指令", instr)
                        except Exception:
                            pass
                    except Exception as e_exec:
                        print(f"  [Scheduler] 执行轨流水线失败: {e_exec}")

                    # 妙想研报预热(后台线程, 不阻塞): 抓持仓研报到缓存, 次日 dashboard 即有数据
                    FinAgentAPI._miaoxiang_prewarm()

                    # Take daily snapshot (with real-time prices)
                    try:
                        from src.simulation.portfolio import PaperPortfolio
                        sc_snap = _sina(False, 300)
                        for pf_name in ["main_paper", "portfolio_2"]:
                            with PaperPortfolio(name=pf_name) as p:
                                # Update positions with real-time prices before snapshot
                                for pos in p.get_active_positions():
                                    try:
                                        q = _bounded_sina_call(
                                            lambda _s=pos.symbol: sc_snap.get_stock_quotes([_s]),
                                            "web-sched-snapshot-quote")
                                        if q is not None and len(q) > 0:
                                            rt = float(q.iloc[0]["price"])
                                            if rt > 0:
                                                pos.current_price = rt
                                                pos.market_value = round(float(pos.total_qty) * rt, 2)
                                    except Exception:
                                        pass
                                p.take_snapshot(today)
                                # T+1 解冻: 收盘后解冻当日买入的股票(每日期仅一次)
                                p.settle_t1(today)
                        print("  [Scheduler] Daily snapshots taken (with live prices)")
                    except Exception as e:
                        print(f"  [Scheduler] Snapshot: {e}")

                    # Full daily pipeline + learning
                    try:
                        from src.agent.orchestrator import AgentOrchestrator
                        agent = AgentOrchestrator()
                        global _orchestrator_instance
                        _orchestrator_instance = agent
                        agent.run_daily_cycle(target_date=today)
                    except Exception as e_rdc:
                        print(f"  [Scheduler] Daily cycle FAILED: {e_rdc}")
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("收盘全流程失败", str(e_rdc))
                        except Exception:
                            pass
                    # Market learning → store to memory
                    try:
                        from src.agent.sina_learner import SinaLearner
                        from src.agent.memory import AgentMemory
                        sl = SinaLearner(cache_enabled=False)
                        report = sl.daily_learning_report()
                        insights = report.get('synthesized_insights', [])
                        if insights:
                            mem = AgentMemory()
                            for ins in insights[:5]:
                                mem.smart_remember(category="market_observation",
                                           content=ins, importance=0.5, date=str(today))
                        print(f"  [Scheduler] Learning: {len(insights)} insights stored")
                    except Exception as e:
                        print(f"  [Scheduler] Learning: {e}")
                    # Compute daily factors from minute data
                    try:
                        from src.ml.minute_collector import MinuteBarCollector
                        mc_factors = MinuteBarCollector()
                        factor_result = mc_factors.compute_daily_factors()
                        if factor_result.get("status") == "computed":
                            print(f"  [Scheduler] Daily factors: {factor_result['symbols']} stocks")
                    except Exception as e_f:
                        print(f"  [Scheduler] Daily factors: {e_f}")

                    # Train model on today's real minute data
                    # 日线模型已下线(2026-09-03 方向预测关闭 AUC 0.496) → 跳过重训,
                    # 否则 train_on_real_data 读 stock_daily_qfq 7450 只卡死 post_market(09-03 15:05→19:22 watchdog 杀)。
                    try:
                        from src.ml.predictor import DAILY_MODEL_ENABLED
                        if DAILY_MODEL_ENABLED:
                            from src.ml.trainer import TrainingDataPipeline
                            pipe = TrainingDataPipeline()
                            result = pipe.train_on_real_data()
                            if result.get("status") == "trained":
                                print(f"  [Scheduler] Real-data model: test_acc={result['test_acc']:.3f} ({result['stocks']} stocks, {result['rows']} rows)")
                            # Online learning: daily micro-batch fine-tune on today's minute data
                            try:
                                from src.ml.minute_collector import MinuteBarCollector
                                collector = MinuteBarCollector()
                                # Get today's minute data for fine-tuning
                                import pandas as pd
                                import sqlite3 as _sql
                                conn = _sql.connect(collector.db_path)
                                today_str = str(today)
                                new_data = pd.read_sql_query(
                                    "SELECT * FROM minute_bars WHERE timestamp LIKE ?",
                                    conn, params=(today_str + "%",))
                                conn.close()
                                if len(new_data) > 500:
                                    ol_result = pipe.online_learning_update(new_data)
                                    if ol_result.get("status") == "fine_tuned":
                                        print(f"  [Scheduler] Online learning: loss {ol_result['loss_start']:.4f}→{ol_result['loss_end']:.4f}")
                            except Exception as e3:
                                print(f"  [Scheduler] Online learning skipped: {e3}")
                        else:
                            print("  [Scheduler] Daily ML model disabled — skip retrain (方向预测关闭 AUC 0.496)")
                    except Exception as e:
                        print(f"  [Scheduler] Real-data training: {e}")

                    # Daily memory consolidation + storage optimization
                    try:
                        from src.agent.memory import AgentMemory
                        mem = AgentMemory()
                        result = mem.consolidate_daily(str(today))
                        if result["merged"] > 0:
                            print(f"  [Scheduler] Memory: {result['merged']}→{result['kept']}")
                        # Weekly storage optimization
                        if today.weekday() == 4:
                            opt = mem.optimize_storage()
                            print(f"  [Scheduler] Storage optimized: cache={opt.get('cache_cleaned',0)} files")
                    except Exception:
                        pass
                    # 阶段1 学习收敛: 语义去重 (T+N 前瞻回填已移至 evening 20:00 — 08-27 教训: 盘后 15:05 跑时 Sina 当日收盘未就绪, 8 条全静默 skipped)
                    try:
                        from src.agent.memory import AgentMemory
                        mem_learn = AgentMemory()
                        cs = mem_learn.consolidate_semantic(window_days=7, threshold=0.80)
                        if cs["deleted"]:
                            print(f"  [Scheduler] 语义去重: 合并 {cs['merged']} 组 (scanned={cs['scanned']})")
                    except Exception as e:
                        print(f"  [Scheduler] 阶段1学习收敛 skipped: {e}")
                    # Web learning from financial sites
                    try:
                        from src.agent.web_learner import WebLearner
                        wl = WebLearner()
                        wl.seed_knowledge_to_memory()
                        wl.learn_from_all_sources()
                    except Exception:
                        pass
                    # P0: Daily concentration risk check
                    try:
                        from src.simulation.dual_portfolio import DualPortfolioManager
                        dpm = DualPortfolioManager()
                        cr = dpm.check_concentration_risk()
                        if cr.get("warning"):
                            print(f"  [Scheduler] ⚠ Sector concentration {cr['max_sector_pct']:.0%} > 40% — forced diversification!")
                        if cr.get("correlated"):
                            print(f"  [Scheduler] ⚠ Account correlation high — small account should diversify")
                    except Exception as e:
                        print(f"  [Scheduler] Concentration check: {e}")

                    # ── RadarEngine: full-market quantitative scan ──────────
                    # Scans 500+ stocks post-market to find oversold + low-crowding
                    # candidates for next-day LLM consideration.
                    radar_watchlist = {"watchlist": [], "summary": ""}
                    try:
                        from src.agent.radar_engine import RadarEngine
                        radar = RadarEngine()
                        # Ensure daily factors are computed first
                        from src.ml.minute_collector import MinuteBarCollector
                        mc = MinuteBarCollector()
                        mc.compute_daily_factors()
                        # Run full scan + generate watchlist
                        radar_watchlist = radar.generate_watchlist(top_n=500, max_watch=15)
                        wl = radar_watchlist.get("watchlist", [])
                        if wl:
                            print(f"  [Scheduler] RadarEngine: {len(wl)} oversold candidates found")
                            for w in wl[:5]:
                                print(f"    {w['symbol']} Z={w['Z']:.2f} 5d={w['ret_5d']:+.1f}% MA={w['ma_alignment']:.0%}")
                            # Store watchlist to AgentMemory for next-day orchestrator
                            try:
                                from src.agent.memory import AgentMemory
                                mem_radar = AgentMemory()
                                mem_radar.smart_remember(
                                    category="market_observation",
                                    content=f"RadarEngine盘后扫描关注列表:\n{radar_watchlist['summary']}",
                                    importance=0.7,
                                    date=str(today),
                                )
                                # Also store individual candidates as trade_decision hints
                                for w in wl[:8]:
                                    mem_radar.smart_remember(
                                        category="trade_decision",
                                        content=f"Radar扫描候选 {w['symbol']}: Z={w['Z']:.2f} {w['reason']}",
                                        importance=0.4,
                                        date=str(today),
                                    )
                            except Exception:
                                pass
                        else:
                            print(f"  [Scheduler] RadarEngine: no oversold candidates found")
                    except Exception as e_radar:
                        print(f"  [Scheduler] RadarEngine scan: {e_radar}")
                    # ───────────────────────────────────────────────────────

                    # Weekly: Dynamic rule adjustment
                    try:
                        from src.simulation.dynamic_adjuster import DynamicAdjuster
                        from src.data.storage.database import get_session
                        from src.data.storage.models import SimPortfolio, SimPosition
                        da = DynamicAdjuster()
                        # Get actual returns from LIVE portfolio API (not stale DB)
                        import urllib.request, json as _json
                        small_ret = 0.0; large_ret = 0.0
                        try:
                            with urllib.request.urlopen(
                                "http://localhost:8888/api/portfolio?portfolio=main_paper", timeout=3) as resp:
                                p1 = _json.loads(resp.read())
                            small_ret = p1.get("return_pct", 0) / 100  # API returns %, convert to decimal
                        except Exception: pass
                        try:
                            with urllib.request.urlopen(
                                "http://localhost:8888/api/portfolio?portfolio=portfolio_2", timeout=3) as resp:
                                p2 = _json.loads(resp.read())
                            large_ret = p2.get("return_pct", 0) / 100
                        except Exception: pass
                        small_target = 5.0; large_target = 2.0
                        # Progress check + drawdown auto-degrade
                        days_elapsed = today.day
                        # small_ret/large_ret already in decimal form (divided by 100 above)
                        sp = da.monthly_progress(small_ret, small_target/100, min(days_elapsed,22))
                        lp = da.monthly_progress(large_ret, large_target/100, min(days_elapsed,22))
                        print(f"  [Scheduler] Progress: small={sp['progress_pct']:.0f}%({sp['mode']}) large={lp['progress_pct']:.0f}%({lp['mode']})")
                        # Drawdown auto-degrade check
                        # Guard: ret should be -100 to +100 (percentage). If absurd, skip.
                        small_dd = small_ret * 100 if abs(small_ret) < 1.0 else 0
                        large_dd = large_ret * 100 if abs(large_ret) < 1.0 else 0
                        small_tier = da.degrade_on_drawdown(small_dd) if abs(small_dd) < 50 else {"degraded": False}
                        large_tier = da.degrade_on_drawdown(large_dd) if abs(large_dd) < 50 else {"degraded": False}
                        if small_tier.get("degraded"):
                            print(f"  [Scheduler] ⚠ Small account degraded: {small_tier['reason']}")
                        if large_tier.get("degraded"):
                            print(f"  [Scheduler] ⚠ Large account degraded: {large_tier['reason']}")
                        # Role switch check (monthly)
                        if today.day <= 3:
                            try:
                                from src.simulation.dual_portfolio import DualPortfolioManager
                                dpm2 = DualPortfolioManager()
                                from src.simulation.metrics import compute_all_metrics
                                sr = dpm2.calculate_strategy_similarity()
                                switch = da.check_role_switch(
                                    sr.get("small_sharpe", 0), sr.get("large_sharpe", 0),
                                    small_ret, large_ret,
                                )
                                if switch.get("switch"):
                                    print(f"  [Scheduler] 🔄 Role switch: {switch['reason']}")
                                    da.apply_quarantine("portfolio_2", days=20)
                                    print(f"  [Scheduler] 🔒 Large account quarantined 20 days")
                            except Exception as e2:
                                print(f"  [Scheduler] Role switch check: {e2}")
                        # Daily review: market ecology + trade audit
                        try:
                            from src.agent.review_system import ReviewSystem
                            from src.agent.memory import AgentMemory
                            from src.utils.config_loader import get_data_dir
                            rv = ReviewSystem(memory_system=AgentMemory())
                            idx = _bounded_sina_call(
                                lambda: _sina(False, 300).get_index_quotes(["000001", "399001", "399006"]),
                                "web-sched-review-index")
                            # 修 08-21: 原硬编码空列表 → 审计死代码; 且 SinaClient/get_data_dir
                            # 未导入 → NameError 被吞。改用真实今日成交。
                            trades_today = FinAgentAPI.get_today_trades_for_review()
                            daily_review = rv.daily_review(
                                idx, trades_today,
                                str(get_data_dir() / "minute_bars.db")
                            )
                            eco = daily_review.get("ecology", {})
                            print(f"  [Scheduler] Daily review: vol={eco.get('volatility_regime','?')}, "
                                  # ⭐ 2026-09-26（`A106`/`C-3` 路线②）：加分母 ——
                                  #   ⚠ 原来只打一个百分比，读起来像全市场广度，而分母最多 **3 个指数**。
                                  f"adv/dec={eco.get('advance_ratio',0.5):.0%}"
                                  f"(n={eco.get('advance_ratio_n') or '?'}), "
                                  f"assessment={eco.get('assessment','')[:60]}, "
                                  f"audited={daily_review.get('trades_audited',0)}")
                        except Exception as e3:
                            print(f"  [Scheduler] Daily review: {e3}")
                    except Exception as e:
                        print(f"  [Scheduler] Adjuster: {e}")

                    # Weekly tasks (Friday)
                    if today.weekday() == 4:
                        try:
                            from src.agent.memory import AgentMemory
                            from src.agent.llm_router import require_off_peak
                            require_off_peak("weekly_summary")
                            mem = AgentMemory()
                            result = mem.consolidate_weekly(llm_client=_get_llm())
                            print(f"  [Scheduler] Weekly consolidation: {result.get('week_memories',0)} memories, {len(result.get('patterns',[]))} patterns")
                            exp = mem.accumulate_experience()
                            if exp.get('total_trades', 0) > 0:
                                print(f"  [Scheduler] Experience: {exp['total_trades']} trades, WR={exp['overall_win_rate']:.0%}, best={exp.get('best_symbol','?')}")
                            # Deep weekly review
                            try:
                                from src.agent.review_system import ReviewSystem
                                rv2 = ReviewSystem(memory_system=mem, llm_client=_get_llm())
                                weekly = rv2.weekly_review()
                                bh = weekly.get("behavior", {})
                                print(f"  [Scheduler] Weekly review: Q={bh.get('q_score_total',0)}, "
                                      f"exec_ratio={bh.get('execution_ratio',0):.0%}, "
                                      f"scenarios={weekly.get('scenarios_stored',0)}")
                                if weekly.get("llm_summary"):
                                    print(f"  [Scheduler] LLM总结: {weekly['llm_summary'][:120]}")
                            except Exception as e4:
                                print(f"  [Scheduler] Weekly review: {e4}")
                        except Exception as e:
                            print(f"  [Scheduler] Consolidation: {e}")
                        try:
                            from src.simulation.dual_portfolio import DualPortfolioManager
                            dpm = DualPortfolioManager()
                            # Weekly comparison report
                            report = dpm.generate_weekly_report()
                            if report:
                                print(f"  [Scheduler] Weekly report: {len(report)} chars")
                            # Strategy de-correlation check (机制1)
                            sim = dpm.calculate_strategy_similarity()
                            if sim.get("warning"):
                                print(f"  [Scheduler] ⚠ Strategy similarity {sim['similarity']:.0%} > 60% — rebellion triggered!")
                            # Occam's razor simplification (机制4)
                            simplified = dpm.simplify_strategy()
                            print(f"  [Scheduler] Strategy simplified: {simplified[:100]}")
                        except Exception as e:
                            print(f"  [Scheduler] Weekly tasks: {e}")

                    # Monthly recalibration (1st of month)
                    if today.day == 1:
                        # Dynamic target generation
                        try:
                            from src.simulation.target_manager import TargetManager
                            tm = TargetManager()
                            for acct in ["main_paper", "portfolio_2"]:
                                sheet = tm.monthly_target_sheet(
                                    acct, sharpe_3m=1.5, market_vol=0.20,
                                    ytd_return=small_ret*100 if acct=="main_paper" else large_ret*100,
                                    quarterly_progress=0.5, days_elapsed=1,
                                )
                                t = sheet["target_range"]
                                print(f"  [Scheduler] {acct} target: "
                                      f"地板{t['floor_pct']:.1f}% | 基准{t['base_pct']:.1f}% | 冲刺{t['sprint_pct']:.1f}%")
                                if sheet["annual_defense"]["defense_mode"]:
                                    print(f"  [Scheduler] ⚠ {acct} 年度防御: {sheet['annual_defense']['action']}")
                        except Exception as e5:
                            print(f"  [Scheduler] Target manager: {e5}")

                        try:
                            from src.simulation.dual_portfolio import DualPortfolioManager
                            dpm = DualPortfolioManager()
                            result = dpm.recalibrate_monthly()
                            if result.get("status") == "recalibrated":
                                print(f"  [Scheduler] Monthly recalibration: {result['decayed']} memories decayed")
                            reset = dpm.monthly_reset()
                            if reset.get("reset"):
                                print(f"  [Scheduler] Monthly reset: {reset['affected']} memories → 新人视角")
                        except Exception as e:
                            print(f"  [Scheduler] Monthly tasks: {e}")
                    print("  [Scheduler] Post-market complete")
                    # 收盘流程结束后显式重启守护进程(此前靠健康监控误判「崩溃」被动重启)。
                    # 重启后 daemon 检测到 market_closed 会直接 return, 不会盘中交易。
                    if _daemon_instance is not None:
                        try:
                            _daemon_instance.start()
                            print("  [Scheduler] Trading daemon restarted for next session")
                        except Exception:
                            pass
                    allow_sleep()
                    # A16 产出声明: 当日全市场日线行数(`stocks_daily` = 当日**已落库行数**,
                    #   不是「本次新增」⇒ 重复跑不会假 0; 取数见 `pipeline.fetch_market_data`)。
                    # ⚠ 本事件是**复合管线**(采集+快照+复盘+执行轨下单链路), 单一计数只覆盖
                    #   **最上游那一步**; 其余步骤的产出见各自 print 与飞书推送 —— 这是**已知
                    #   的覆盖边界**, 不是「已经全覆盖」。
                    return {"produced": _mkt_stocks,
                            "target": "stock_daily 当日全市场行数",
                            "note": "复合管线只声明最上游计数; 其余步骤见日志与飞书推送"}

                elif event_name == "factor_pnl":
                    # ── 因子P&L追踪: 全量重算 5 观察因子 h=20 横截面, 独立子进程隔离 OOM ──
                    # 重活(~26min, 5因子全宇宙横截面回测)不进 web_server 进程: 峰值内存~6GB
                    # 会把服务器拖 OOM。subprocess.run 阻塞等待(等价「前台」), 失败/超时只死
                    # 子进程不拖服务器。
                    #
                    # 09-08 30min 超时根因: 16:05 与 post_market 全流程(当日实测 17:14 才完)
                    # 并发, 争抢 CPU/内存/DB 把 rebuild 从 ~26min 拖到 >30min。这里在起子进程前
                    # 等 post_market 的 _post_market_running 复位, 消除并发; timeout 提到 60min
                    # 兜底(基线 26min 仍留一倍余量)。
                    global _factor_pnl_running
                    import subprocess
                    # 等 post_market 完全结束(跨线程轮询读标志, 30s 间隔)。
                    # ⚠⚠ 2026-09-26（账本 `#150`，用户点头的「上界那半」）：
                    #   ⛔ 原来这是一个**无界**忙等。⚠ 而 `#150` 的危害不止「重活被阻塞」——
                    #   ⭐ 若标志卡 True，**本线程会无限等待**（⚠ 它不会自己退出，也⛔ 不报）。
                    #   ⚠⚠ **而【不能】按原建议加「有上界的强制复位」**：本文件 `:3120` 附近的注释
                    #   逐字记着一次实伤 —— 「factor_pnl/qfq_daily/evening 的 finally 会**误清**
                    #   post_market 仍运行的标志 ⇒ health_monitor **提前重启 daemon** + qfq_daily
                    #   **提前起子进程撞库**」⇒ ⭐ **清标志本身就是那个 bug**。
                    #   ⇒ ⭐ **上界加在【等待】上，⛔ 不加在【标志】上**。
                    #   ⚠ 本条**零行为变更**：到点后**继续等**，只是**每隔 30min 大声报一次**
                    #   （⚠ 原来一整段静默 ⇒ 「它卡住了」与「它在正常等一个长任务」不可区分）。
                    #   ⚠ **「等到上界之后到底该继续等 / 跳过 / 告警升级」是一个【行为决策】**，
                    #   已升级给用户，⛔ 我不擅自定。
                    _wait_t0 = time.monotonic()
                    _wait_reported = 0
                    _wait_escalated = False       # ⭐ 账本 `T-6`：升级**只说一次**
                    while _post_market_running:
                        _waited = time.monotonic() - _wait_t0
                        if _waited >= (_wait_reported + 1) * 1800:
                            _wait_reported += 1
                            print("  [Scheduler] ⚠ 仍在等 post_market 结束: 已等 %d min"
                                  "（⚠ `#150`：本等待【无上界】，标志若卡 True 本线程会无限等）"
                                  % int(_waited // 60), flush=True)
                        # ⭐⭐ 账本 `T-6`（2026-10-01）：过 `WAIT_ESCALATE_S` ⇒ **升级出声一次** ✓
                        #   ⛔ 不停（⚠ 这是**串行屏障**：跳过会让后续写库与仍在跑的上游并发撞同一张表）
                        #   ⛔ 不复位标志（⚠ 那是已记录的实伤）⇒ ⭐ **本处零行为变更，只是把这次升级说出来** ✓
                        if wait_should_escalate(_waited) and not _wait_escalated:
                            _wait_escalated = True
                            print("  [Scheduler] ⛔⛔ 等 post_market 已超 %d min（= 2× 被等事件的最长预算 3600s）"
                                  " —— ⚠ 本条【无上界】，本线程会一直等；⛔ 不停、⛔ 不复位标志"
                                  "（账本 `T-6`，只出声一次）" % (WAIT_ESCALATE_S // 60), flush=True)
                            # ⭐ 2026-10-01（用户点名「推飞书」）：**一次性**推送 ⇒ ⚠ 只此一处，
                            #   ⛔ 不重复推（⭐ 假阳性会把告警训成噪音；`_wait_escalated` 已是唯一闸）✓
                            #   ⚠ 形状照本文件既有三处（内联 + `try/except: pass`，⛔ 不让告警把调度弄挂）✓
                            # ⭐ 搬到**一次性 daemon 线程** —— ⚠ ⛔ 不在调度线程上做这个网络调用 ✓
                            _notify_async(
                                "⚠ 调度器等待超 2h（账本 T-6）",
                                f"等 `post_market` 已超 {WAIT_ESCALATE_S // 60} min。"
                                f"⚠ 该等待【无上界】，本线程会一直等下去（后续调度事件全部延后）。"
                                f"⛔ 未强制复位标志（那会误清仍运行的上游 ⇒ 提前重启 daemon + 撞库）。"
                                f"请查 post_market 是否真卡住 / 进程是否异常。")
                        time.sleep(30)
                    # 用运行本服务器的解释器(Python 3.11); 裸 python=3.14 会跑错环境
                    py = (sys.executable if "Python311" in sys.executable
                          else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
                    prevent_sleep()
                    _factor_pnl_running = True
                    try:
                        print("  [Scheduler] 因子P&L追踪: 子进程 rebuild (5 因子全量重算)")
                        r = subprocess.run(
                            [py, "-m", "src.agent.factor_pnl_tracker", "rebuild"],
                            cwd=str(Path(__file__).parent.parent),
                            capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=3600,   # 60min(基线 ~26min + 一倍余量), 超时杀子进程
                        )
                        out_lines = (r.stdout or "").strip().splitlines()
                        tail = out_lines[-1] if out_lines else ""
                        if r.returncode == 0:
                            print(f"  [Scheduler] 因子P&L追踪完成: {tail}")
                            # ── 活体死区控制(09-09): rebuild 成功后跑死区带判定(秒级, 只读账本) ──
                            # deadzone 只读 observation_factor_pnl + 写 deadzone 状态表/死亡证,
                            # 不碰任何执行账本; BROKEN 走飞书告警。独立子进程隔离重 import。
                            try:
                                dz = subprocess.run(
                                    [py, "-m", "src.agent.factor_pnl_tracker", "deadzone"],
                                    cwd=str(Path(__file__).parent.parent),
                                    capture_output=True, text=True,
                                    encoding="utf-8", errors="replace",
                                    timeout=300,
                                )
                                dz_tail = (dz.stdout or "").strip().splitlines()
                                print(f"  [Scheduler] 死区带判定完成: "
                                      f"{dz_tail[-1] if dz_tail else dz.returncode}")
                            except subprocess.TimeoutExpired:
                                print("  [Scheduler] 死区带判定超时(5min)")
                            except Exception as e:
                                print(f"  [Scheduler] 死区带判定异常(不阻断): {e}")
                            # ── 条件化死区(P4): 4 干预轴分桶死区带, record-only ──
                            # 写 observation_deadzone_env_state + 经验层死亡证(不 gate 任何东西);
                            # 首跑触发 environment() 全表宽度 GROUP BY(~10-30s), 后续秒级。
                            try:
                                dze = subprocess.run(
                                    [py, "-m", "src.agent.factor_pnl_tracker", "deadzone-env"],
                                    cwd=str(Path(__file__).parent.parent),
                                    capture_output=True, text=True,
                                    encoding="utf-8", errors="replace",
                                    timeout=300,
                                )
                                dze_tail = (dze.stdout or "").strip().splitlines()
                                print(f"  [Scheduler] 条件化死区带完成: "
                                      f"{dze_tail[-1] if dze_tail else dze.returncode}")
                            except subprocess.TimeoutExpired:
                                print("  [Scheduler] 条件化死区带超时(5min)")
                            except Exception as e:
                                print(f"  [Scheduler] 条件化死区带异常(不阻断): {e}")
                        else:
                            err_lines = (r.stderr or "").strip().splitlines()
                            err = err_lines[-1] if err_lines else f"exit {r.returncode}"
                            print(f"  [Scheduler] 因子P&L追踪失败: {err}")
                            try:
                                from src.utils.notify import get_notifier
                                get_notifier().send("因子P&L追踪失败", str(err))
                            except Exception:
                                pass
                            raise RuntimeError(f"因子P&L追踪失败: {err}")  # 上抛→scheduler 记 failed
                    except subprocess.TimeoutExpired:
                        print("  [Scheduler] 因子P&L追踪超时(60min) — 子进程已终止")
                        try:
                            from src.utils.notify import get_notifier
                            get_notifier().send("因子P&L追踪超时", "60min 未完成, 子进程已终止")
                        except Exception:
                            pass
                        raise  # 上抛→scheduler 记 failed(不再像旧版吞掉被误记 ok)
                    except Exception as e:
                        print(f"  [Scheduler] 因子P&L追踪异常: {e}")
                        raise
                    finally:
                        _factor_pnl_running = False
                        allow_sleep()
                    # A16 产出声明: rebuild 的失败/超时都已在上面 raise(⇒ failed),
                    # 能走到这里说明子进程 rc==0。⚠ 落库行数在**子进程**里, 进程内数不到
                    # ⇒ 显式 no-count + 写明证据路径(no-count 必须带 note)。
                    # ⚠⚠ **故意不**写那张表的**字面表名**(连 note 里也不写)——
                    #   原因见 `auction_collect` 分支的长注释(接线扫描源 + 假阴性清单)。
                    return {"produced": OUTCOME_NO_COUNT,
                            "target": "因子P&L观察表(子进程 rebuild)",
                            "note": "子进程失败/超时已 raise; 行数见 factor_pnl_tracker 的 TABLE"}

                elif event_name == "qfq_daily":
                    # ── 前复权日线每日追加: 全宇宙后端缺口 [d_max, 今日] 追加, 独立子进程 ──
                    # 修复 qfq 滞后(09-04 vs stock_daily 09-08 累积): backfill_qfq_daily.py
                    # 的「后端缺口」分支早已写好, 只差调度。~6800 只 × (baostock 小窗口查询
                    # + sleep 0.3) ≈ 1.5-2h, 走 subprocess 阻塞等待(同 factor_pnl 隔离 OOM)。
                    # 幂等可续(INSERT OR IGNORE + 可续传), 中途崩了次日重跑自动续。
                    # qfq_daily **写** stock_daily_qfq, factor_pnl **读**同一张表 → 若并发会
                    # 撞 SQLite 文件锁(09-08 已见 database-is-locked)。等两者都结束再写。
                    import subprocess
                    # ⚠⚠ 2026-09-26（账本 `#150` 的「上界那半」）：这**第二处**同样原来是**无界**忙等。
                    #   ⚠ 本处更重 —— 它等的是**两个**标志（`_post_market_running` **或** `_factor_pnl_running`），
                    #   而后者由 `:2801` 置 True、`:2873` 置 False，**中间跑的是最长 60min 的子进程**
                    #   ⇒ ⭐ 任一卡 True ⇒ **本线程无限等待**。
                    #   ⚠ 同上一处的理由：⛔ **不加「强制复位」**（`:3120` 附近记着「误清标志」
                    #   曾是实伤：提前重启 daemon + 提前起子进程撞库）。
                    #   ⇒ ⭐ **上界加在【等待】上**；⚠ 本条**零行为变更**，只是**每 30min 出声一次**。
                    _w0 = time.monotonic()
                    _rep = 0
                    _esc2 = False                 # ⭐ 账本 `T-6`：升级**只说一次**
                    # ⭐⭐ 2026-09-27：**原来读的是【裸标志】** ⇒ ⚠ **绕过 `POST_MARKET_TTL`**
                    #   ⇒ ⭐ 同一个标志两种判定，而 TTL 只加在了 `_post_market_active()` 那边
                    #   （⚠ 那正是我当天那笔修复的【另一半】，见 `_post_market_running_live` 的 docstring）。
                    #   ✅ 现在两处共用同一个「标志 + TTL」判定。
                    #   ⚠ **仍无【强制复位】**（`:3120` 附近记着「误清标志」曾是实伤）⇒
                    #     本处**零行为变更**除了「超 TTL 后不再无限等」。
                    #   ⚠ **未做（照实）**：`_factor_pnl_running` **仍无 TTL** ——
                    #     它跑的是最长 60min 的子进程，⚠ 且它自己的告警每 30min 出声（`:3058`）⇒
                    #     ⭐ 本笔**只统一了 `_post_market_running` 这一半**，那一半留作残余。
                    while _post_market_running_live() or _factor_pnl_running:
                        _el = time.monotonic() - _w0
                        if _el >= (_rep + 1) * 1800:
                            _rep += 1
                            print("  [Scheduler] ⚠ 仍在等 post_market/factor_pnl 结束: 已等 %d min"
                                  "（⚠ `#150`：本等待【无上界】；⚠ 它等的是两个标志，任一卡 True 即无限等）"
                                  % int(_el // 60), flush=True)
                        # ⭐⭐ 账本 `T-6`（2026-10-01）：同上一处 —— 过阈值**升级出声一次** ✓
                        #   ⛔ 不停、⛔ 不复位标志（理由见上一处与 `WAIT_ESCALATE_S` 上方）✓
                        if wait_should_escalate(_el) and not _esc2:
                            _esc2 = True
                            print("  [Scheduler] ⛔⛔ 等 post_market/factor_pnl 已超 %d min（= 2× 被等事件的最长预算 3600s）"
                                  " —— ⚠ 本条【无上界】，本线程会一直等；⛔ 不停、⛔ 不复位标志"
                                  "（账本 `T-6`，只出声一次）" % (WAIT_ESCALATE_S // 60), flush=True)
                            # ⭐ 同上一处：一次性 + **一次性 daemon 线程**（⛔ 不阻塞调度线程）✓
                            _notify_async(
                                "⚠ 调度器等待超 2h（账本 T-6）",
                                f"等 `post_market`/`factor_pnl` 已超 {WAIT_ESCALATE_S // 60} min。"
                                f"⚠ 该等待【无上界】且它等的是【两个】标志，任一卡 True 即无限等 ——"
                                f"本线程会一直等下去（后续调度事件全部延后）。"
                                f"⛔ 未强制复位标志（那会误清仍运行的上游 ⇒ 提前重启 daemon + 撞库）。")
                        time.sleep(30)
                    py = (sys.executable if "Python311" in sys.executable
                          else r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe")
                    prevent_sleep()
                    try:
                        print("  [Scheduler] 前复权日线追加: backfill_qfq_daily(baostock, 停滞检测+4h超时)")
                        qfq_ok, qfq_msg = _qfq_baostock_run(py)
                        if not qfq_ok:
                            # ── baostock 失败/停滞/超时 → tushare 兜底(独立进程独立熔断) ──
                            print(f"  [Scheduler] baostock 追加失败[{qfq_msg}] → 触发 tushare 兜底")
                            t_ok, t_msg = _qfq_tushare_fallback(py)
                            if t_ok:
                                print(f"  [Scheduler] tushare 兜底完成(99.8% 股票):\n{t_msg}")
                                try:
                                    from src.utils.notify import get_notifier
                                    get_notifier().send(
                                        "前复权日线追加已兜底",
                                        f"baostock {qfq_msg}; 已 tushare 兜底(99.8% 股票)。"
                                        "⚠ 残留 = 11 边缘股 + 16x 段(源侧本就无数据, 常态) "
                                        "+ 5x 基金/ETF 段(tushare 兜底走 pro.daily 股票接口, "
                                        "不含基金 => baostock 下轮需补齐)。"
                                        "⚠ 非交易日/假期不会有下一轮, 不存在「次日自愈」。"
                                        "判据: qfq 与 daily 在 code LIKE '5%' 上的 MAX(date) 应相等 "
                                        "(见 docs/qfq-5x-gap-rootcause-20261004.md)")
                                except Exception:
                                    pass
                            else:
                                print(f"  [Scheduler] tushare 兜底也失败: {t_msg}")
                                try:
                                    from src.utils.notify import get_notifier
                                    get_notifier().send(
                                        "前复权日线追加失败",
                                        f"baostock {qfq_msg} 且 tushare 兜底失败: {t_msg}")
                                except Exception:
                                    pass
                                raise RuntimeError(
                                    f"前复权日线追加失败(baostock {qfq_msg}, tushare 兜底失败: {t_msg})")
                        else:
                            print(f"  [Scheduler] 前复权日线追加完成:\n{qfq_msg}")
                        # ── 估值每日刷新(独立于 qfq 源, baostock 成功或 tushare 兜底成功都要跑) ──
                        # backfill_qfq_daily 只写 OHLCV, total_mv/circ_mv/pe_ttm/pb 靠 backfill_market_cap.py
                        # (tushare daily_basic)补。幂等(already_done 跳过已填日), 失败自愈(次日重跑), 不 raise。
                        # daily_basic(当日)约 18:00 才发布, 若此刻未发布则 fetch 空→次日重跑, 最多 1 日滞后。
                        try:
                            print("  [Scheduler] 估值刷新: 子进程 backfill_market_cap")
                            r2 = subprocess.run(
                                [py, "scripts/backfill_market_cap.py"],
                                cwd=str(Path(__file__).parent.parent),
                                capture_output=True, text=True,
                                encoding="utf-8", errors="replace",
                                timeout=1200,   # 20min(正常 ~10s, 多日缺口留余量)
                            )
                            mc_tail = "\n".join((r2.stdout or "").strip().splitlines()[-2:])
                            if r2.returncode == 0:
                                print(f"  [Scheduler] 估值刷新完成:\n{mc_tail}")
                            else:
                                mc_err = (r2.stderr or "").strip().splitlines()
                                print(f"  [Scheduler] 估值刷新失败(次日自愈): "
                                      f"{mc_err[-1] if mc_err else 'exit ' + str(r2.returncode)}")
                        except subprocess.TimeoutExpired:
                            print("  [Scheduler] 估值刷新超时(20min) — 次日自愈")
                        except Exception as _e:
                            print(f"  [Scheduler] 估值刷新异常(次日自愈): {_e}")
                    except Exception as e:
                        print(f"  [Scheduler] 前复权日线追加异常: {e}")
                        raise
                    finally:
                        allow_sleep()
                    # A16 产出声明: baostock 与 tushare 兜底**都**失败才 raise ⇒ 能走到这里
                    # ⇒ 至少一条源成功。⚠ **不能**拿「新增行数」当判据: 无缺口时本来就不写,
                    # 那是**幂等可续的合法结果**(见上方长注释), 数 0 会变成系统性假 empty。
                    return {"produced": OUTCOME_NO_COUNT,
                            "target": "stock_daily_qfq 追加(baostock/tushare 兜底)",
                            "note": "双源都失败已 raise; 0 新增是幂等可续的合法结果, 故不用行数判"}

                elif event_name == "evening":
                    # Evening: lightweight cleanup only (full cycle ran in post_market)
                    # T+N 前瞻回填 (08-27 自 post_market 移至 20:00: Sina 当日收盘此时已就绪,
                    # 盘后 15:05 跑会全静默 skipped, 见 /learning-check 红线)
                    try:
                        from src.agent.memory import AgentMemory
                        mem_tn = AgentMemory()
                        tn = mem_tn.backfill_tn_outcomes(horizon_days=3)
                        if tn["backfilled"]:
                            print(f"  [Scheduler] T+N回填: {tn['backfilled']} 笔 (checked={tn['checked']})")
                        if tn["skipped_no_data"]:
                            print(f"  [Scheduler] ⚠ T+N回填: {tn['skipped_no_data']} 笔仍无数据 (skipped)")
                    except Exception as e:
                        print(f"  [Scheduler] T+N回填 skipped: {e}")
                    # Pattern detection + storage + cleanup
                    try:
                        from src.agent.memory import AgentMemory
                        mem = AgentMemory()
                        patterns = mem.detect_patterns()
                        if patterns:
                            print(f"  [Scheduler] Patterns detected: {len(patterns)}")
                            # Store patterns in memory for strategy use
                            for p in patterns[:5]:
                                mem.smart_remember(
                                    category="pattern_recognition",
                                    content=str(p)[:500],
                                    importance=0.55,
                                    date=str(today),
                                )
                            print(f"  [Scheduler] {min(len(patterns), 5)} patterns stored")
                        cleaned = mem.cleanup_noise(min_importance=0.35, max_age_days=3)
                        if cleaned > 0:
                            print(f"  [Scheduler] Cleaned {cleaned} noise memories")
                    except Exception as e:
                        print(f"  [Scheduler] Pattern detection: {e}")

                    # 实战学习(龙虎榜机构+北向) — 09-09 自 auto_run.bat 的 run-daily CLI 迁入:
                    # 原在 15:05 PostMarket 任务跑, 龙虎榜/北向 17:00 后才披露 → 采残缺数据。
                    # 现移入 evening 20:00(18:30 evening_collect 已把龙虎榜采完, 读到完整数据)。
                    try:
                        from src.agent.trade_learner import TradeLearner
                        tl = TradeLearner()
                        tresult = tl.learn_and_store()
                        if tresult["dragon_tiger"] > 0:
                            print(f"  [Scheduler] 实战学习: 龙虎榜 {tresult['dragon_tiger']}只机构活跃股")
                        if abs(tresult.get("northbound_net", 0)) > 0:
                            _dir = "流入" if tresult["northbound_net"] > 0 else "流出"
                            print(f"  [Scheduler] 实战学习: 北向{_dir}{abs(tresult['northbound_net']):.0f}亿")
                        if tresult["insights"]:
                            for _ins in tresult["insights"][:3]:
                                print(f"    {_ins}")
                    except Exception as e:
                        print(f"  [Scheduler] Trade learning: {e}")

                    # 新闻学习(落库新闻+情绪+政策+热点记忆) — 09-09 自 run-daily CLI 迁入
                    # (原 15:05 采不到盘后新闻; 20:00 离峰且数据已完整)。
                    try:
                        from src.data.pipeline import DailyPipeline
                        from src.data.news.nlp_pipeline import extract_keywords, is_disclosure_filing
                        from src.agent.memory import AgentMemory
                        _pl = DailyPipeline()
                        try:
                            _nres = _pl.fetch_and_analyze_news()
                        finally:
                            _pl.close()
                        n_articles = _nres.get("articles_scraped", 0)
                        n_policy = _nres.get("policy_detected", 0)
                        # 从落库的最新标题提取关键词做热点记忆(与 run-daily CLI 口径一致)
                        _topics = []
                        try:
                            from src.data.storage.database import get_session
                            from src.data.storage.models import NewsArticle
                            from sqlalchemy import select as _sel, desc
                            from collections import Counter
                            _sess = get_session()
                            _titles = _sess.execute(
                                _sel(NewsArticle.title).order_by(desc(NewsArticle.id)).limit(30)
                            ).scalars().all()
                            _sess.close()
                            _titles = [t for t in _titles if not is_disclosure_filing(t)]
                            _kws = []
                            for _t in _titles:
                                for kw in extract_keywords(_t or '', top_k=10):
                                    _kws.append(kw.get('word', '') if isinstance(kw, dict) else str(kw))
                            _topics = [w for w, c in Counter(w for w in _kws if w).most_common(10) if c >= 2]
                        except Exception:
                            pass
                        if _topics:
                            mem = AgentMemory()
                            mem.smart_remember(
                                category="market_observation",
                                content=f"今日市场热点: {', '.join(_topics)}",
                                importance=0.55,
                                date=str(today),
                            )
                        print(f"  [Scheduler] 新闻学习: {n_articles} articles, {n_policy} policies, topics: {len(_topics)}")
                    except Exception as e:
                        print(f"  [Scheduler] News learning: {e}")

                    # 盘后学习官(阶段A, 学习闭环L2): 自我审查→问师傅→评分→存 memory
                    # 触发条件(大亏/亏损教训/周五)才调 LLM, 见 learning_officer.py
                    try:
                        from src.agent.memory import AgentMemory
                        from src.agent.learning_officer import LearningOfficer
                        from src.agent.llm_router import require_off_peak
                        require_off_peak("learning_officer")
                        officer = LearningOfficer(
                            llm_client=_get_llm(), memory_system=AgentMemory()
                        )
                        res = officer.run_evening_session(today)
                        if res.get("triggered"):
                            print(f"  [Scheduler] 学习官已触发({res.get('reason')}) "
                                  f"置信度分={res.get('score')}, 存id={res.get('stored_id')}")
                        else:
                            print(f"  [Scheduler] 学习官跳过: {res.get('reason')}")
                    except Exception as e:
                        print(f"  [Scheduler] Learning officer: {e}")

                    # 记忆内容正确性审计(08-27 起): 必须放在 evening 最后 —— 当天所有
                    # 记忆写入(T+N回填/模式/学习官)都已完成才审计。查的是「写进去的东西
                    # 是不是真的」, 结构检查查不出来这类错(内容假但结构完整)。
                    try:
                        from src.agent.memory_auditor import MemoryAuditor, run_daily_audit
                        _audit = run_daily_audit(str(today))
                        print(MemoryAuditor().format_report(_audit))
                        if _audit["has_failure"]:
                            _bad = [f"{k}: {v['detail']}" for k, v in _audit["checks"].items()
                                    if v["status"] in ("fail", "error")]
                            # 用 ⚠ 前缀 + 独立日志, 便于 /daily-check 与日志巡检抓取
                            print(f"  [Scheduler] ⚠⚠ 记忆内容审计发现 {len(_bad)} 项问题, "
                                  f"详见 memory_audit.log")
                    except Exception as e:
                        print(f"  [Scheduler] 记忆审计 skipped: {e}")

                    # 现金管理(09-03): 晚间顺带报告闲置现金 + 白丢的逆回购收益
                    # 纯确定性收敛(逆回购/货基), 不计入策略 PnL, 仅提示可收回的结构性红利
                    try:
                        from src.agent.cash_manager import report as cash_report
                        print("  [Scheduler] " + cash_report().replace("\n", "\n  [Scheduler] "))
                    except Exception as e:
                        print(f"  [Scheduler] 现金管理 skipped: {e}")

                    print("  [Scheduler] Evening reflection complete")
                    # A16 产出声明: 本事件是**复合复盘**(T+N回填 / 模式检测 / 学习官 /
                    #   记忆审计 / 现金管理), 各步产出口径不同, 且「当日无交易 ⇒ 0 笔」是
                    #   **正常**的 ⇒ 强行求和会产生系统性假 empty(把告警训成噪音)。
                    #   降级为显式 no-count, 但**必须**写清证据在哪(no-count 的硬要求)。
                    return {"produced": OUTCOME_NO_COUNT,
                            "target": "复盘: T+N回填/模式/学习官/记忆审计/现金",
                            "note": "各步 self-print + memory 表; 判据见 /learning-check 与 memory_audit.log"}
            except Exception as e:
                print(f"  [Scheduler] Event error: {e}")
                raise  # 上抛→scheduler._dispatch 记 failed, 不再吞异常把崩了的事件误记 ok
            finally:
                # 事件结束(正常或异常)后复位盘后标志, 防 health_monitor 误判 daemon「停止未重启」。
                # 仅在 post_market 事件内被置 True。⚠️ 09-09 缺陷: 线程化派发下, 并发事件
                # (factor_pnl/qfq_daily/evening) 的 finally 会误清 post_market 仍运行的标志,
                # 导致 health_monitor 提前重启 daemon(gen=5) + qfq_daily 提前起子进程撞库。
                # 改为只在 post_market 自身结束时复位; 其余事件走这里是 no-op。
                if event_name == "post_market":
                    _post_market_running = False
                    _post_market_running_since = None   # ⭐ 2026-09-27（`#150`）：清了标志就清时间戳

        # ⭐⭐ 2026-09-30（账本 `#147`）：**不再在这里直接构造** ——
        #   ⚠ 原来是三行直构造（`TradingScheduler()` → 挂 `on_event` → `start()`），
        #     而**失败只走到下面的 `except: print`** ⇒ 永久无调度且静默 ✓
        #   ⭐ 现在改走**唯一创建点** `_spawn_scheduler()`（与 daemon 那半同形：退避 + 失败写
        #     `_health_status["scheduler"]`）⇒ ⭐ 并让 `_health_monitor` 能在「实例为 None」时重建 ✓
        #   ⚠⚠ handler **必须在这里先存进模块级引用**（`_spawn_scheduler` 是模块级函数、
        #     ⛔ 取不到这个嵌套函数）⇒ ⭐ 这就是「⛔ 不 hoist 也能自愈」的那一步 ✓
        global _schedule_handler
        _schedule_handler = on_schedule_event
        _ok_s, _err_s = _spawn_scheduler()
        if not _ok_s:
            raise RuntimeError(_err_s)
        # ⚠ 2026-09-23 修: 原为写死的字面量 "09:25/11:35/15:05/20:00 events",
        #   而 SCHEDULE 已有 13 个事件 ⇒ 漏报 9 个(含 mairui_ztgc 18:40)。
        #   危害: 我早盘就拿这行判断"18:40 加载了没有" —— 照它读会得出错的"没有"。
        #   ⇒ 改为从 SCHEDULE 派生(纯函数 `schedule_banner`, 自带数量便于一眼对数)。
        print(schedule_banner())
    except Exception as e:
        print(f"  Scheduler: skipped ({e})")

    from socketserver import ThreadingMixIn
    class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
        """Multi-threaded server — handles concurrent API requests."""
        daemon_threads = True  # Threads exit when main thread exits

    import traceback
    _server_log = _logging.getLogger("finagent.server")
    server = None
    print(f"\n  Dashboard: http://localhost:{PORT}")
    if HOST == "0.0.0.0":
        print("  WARNING: FINAGENT_WEB_HOST=0.0.0.0 -- the dashboard has no authentication and exposes endpoints that can trigger a daily run.")
    print(f"  Bind address: {HOST}:{PORT}\n  Press Ctrl+C to stop\n")

    # Auto-restart on unexpected crashes (含 bind 失败等启动期异常, 全部落盘 web_server.log)
    while True:
        try:
            if server is None:
                server = ThreadedHTTPServer((HOST, PORT), APIHandler)
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n  Shutting down...")
            break
        except Exception as e:
            _server_log.exception("Server crash: %s", e)  # 完整 traceback 落盘
            print(f"\n  [CRASH] Server error: {e}")
            traceback.print_exc()
            print("  Restarting in 5 seconds...")
            time.sleep(5)
            server = None  # 下次循环重建 server(释放旧 socket, 避免 bind 冲突)

    # Clean shutdown
    try:
        if _daemon_instance:
            _daemon_instance.stop()
    except Exception:
        pass
    try:
        if _scheduler_instance:
            _scheduler_instance.stop()
    except Exception:
        pass
    server.shutdown()


if __name__ == "__main__":
    run_server()
