"""Real-time trading daemon — runs continuously during market hours.

Every 5 minutes during trading:
  1. Fetch real-time quotes (Sina)
  2. Analyze market state
  3. Generate signals
  4. Execute paper trades
  5. Log to memory

Runs silently in background. Only active during trading hours on trading days.
"""

import json
import time
import threading
from datetime import date, datetime, time as dt_time, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger
from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源
from src.utils.bounded_call import bounded_call   # ⚠ 账本 A115：调用方侧截止的**唯一实现**
from src.agent.hunter_strategy import HunterStrategy, DEFENSIVE_PARAMS, AGGRESSIVE_PARAMS
from src.agent.factor_graveyard import block_dead_buys
from src.simulation.paper_broker import FAST_TRACK_READ_ONLY, FAST_TRACK_ACCOUNTS

logger = get_logger(__name__)

# Market hours (Beijing Time)
CALL_AUCTION_START = dt_time(9, 15)
CALL_AUCTION_END = dt_time(9, 25)
MORNING_OPEN = dt_time(9, 30)
MORNING_CLOSE = dt_time(11, 30)
AFTERNOON_OPEN = dt_time(13, 0)
AFTERNOON_CLOSE = dt_time(15, 0)
CLOSING_AUCTION_START = dt_time(14, 57)  # 收盘集合竞价开始, 连续竞价停止
OVERNIGHT_GAP_WINDOW_END = dt_time(9, 40)  # 隔夜跳空止损最晚执行时间(开盘后10分钟内)
SCAN_INTERVAL = 60         # Normal scan interval (seconds)
SCAN_INTERVAL_ACTIVE = 45   # Faster during opening/closing (seconds)
BATCH_SIZE = 50
# ⚠ 2026-11-07（账本 `955`）：一张 `status='pending'` 的买单最多**阻塞**该标的重入多少天。
#   ⛔ 它不改订单状态、不删任何行（`async_orders` 模块头声明 pending 是活的、不可删），
#   只决定 `_has_pending_buy` 还认不认它。取 2 天：覆盖 place_verify_order 的「次日」
#   与分批入场的当日窗口，又能在挂单僵死时把重入放回来（原实现是**永久**阻塞）。
PENDING_BLOCK_DAYS = 2
MAX_SYMBOLS = 750           # Full scan: all stocks
MAX_SYMBOLS_CORE = 50       # Core scan: positions + watchlist only
FULL_SCAN_EVERY_N = 10      # Full scan every 10 ticks (~10 min)

# Fee-aware minimum trade: fees < 1% of trade value
MIN_TRADE_VALUE = 1100  # ~5 CNY fee on 1100 = 0.45%, acceptable

# ⭐ 账本 `T4`（2026-11-03 · B2）：`_auto_prune_positions` 的「腾出资金再部署」这一段
#   **今天不走**。它此前并不是被这个常量挡住的 —— 它是被一个**意外**挡住的：
#   `PaperPortfolio(use_sqlite3=True)` 在 `portfolio.py` 的 sqlite 分支提前 return，
#   `_session` 从未赋值 ⇒ 裸 `pf._session.commit()` 抛 AttributeError ⇒ 被外层
#   `except: logger.debug` 吞掉 ⇒ 后面这一段永远到不了（准则 20：隐患被一个「意外」挡着，
#   看起来像不存在）。本笔把那个意外**换成这个显式常量**。
# ⚠ 开启它 = 开启一条真实下单路径 ⇒ 行内 2026-09-26 已判 `later`（由系统阶段决定，不是「要不要」）。
_REDEPLOY_ENABLED = False


def _commit_portfolio_session(pf) -> bool:
    """提交 ORM 会话 —— 仅当这个 portfolio 真的走 ORM 时。

    ⭐ 账本 `T4`：`PaperPortfolio(use_sqlite3=True)` 的 sqlite 分支提前 return，
       `_session` **不存在**；裸 `pf._session.commit()` 在该路径上必然 AttributeError。

    形状照抄同仓既有守卫（`src/simulation/paper_broker.py` 里
    `if not getattr(portfolio, '_use_sqlite3', False):`）—— ⛔ 不另造一套判据。

    Returns:
        True  = 走了 ORM 并已 commit
        False = sqlite 路径，无需 commit（⛔ 不抛异常）
    """
    if getattr(pf, "_use_sqlite3", False):
        return False
    pf._session.commit()
    return True


def _confidence_size_factor(conf: float, min_conf: float) -> float:
    """Map signal confidence to a position-size multiplier in [0.5, 1.0].

    conf == min_conf  -> 0.5 (floor)
    conf == 1.0       -> 1.0
    Linearly scaled in between; below min_conf clamps to the 0.5 floor.

    The old inline formula ``max(0.5, min(1.0, (conf - 0.5) / 0.3))`` was
    miscalibrated: with min_confidence == 0.60, any signal in [0.60, 0.65]
    collapsed to the 0.5 floor, and ``int(target_qty * 0.5 / 100) * 100``
    then rounded the target down to a single board lot (100 shares).
    """
    if min_conf >= 1.0:
        return 1.0
    return 0.5 + 0.5 * max(0.0, min(1.0, (conf - min_conf) / (1.0 - min_conf)))


# ── ATR-based dynamic stop-loss / take-profit ──
_ATR_CACHE = {}  # symbol -> atr_pct, updated per scan

def _get_stop_loss_pct(strategy_name: str = None, account: str = "hunter",
                       symbol: str = None) -> float:
    """Dynamic stop-loss: 1.5× ATR, clamped to [account floor, 10%].

    ⚠⚠ **2026-09-26 修文案（账本 `#95` 子项②）：原文案与代码【相反】。**
    原文案逐字是「1.5× ATR or account floor, **whichever is tighter**」，
    ⚠ 而函数体是 `max(floor, min(0.10, atr_pct * 1.5))` —— ⭐ **`max` 取的是【较松】的那个**，
    ⛔ 不是较紧的。⇒ ⭐ **代码没动，只把文案改成它实际做的事**（⚠ 本仓准则：⛔ 不改行为，先让说明与代码一致；
    ⚠ 若**想要**「取更紧」那是另一个决定，属 `#95` 的正题）。
    """
    floor = 0.03 if account == "hunter" else 0.05
    if symbol and symbol in _ATR_CACHE:
        atr_pct = _ATR_CACHE[symbol]
        return max(floor, min(0.10, atr_pct * 1.5))  # Clamp to 3-10%
    return floor

def _get_take_profit_pct(strategy_name: str = None, account: str = "hunter",
                         symbol: str = None) -> float:
    """Dynamic take-profit: 3× ATR or account ceiling, whichever is tighter."""
    ceiling = 0.08 if account == "hunter" else 0.15
    if symbol and symbol in _ATR_CACHE:
        atr_pct = _ATR_CACHE[symbol]
        return max(ceiling * 0.5, min(ceiling, atr_pct * 3.0))  # Clamp to 4-15%
    return ceiling

def _update_atr_cache_from_quotes(quotes_df):
    """Update ATR cache from current quote snapshot (approximate from daily range)."""
    try:
        for _, r in quotes_df.iterrows():
            code = str(r["code"])
            high = float(r.get("high", r["price"]))
            low = float(r.get("low", r["price"]))
            price = float(r["price"])
            if price > 0 and high > low:
                _ATR_CACHE[code] = (high - low) / price  # Daily range as ATR proxy
    except Exception:
        pass

# ── 短线情绪周期缓存(日级, 盘前计算一次) — 借鉴 Vibe-Astock 情绪周期 ──
_SENTIMENT_CYCLE_CACHE = {"date": None, "cycle": None}

# ⚠ 2026-09-22（总账 N10）: `_grade_signals` 的 B 级 pending 保留上限。
#   改造前 `_pend[portfolio_name] = b_grade` 是**每轮整体替换**（天然有界）；
#   改造后未命中的旧 pending 会被保留（否则永久丢掉升级机会）⇒ 会引入累积。
#   本常量就是那个「回收」：超过这么多轮仍未取到资金流就丢弃（它本来也升级不了）。
_PEND_KEEP_MAX_TICKS = 8


def _merge_pending(b_grade: list, kept: list) -> list:
    """按 symbol 去重合并 B 级 pending：`b_grade`(本轮新) 优先于 `kept`(上轮保留)。

    ⚠⚠ **2026-09-22 晚 独立复核更正：本函数原注释里的因果链是错的。**
      原注释说「下游 `for sig in signals` **没有** per-symbol 去重 ⇒ 可能重复下单」——
      **错**：下游在唯一下单循环（`:1462`）**之前**有一层「信号冲突解决层」
      （`:1381-1396`，`_seen` + `_resolved`，`signals = _resolved` **无条件**执行）。
      ⇒ 两份同 symbol 的 dict 进 `a_grade` **不会**产生两笔订单。
      ⇒ **本函数是无的放矢**（保留它无害，但**别把它当成「防重复下单的守卫」**）。

    ⚠ **而它掩盖了一个真缺陷**（复核实测）：`setdefault` 取的是 `b_grade` 那份
      （本轮新、**没有 `_pend_ticks`**）⇒ **`_PEND_KEEP_MAX_TICKS` 的计数器每轮归零**
      ⇒ **那个封顶永不生效**（我曾在提交信息里声称「显式封顶回收」，**那是假的**）。
      实测：`_merge_pending([{'symbol':'X','confidence':0.6,'price':10.0}],
                           [{'symbol':'X','confidence':0.4,'price':9.0,'_pend_ticks':7}])`
      ⇒ 结果里 `_pend_ticks` 为 **None**。
      ⚠ 且 `kept` 保留的是**原 dict**（含上一 tick 的 `price`），而执行处
      `price = sig["price"]`（`:1465`）一路进 `check_price_limit`（`:1589`）与
      `_causal_buy_momentum`（`:1635`）—— **执行路径上没有用实时价复核**
      ⇒ **价格陈旧度从「≤1 tick」被放大到「≤8 tick」**。

    **⇒ 修不修是交易路径，归用户裁**（见 `docs/decisions-pending-20260922.md`）。
    """
    _m: dict = {}
    for _s in list(b_grade) + list(kept):
        _m.setdefault(_s.get("symbol", ""), _s)
    return list(_m.values())


def _get_sentiment_cycle_cached():
    """获取最近完整交易日的短线情绪周期(日级缓存, 用 stock_daily 最新完整日期)。"""
    global _SENTIMENT_CYCLE_CACHE
    from datetime import date as _date
    today = str(_date.today())
    if _SENTIMENT_CYCLE_CACHE["date"] == today and _SENTIMENT_CYCLE_CACHE["cycle"] is not None:
        return _SENTIMENT_CYCLE_CACHE["cycle"]
    try:
        import sqlite3 as _sql
        _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
        latest_date = _c.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
        _c.close()
        from src.analysis.short_term_sentiment import get_sentiment_cycle
        cycle = get_sentiment_cycle(latest_date)
        _SENTIMENT_CYCLE_CACHE = {"date": today, "cycle": cycle}
        return cycle
    except Exception:
        return None

def _apply_crocodile_filter(symbol: str, base_pct: float) -> float:
    """Crocodile (Validator) regime filter — dynamic position weighting.

    NOT a hard reject. Adjusts Hunter position size based on daily regime
    and stock momentum. Weight range: 0.5× (bearish) to 1.2× (bullish).

    Uses:
      - GlobalState.current_regime (shared by Orchestrator)
      - daily_factor.ret_5d/ret_20d for per-stock momentum
    """
    try:
        from src.utils.global_state import global_state
        regime = global_state.current_regime

        # Get daily momentum for this stock
        import sqlite3
        from datetime import date as dt_date
        conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
        row = conn.execute(
            "SELECT ret_5d, ret_20d FROM daily_factor WHERE symbol=? AND trade_date=?",
            (symbol, str(dt_date.today()))
        ).fetchone()
        conn.close()

        daily_score = 0.0
        if row and row[0] is not None:
            ret_5d = float(row[0])
            ret_20d = float(row[1]) if row[1] is not None else ret_5d
            daily_score = ret_5d * 0.6 + ret_20d * 0.4  # Weighted momentum

        # ── Position weight logic ──
        weight = 1.0

        if regime in ("WEAK_BEAR", "STRONG_BEAR") and daily_score < -0.02:
            weight = 0.5   # Bear market + negative momentum → half position
        elif regime in ("WEAK_BEAR", "STRONG_BEAR") and daily_score < 0:
            weight = 0.7   # Bear market + flat → reduce 30%
        elif regime in ("STRONG_BULL", "WEAK_BULL") and daily_score > 0.02:
            weight = 1.2   # Bull market + positive momentum → 20% boost
        elif regime in ("STRONG_BULL", "WEAK_BULL"):
            weight = 1.1   # Bull market + neutral → slight boost
        # RANGING: weight stays 1.0 (Hunter free to operate)

        final_pct = base_pct * weight
        # Clamp: min 5%, max 25%
        return max(0.05, min(0.25, final_pct))
    except Exception:
        return base_pct  # Fail-open: no filter = original position


STOP_LOSS_PCT = 0.05    # Default fallback
TAKE_PROFIT_PCT = 0.15
TRAILING_STOP_PCT = 0.07
BREAKEVEN_LOCK_PCT = 0.0
DEAD_MONEY_SMALL_DAYS = 5
DEAD_MONEY_LARGE_DAYS = 20
DEAD_MONEY_GAIN_PCT = 0.02
NO_ADD_LOSS_PCT = -0.03
MAX_DRAWDOWN_HALT = 0.15   # 组合峰值回撤熔断阈值(RiskManager.max_drawdown_halt 默认)
MAX_SECTOR_PCT = 0.40      # 板块集中度上限(RiskManager.max_sector_pct 默认)

# ── 候选策略(可测开关): 鳄鱼买入因果动量闸门 ─────────────────────────────────
# execution_rule_backtester 铁证: 鳄鱼「追高买赢/中段买亏」。因果买点动量 pos =
# (买价-当日至今low)/(当日至今high-当日至今low) ∈ [0,1], 用 minute_bars 当日已采
# 分钟线(无未来函数)。回测: pos≥0.8 保留 79 腿胜率 69.6% vs 砍掉 14 腿胜率 7.1%(Δ+4,255)。
# 默认 0.0 = 关闭(恒通过)。要测此候选策略时改 0.8, 观察鳄鱼纸面胜率是否改善。
BUY_MOMENTUM_CAUSAL_MIN = 0.0

def _detect_session(current_time: dt_time) -> str:
    """Detect market session for realistic behavior."""
    if CALL_AUCTION_START <= current_time <= CALL_AUCTION_END:
        return "call_auction"
    if MORNING_OPEN <= current_time <= dt_time(10, 0):
        return "opening_volatile"  # First 30min — high volatility, be cautious
    if dt_time(11, 0) <= current_time <= MORNING_CLOSE:
        return "morning_close"
    if MORNING_CLOSE < current_time < AFTERNOON_OPEN:
        return "lunch_break"
    if AFTERNOON_OPEN <= current_time <= dt_time(13, 30):
        return "afternoon_open"
    if dt_time(14, 30) <= current_time <= AFTERNOON_CLOSE:
        return "closing_rush"  # Last 30min — volume spike, good entry
    if MORNING_OPEN <= current_time <= AFTERNOON_CLOSE:
        return "normal_trading"
    return "closed"

# Trading calendar cache — refreshed once per day
_cached_calendar: set[str] = set()
_cached_calendar_date: str = ""


def _is_trading_day_cached(d: date) -> bool:
    """Check trading day with daily-cached calendar (avoid per-tick API calls)."""
    global _cached_calendar, _cached_calendar_date
    today_str = str(d)
    # Only use cache if we have a valid (non-empty) calendar for today
    if today_str == _cached_calendar_date and _cached_calendar:
        return today_str in _cached_calendar
    # Refresh cache
    try:
        from src.data.sources.sina_client import SinaClient
        sc = SinaClient(cache_enabled=True)
        cal = sc.get_trade_calendar()
        if cal is not None and len(cal) > 0:
            _cached_calendar = set(cal.iloc[:, 0].astype(str))
    except Exception:
        pass
    _cached_calendar_date = today_str
    if not _cached_calendar:
        # Fallback: weekdays
        return d.weekday() < 5
    return today_str in _cached_calendar


class TradingDaemon:
    """Background daemon that runs continuously during market hours.

    Usage:
        daemon = TradingDaemon()
        daemon.start()  # Runs in background thread
        # ... app continues ...
        daemon.stop()
    """

    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._generation = 0                 # 线程代际: 冻结强制重建时自增, 旧线程据此退出
        self._status = {"status": "idle", "last_scan": None, "trades_today": 0,
                       "signals_today": 0, "lessons_today": 0, "market_open": False,
                       "hunter_mode": "defensive", "last_tick": None}
        self._risk_level = "normal"         # low/normal/high — set by pre-market
        # ⚠ 2026-09-23 移除「3 连亏 → 只卖不买」这条闩锁（U1 裁决 (a) 删掉）：
        #   它**从未触发过**（全仓日志 `PANIC CIRCUIT` 0 命中，带反向对照），
        #   且**结构上不可达** —— 需要 4~5 天活在同一个进程里，而实测最长寿命 ~17h，
        #   且自 2026-09-23 起**每日 08:00 必重启** ⇒ 那个前提永不成立。
        #   ⚠ **别和 `global_state.panic_mode` 搞混** —— 那是**广度恐慌**（`risk_manager`
        #     `check_market_breadth` 产出），同名但**是另一个对象**，仍活在 `:726` 那个检查里。
        #   见 docs/backlog-master-20260917.md P0-F / docs/decisions-pending-20260922.md U1。
        self._status_lock = threading.Lock()  # Protects _status across threads
        # ── A7/#75 修复: 协作停止信号 + 线程级重启预算 ────────────────────────
        # _stop_evt: force_restart 在 join 之前 set(), `_run` 循环检查它 → 旧线程能主动退出,
        #            而不是只靠 join 超时硬等(等不到就会开第二个交易线程 = 重复下单)。
        # _restart_*: 线程级重建必须有预算(冷却+窗口上限), 否则风暴无处收敛;
        #             预算耗尽 → _restart_exhausted → liveness 持续报 frozen → 交进程级。
        self._stop_evt = threading.Event()
        self._restart_history: list = []      # force_restart 时刻(预算窗口)
        self._restart_exhausted = False       # 线程级重建已放弃 → 交进程级
        self._leaked_threads = 0              # join 超时未能回收的线程数
        self._cached_stock_pool = []          # Cached stock pool (rebuild every 3 ticks)
        self._cached_etf_pool = []            # Cached ETF pool
        self._cached_hotspots = []            # Cached validator hotspots
        self._hot_pool = []                   # 涨停候选股(涨幅>=5%), 供 1 分钟采集细粒度
        self._pool_cache_tick = -1            # Tick counter when pools were last rebuilt
        self._tick_counter = 0                # Incremented each _execute_trading_cycle call (两账户共享)
        # ⚠ 每账户独立 tick, 专用于「是否全市场扫描」的判定。
        # 为什么不能用 _tick_counter: 它在 _execute_trading_cycle **内部**自增, 而一个
        # _tick() 里两个账户各调一次 → 计数器每 tick 加 2, 两账户各占一半奇偶。
        # 于是 `_tick_counter % 10 == 0` 只有其中一个账户能命中, 另一个**永远轮不到全扫**。
        # 更糟的是奇偶不稳定: 猎豹在 opening_volatile 被跳过(鳄鱼不跳), 开盘期跳过奇数次
        # 奇偶就翻转 → 「哪个账户能看见全市场」每天开盘时随机决定, 导致重放对账的
        # 真实基准逐日口径不一致(08-27: 猎豹 4 只 vs 鳄鱼 403 只)。
        self._acct_tick = {}                  # {portfolio_name: 该账户自己的 tick 序号}
        # B 级信号待升级队列, **必须按账户隔离**: 猎豹(5万投机)攒的 B 级
        # 不能被鳄鱼(50万稳健)在下一 tick 升级买入。见 _grade_signals。
        self._pending_b_signals = {}          # {portfolio_name: [B级信号]}
        self._hunter = HunterStrategy()       # 3-layer filter + aggressive/defensive auto-switch
        self._async_orders = None             # Lazy-loaded AsyncOrderManager
        self._news_gate = None                # Lazy-loaded NewsEventGate (盘中新闻事件闸门)

    @property
    def status(self) -> dict:
        """Thread-safe status snapshot."""
        with self._status_lock:
            return dict(self._status)

    def start(self):
        # 若线程已死(真崩溃后 _running 仍为 True 但 thread 已结束), 需重建线程而非直接 return。
        if self._running and self._thread is not None and self._thread.is_alive():
            return
        # ⭐ 总账 W52 ③（用户 2026-10-08 逐字裁：「启动时跑一次迁移」不算生产库写 ⇒ 纯代码改动）:
        #   把 pending_orders 的迁移(`ALTER … ADD COLUMN` 补 signal_id/strategy_name/retry_count)
        #   从「**盘中首次下单**时才惰性触发」提前到【daemon 启动那一刻】跑一次
        #   ⇒ ⛔ 不再依赖交易窗口(原缺陷: 若当日不下单, 迁移就一直不跑)。
        self._ensure_order_schema()
        self._running = True
        self._generation += 1
        gen = self._generation
        self._thread = threading.Thread(target=self._run, args=(gen,), daemon=True)
        self._thread.start()
        logger.info("Trading daemon started (gen=%d)", gen)

    def _ensure_order_schema(self):
        """⭐ 总账 W52 ③：启动时把订单表迁移跑一次（幂等），⛔ 失败不阻断 daemon 启动。

        ⚠ 与 `_run` 里那两处懒加载（`self._async_orders is None` ⇒ `AsyncOrderManager()`）
          **是同一个对象/同一段幂等 DDL**，故那两处守卫此后退化为空操作（行为不变）。
        ⚠ 用 `getattr` 而不是 `self._async_orders` —— 本类的测试桩 `_NoopDaemon`
          **刻意绕过 `__init__`**（`tests/test_daemon_liveness.py`），不会建这个字段。
        ⛔ 不持有 `_status_lock`：与既有两处赋值保持一致（该属性本就不是锁保护的）。
        """
        if getattr(self, "_async_orders", None) is not None:
            return
        from src.simulation.async_orders import AsyncOrderManager
        try:
            self._async_orders = AsyncOrderManager()
        except Exception as _e:   # noqa: BLE001 — ⛔ 不 raise：启动阶段不该被迁移异常拦住
            logger.warning("启动时 AsyncOrderManager 构造失败 ⇒ 迁移未跑(退回懒加载): %s", _e)

    def stop(self):
        self._running = False
        self._generation += 1                 # 使旧线程退出(即使已卡在循环内)
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Trading daemon stopped")

    RESTART_COOLDOWN = 300        # 两次线程级重建的最小间隔(秒)
    RESTART_MAX_IN_WINDOW = 5     # 窗口内最多重建次数
    RESTART_WINDOW = 1800         # 统计窗口(秒)

    def force_restart(self):
        """强制重建线程: 卡死线程 is_alive() 仍为 True, 常规 start() 会误判为健康而不重建。

        ⚠ 09-17 修 #75(用户评审抓出的**方案级缺陷**, 见 tests/test_force_restart_reclaim.py):
          ① **不再复位 last_tick** —— 旧实现 `last_tick=now` 把「冻结」从自己的心跳上抹掉,
             `/api/liveness` 与 watchdog 永远看不见反复冻结(08-31/09-03 各 25 分钟被掩盖)。
          ② **旧线程必须先真死**: set(_stop_evt) → join(5s) → **仍 alive 则拒绝重启并 return False**。
             旧实现直接丢引用 → 线程泄漏, 且两个线程可同时下单(**重复下单**)。
          ③ **重建必须有预算**(冷却 300s + 窗口内上限 5 次)。到顶置 _restart_exhausted,
             liveness 持续报 frozen → 交 watchdog 进程级 kill(唯一还奏效的层级)。
        """
        now = time.time()   # ⚠ 本模块是 `import time`(line 14), 不是 time_module
        with self._status_lock:
            hist = [t for t in self._restart_history if now - t < self.RESTART_WINDOW]
            if hist and now - hist[-1] < self.RESTART_COOLDOWN:
                logger.warning("force_restart skipped (cooldown %.0fs left)",
                               self.RESTART_COOLDOWN - (now - hist[-1]))
                return False
            if len(hist) >= self.RESTART_MAX_IN_WINDOW:
                self._restart_history = hist
                self._restart_exhausted = True
                logger.critical("force_restart EXHAUSTED (%d restarts in %ds) — "
                                "停止线程级重建, 等 watchdog 进程级重启",
                                len(hist), self.RESTART_WINDOW)
                return False
            self._restart_history = hist + [now]

        old = self._thread
        self._running = False
        self._generation += 1
        gen = self._generation
        if old is not None and old.is_alive():
            self._stop_evt.set()          # 协作停止: 先发信号, 再 join
            old.join(timeout=5)
            if old.is_alive():
                # ⚠ 回收失败 ⇒ **拒绝重启**。宁可继续报 frozen 交进程级,
                #    也绝不开第二个交易线程(那会双线程同时下单)。
                self._leaked_threads += 1
                self._running = True
                logger.error("force_restart 拒绝: 旧线程 %s 未在 5s 内退出 (leaked=%d) "
                             "—— 不开第二线程以免重复下单", old.name, self._leaked_threads)
                return False
        self._stop_evt.clear()            # 新线程用干净的信号
        self._running = True
        with self._status_lock:
            self._status["last_restart"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._status["restart_count"] = self._status.get("restart_count", 0) + 1
            self._status["leaked_threads"] = self._leaked_threads
            n = self._status["restart_count"]
        # ⚠ last_tick 绝不在这里写 —— 见 docstring ①
        self._thread = threading.Thread(target=self._run, args=(gen,), daemon=True)
        self._thread.start()
        logger.warning("Trading daemon force-restarted (gen=%d, restart_count=%d)", gen, n)
        return True

    def _run(self, gen):
        """Main daemon loop with self-healing and dynamic intervals."""
        crash_count = 0
        while self._running and not self._stop_evt.is_set() and gen == self._generation:
            try:
                self._tick()
                crash_count = 0  # Reset on success
            except Exception as e:
                crash_count += 1
                logger.error("Daemon tick error (#%d): %s", crash_count, e)
                if crash_count > 10:
                    logger.critical("Daemon: 10 consecutive crashes — pausing 5min")
                    time.sleep(300)
                    crash_count = 0
            # Dynamic interval based on session
            current_t = datetime.now().time()
            if (MORNING_OPEN <= current_t <= dt_time(10, 0) or
                dt_time(14, 30) <= current_t <= AFTERNOON_CLOSE):
                time.sleep(SCAN_INTERVAL_ACTIVE)  # 45s active
            elif (dt_time(9, 25) <= current_t < MORNING_OPEN or
                  AFTERNOON_CLOSE < current_t <= dt_time(15, 5)):
                time.sleep(10)  # 10s near open/close — fast recovery
            elif MORNING_OPEN <= current_t <= AFTERNOON_CLOSE:
                time.sleep(SCAN_INTERVAL)  # 60s normal trading
            else:
                time.sleep(120)  # 2min when truly closed

    def _pre_trade_risk_gate(self) -> Optional[str]:
        """`_tick` 的入场风控闸：返回 `None` ⇒ 放行；返回字符串 ⇒ 调用方写进 `status` 并早退。

        ⭐ `T7` 残余接线（2026-10-07 · `docs/anchor/MECH-FROZEN.md` 第四次解冻 S1）：
        ① **补写者**：`RiskManager.check_market_breadth` 是 `global_state.panic_mode` 的
           **唯一**写者（它自己的 docstring 逐字自陈「唯一写者 + **双向**写」），而此前
           **零生产调用者** ⇒ 本处与 `hunter_strategy.assess_mode` 两个读者分支**恒死**。
           此处**每自然日**调一次（⛔ 不是每 tick）。
        ② **改顺序**：原顺序是「`panic`/`safe` 早退」在前、`_check_all_stop_loss()` 在 `_tick`
           **最末尾** ⇒ ⚠ **恐慌日 / 安全日会把保护性退出（止损·止盈·T+3 平仓）一起冻掉**。
           本仓对「降险退出不该被风控闸挡」的定式**两处**都写着
           （`_execute_trading_cycle` 的回撤熔断逐字「只挡买入(卖出降险放行)」；
           `orchestrator.safe_mode` 逐字自称「only allow SELL/平仓」）⇒
           ⭐ 保护性退出提到**早退之前**，风控闸从此只停「新开仓与常规交易」。
        ⚠ 原先写在 `_tick` 末尾的那次 `_check_all_stop_loss()` **已删**（⛔ 别再加回去，会跑两遍）。
        ⚠ 抽成函数（⛔ 不是内联）的原因：这条**顺序**必须能被测出来
          （准则「接线 ≠ 生效」），而它只有在**函数**上才测得到。
        """
        # ── ① 写者：每自然日一次 ──
        # ⚠ 先落日期再调用 ⇒ 失败**不会**退化成「每 60s 重试一次」的风暴；而失败**不静默**
        #   （→ `warning`），成功留一行 INFO ⇒ 「接了线没跑」/「跑了没触发」/「链路生效」
        #   三态可区分。
        # ⚠⚠ 2026-10-30 订正：上面那句「三态可区分」**原来是不成立的** ——
        #   `check_market_breadth` 自己吞异常并返回 `panic=False`，所以这里的 `except`
        #   几乎打不到，而「正常未触发 / 数据不足 / 内部异常」三者在日志里**逐字相同**
        #   （都是 `panic_mode=False`）。⇒ 现在把 `n_days` 与 `error` 一起打出来，
        #   并对「降级」与「数据不足」各补一条 warning。
        today_key = date.today().isoformat()
        if getattr(self, "_last_breadth_check_date", None) != today_key:
            self._last_breadth_check_date = today_key
            try:
                from src.agent.risk_manager import RiskManager
                from src.utils.global_state import global_state
                # ⚠ `or {}`：若写者返回 None/非 dict（旧实现或桩），⛔ 不许把风控闸打挂 ——
                #   但也不许静默：下面会把 n_days 打成 None 并落一条「数据不足」warning。
                _bi = RiskManager.check_market_breadth()
                if not isinstance(_bi, dict):
                    _bi = {}
                logger.info(
                    "market breadth checked: panic_mode=%s n_days=%s up_ratio=%s days_below=%s err=%s",
                    global_state.panic_mode, _bi.get('n_days'), _bi.get('up_ratio'),
                    _bi.get('days_below_20'), _bi.get('error'))
                if _bi.get('error'):
                    logger.warning("market breadth check degraded（⛔ 非静默）: %s", _bi['error'])
                elif (_bi.get('n_days') or 0) < 2:
                    logger.warning(
                        "market breadth check has insufficient data（⛔ 非静默）: n_days=%s",
                        _bi.get('n_days'))
            except Exception as e:
                logger.warning("market breadth check failed（⛔ 非静默）: %s", e)

        # ── ② 保护性退出优先于任何风控闸（见 docstring ②）──
        self._check_all_stop_loss()

        # ── ③ 风控闸：只停常规交易 ──
        try:
            from src.utils.global_state import global_state
            if global_state.panic_mode:
                logger.warning("PANIC MODE: market breadth < 20% for 2+ days — daemon frozen")
                return "panic_mode_blocked"
            if global_state.safe_mode:
                logger.warning("GlobalState safe_mode active — daemon (hunter) skipping execution")
                return "safe_mode_blocked"
        except Exception:
            pass
        return None

    def _tick(self):
        """Single daemon tick with self-healing for stale state."""
        gen_at_entry = self._generation  # 进入时代际, 供阻塞 I/O 后校验(防 stale tick 幽灵单)
        # ⭐⭐ 账本 `T-5`／`H2`／`#35`（2026-10-01）：维护 `status_since` = 「`status` 变成【现在这个值】的时刻」。
        #   ⚠ **为什么在这一处观察、⛔ 不去那 12 个写点上各写一次**：`self._status["status"] = X` 在
        #     本文件里有 **12 处**（`:458/462/479/482/484/486/488/490/616/626/738/742`）⇒ ⚠ 逐处加时间戳
        #     必然漏（准则 17：**半个修复比没有修复更误导**）；⭐ 而本处是**每 tick 必经的唯一入口**
        #     （`:422` 调 `_tick`）⇒ 一处覆盖全部 ✓
        #   ⭐ 语义与精度：本处看到的是【上一次 tick 结束时】的 status ⇒ ⭐ **滞后 ≤ 1 tick**
        #     （`SCAN_INTERVAL` 60s）—— 而它的**唯一消费者**（健康评分那条 −15，见 `web_server.py`
        #     的 `daemon_unscanned_is_abnormal`）用的是 **600s 宽限期** ⇒ 60s 的滞后不影响判据 ✓
        #   ⚠ 已知边界（照实）：⭐ 若某个 status 值**在两次 tick 之间变了又变回**，本处会**看不见**
        #     —— ⚠ 对 `"trading"` 这种**盘中粘性状态**无影响；⛔ 对瞬时态则不保证 ✓
        _st = self._status.get("status")
        if _st != getattr(self, "_status_seen", object()):
            self._status["status_since"] = time.time()
            self._status_seen = _st
        now = datetime.now()
        today = now.date()
        current_time = now.time()
        # 心跳: 每 tick 起始更新, 供健康监控检测「卡死」(is_alive 仍 True 但已不推进)。
        self._status["last_tick"] = now.strftime("%Y-%m-%d %H:%M:%S")

        # Self-heal: if status is stale from yesterday, reset immediately
        if self._status.get("status") == "market_closed":
            if (MORNING_OPEN <= current_time <= AFTERNOON_CLOSE and
                self._is_trading_day(today)):
                logger.info("Daemon self-healing: market open, resetting from stale closed state")
                self._status["status"] = "recovering"

        # Check if trading day (cached — no per-tick API call)
        if not _is_trading_day_cached(today):
            self._status["status"] = "non_trading_day"
            self._status["market_open"] = False
            return

        # Check if market is open
        market_open = (
            (MORNING_OPEN <= current_time <= MORNING_CLOSE) or
            (AFTERNOON_OPEN <= current_time <= CLOSING_AUCTION_START)  # 14:57-15:00 收盘集合竞价不连续竞价
        )

        # Call auction period — no trading during auction
        in_auction = (CALL_AUCTION_START <= current_time <= CALL_AUCTION_END)

        self._status["market_open"] = market_open

        if not market_open:
            if in_auction:
                self._status["status"] = "call_auction"
            elif current_time < MORNING_OPEN:
                if current_time >= dt_time(9, 25):
                    self._status["status"] = "pre_market_waking"  # About to open
                else:
                    self._status["status"] = "pre_market"
            elif MORNING_CLOSE < current_time < AFTERNOON_OPEN:
                self._status["status"] = "lunch_break"
            elif current_time > AFTERNOON_CLOSE:
                self._status["status"] = "market_closed"
            else:
                self._status["status"] = "out_of_hours"
            return

        # ── Daily rollover: reset frequency counters ──
        if not hasattr(self, '_last_trade_date') or self._last_trade_date < today:
            self._last_trade_date = today
            if hasattr(self, '_freq_engine'):
                self._freq_engine.reset_daily()
            # 重置每日交易/信号计数。此前只在 __init__ 归零，导致 trades_today 跨日累计，
            # 下游 ">=3 笔即 break" 变成"生命周期累计 3 笔后永久触发日上限"。
            self._status["trades_today"] = 0
            self._status["signals_today"] = 0

        # ── Purge expired blacklist entries ──
        from src.utils.module_state import module_state
        module_state.purge_blacklist()

        # ── HunterStrategy: assess mode + time window ──
        self._hunter.assess_mode(force=(self._tick_counter % 30 == 0))  # Re-check every 30 ticks
        hunter_mode = self._hunter.mode
        self._status["hunter_mode"] = hunter_mode
        # 观测态(record-only 接线): 暴露「是否满足进攻条件」, 供 dashboard/回测
        try:
            self._status["hunter_assess"] = dict(self._hunter._last_assess)
            self._status["hunter_would_be_aggressive"] = self._hunter._would_be_aggressive
        except Exception:
            pass
        # #168 修(09-18): **暴露「交易窗口」** —— 否则外部只能看到 `hunter_idle_defensive`
        # 这一个字符串，会把它误读成故障。实测：猎豹被永久锁在 defensive
        # （`hunter_strategy.py:112` 注释「`_set_aggressive` 是死代码」），而 defensive 的
        # 窗口只有 `09:30-10:00` + `14:30-15:00`（每天 1 小时）⇒ 10:00-14:30 之间
        # `is_trading_window` 恒 False、`_tick` 在 :524-527 **静默 return**。
        # 当天我就据此误报过「扫描停摆 3 小时 / 生产问题」（实际是设计）。
        # 暴露窗口 + 下一个窗口倒计时，让任何人一眼看出「是在窗口外，不是坏了」。
        try:
            _p = getattr(self._hunter, "params", None) or self._hunter._params
            _mw, _aw = _p["morning_window"], _p["afternoon_window"]
            self._status["hunter_window"] = (
                f"{_mw[0].strftime('%H:%M')}-{_mw[1].strftime('%H:%M')} / "
                f"{_aw[0].strftime('%H:%M')}-{_aw[1].strftime('%H:%M')}")
            self._status["hunter_next_window_in_min"] = int(
                round(self._hunter.next_window_in(current_time) / 60.0))
        except Exception:
            pass

        # ALWAYS collect minute data when market is open (regardless of session)
        # 必须在 is_trading_window 早退之前: 否则 defensive 窗口外(如 10:00-14:30)
        # 会整个跳过分钟采集, 造成分钟断层(08-24 根因)。
        # 09-03 开盘冻结根治: get_stock_quotes 同步无超时(Sina 慢时曾卡 21 分钟, 08-25 事故),
        # 在主循环里阻塞心跳 last_tick → health_monitor 反复 force_restart 死循环(开盘 5 次)。
        # 改为后台线程采集(与 _collect_full_universe 同一模式), 主循环不再被阻塞 I/O 卡死。
        try:
            _t = time.time()
            _th = getattr(self, '_core_minute_th', None)
            # ⚠ 2026-09-21 修（实锤：全宇宙那处同款守卫导致盘中采集停了 91 分钟且无声）：
            #   原条件只有 `not _th.is_alive()` ⇒ **一个「卡住但活着」的线程会把此后每一轮都挡掉，
            #   永久且静默**。而 `get_stock_quotes` 无硬超时（见本文件 08-25 事故注释：曾卡 21 分钟）。
            #   ⇒ 增加"存活超时"判据：活着**超过 STUCK_AFTER 秒**即判卡死，换一个新线程。
            #   ⚠ 并发写安全：`minute_bars` 主键是 `(code, timestamp)` + `INSERT OR REPLACE` **幂等**
            #     （已实测建表语句，不是推断）。旧线程若日后恢复，写的也是它自己的 minute_key，不产生脏数据。
            _stuck = (_th is not None and _th.is_alive()
                      and _t - getattr(self, '_core_minute_start_ts', _t) > 180)
            if (not hasattr(self, '_last_core_minute_ts') or _t - self._last_core_minute_ts >= 30) \
                    and (_th is None or not _th.is_alive() or _stuck):
                if _stuck:
                    logger.warning(
                        "核心股分钟采集线程已存活 %.0fs 仍未结束 ⇒ **判定卡死，换新线程**"
                        "（旧线程可能卡在无超时的 get_stock_quotes）",
                        _t - getattr(self, '_core_minute_start_ts', _t))
                self._last_core_minute_ts = _t
                self._core_minute_start_ts = _t
                self._core_minute_th = threading.Thread(
                    target=self._collect_core_minute, daemon=True)
                self._core_minute_th.start()
        except Exception as e:      # ⚠ 原来是 `except Exception: pass` —— 静默吞掉
            logger.warning("核心股分钟采集线程启动失败: %s", e, exc_info=True)

        # ── 阻塞 I/O 后重校验: get_stock_quotes 同步无超时, 可能卡数分钟。 ──
        # 08-25 事故: daemon 尾盘(14:56)卡在 get_stock_quotes 约 21 分钟, health_monitor
        # force_restart 后旧线程恢复仍跑完本 tick, 用 stale 的 14:56 时间/会话/旧价在
        # 15:17 收盘后给鳄鱼下了一笔幽灵买单。此处重取时间 + 校验代际, 防 stale tick 复发。
        if gen_at_entry != self._generation:
            logger.warning("Tick aborted: generation changed during tick (force-restart)")
            return
        _fresh = datetime.now()
        current_time = _fresh.time()
        today = _fresh.date()
        # 与原 market_open 守卫同一口径(9:30-11:30 / 13:00-14:57), 午休/集合竞价/收盘后均丢弃
        _market_open = (
            (MORNING_OPEN <= current_time <= MORNING_CLOSE) or
            (AFTERNOON_OPEN <= current_time <= CLOSING_AUCTION_START)
        )
        if not _market_open:
            return  # 已收盘/午休/盘前, 丢弃 stale tick

        # ── 全宇宙分钟采集(独立于扫描池, 每5分钟一次, 后台线程不阻塞) ──
        # 修复 08-10 后分钟采集断层: collect_snapshot 只采扫描池(核心股+Top15ETF),
        # 全宇宙要靠这里定期补。每 5 分钟一次, 后台线程跑(~27s/137请求), 不阻塞主循环。
        try:
            _t = time.time()
            _th = getattr(self, '_full_minute_th', None)
            # ⚠ 2026-09-21 修。**这是今天那次事故的现场**：
            #   09-21 11:29 起全宇宙帧彻底停止，而 daemon 本身活着（/api/liveness frozen=false）。
            #   根因就是下一行的原判据 `not _th.is_alive()`：那个采集线程卡住了但**仍然活着**
            #   ⇒ 此后每一轮 `_tick` 都跳过启动，**永久且无声**（重启 web_server 后 13:00 立刻恢复，已实测）。
            #   ⇒ 与上面核心股那处同款修法：存活超过 STUCK_AFTER 秒即判卡死并换新线程。
            #   ⚠ 并发写安全：主键 `(code, timestamp)` + `INSERT OR REPLACE` 幂等（已实测建表语句）。
            _stuck = (_th is not None and _th.is_alive()
                      and _t - getattr(self, '_full_minute_start_ts', _t) > 900)
            if (not hasattr(self, '_last_full_minute_ts') or _t - self._last_full_minute_ts >= 300) \
                    and (_th is None or not _th.is_alive() or _stuck):
                if _stuck:
                    logger.warning(
                        "全宇宙分钟采集线程已存活 %.0fs 仍未结束 ⇒ **判定卡死，换新线程**"
                        "（旧线程可能卡在无超时的 get_stock_quotes；11:29 那次就是这样停的）",
                        _t - getattr(self, '_full_minute_start_ts', _t))
                self._last_full_minute_ts = _t
                self._full_minute_start_ts = _t
                self._full_minute_th = threading.Thread(
                    target=self._collect_full_universe, daemon=True)
                self._full_minute_th.start()
        except Exception as e:      # ⚠ 原来是 `except Exception: pass` —— 静默吞掉
            logger.warning("全宇宙分钟采集线程启动失败: %s", e, exc_info=True)

        in_window = self._hunter.is_trading_window(current_time)
        if not in_window:
            self._status["status"] = f"hunter_idle_{hunter_mode}"
            return

        # ── Force liquidation at 14:50 for hunter (stocks only, not ETFs) ──
        if self._should_force_liquidate(current_time, today):
            self._force_liquidate_hunter()
            self._liquidated_today = today

        # Market is open — assess environment + execute
        session = _detect_session(current_time)
        self._status["status"] = "trading"
        self._status["session"] = session

        # ── 隔夜跳空检查(每天开盘窗口一次, 方案二) ──
        if not hasattr(self, '_overnight_gap_checked') or self._overnight_gap_checked != today:
            self._overnight_gap_checked = today
            if self._in_overnight_gap_window(current_time):
                try:
                    self._check_overnight_gap()
                except Exception:
                    pass

        # ── 异步订单撮合(动态限价单/分批入场/信号后验证) ──
        try:
            if self._async_orders is None:
                from src.simulation.async_orders import AsyncOrderManager
                self._async_orders = AsyncOrderManager()
            self._async_orders.process_pending_auto()
        except Exception:
            pass

        # ── Dynamic Position Pruning (every 15 min) ──
        if int(time.time()) % 900 < SCAN_INTERVAL:
            try:
                self._auto_prune_positions()
            except Exception:
                pass

        # ── P1+P2: Futures + Macro + Margin sentiment → dynamic position sizing ──
        try:
            from src.data.futures import get_futures_basis
            fb = get_futures_basis()
            fut_sent = fb.get_sentiment_summary()
            if fut_sent["sentiment"] == "bearish" and fut_sent["score"] <= -2:
                self._risk_level = "high"

            from src.data.macro import get_macro_monitor
            mm = get_macro_monitor()
            macro = mm.get_macro_score()
            self._status["macro_multiplier"] = macro["position_multiplier"]
            self._status["macro_sentiment"] = macro["sentiment"]

            # ── 政策→仓位乘数 (岔口2): 盘前/盘中实时 extract_policy_event + 滚动5日净额 ──
            try:
                from src.data.policy_position import get_policy_multiplier
                self._status["policy_multiplier"] = get_policy_multiplier()
            except Exception:
                pass  # 政策信号失败不阻断宏观/其余链路

            # ── 融资融券杠杆情绪 (北向消失后的替代指标) ──
            from src.data.margin_fetcher import get_margin_fetcher
            mf = get_margin_fetcher()
            margin_change = mf.get_margin_change(5)
            self._status["margin_change_5d"] = margin_change
            if margin_change < -1.0:
                self._risk_level = "high"  # 杠杆资金大幅撤退 → 风险升高
                logger.warning("Margin balance declining %.2f%% — leverage retreat", margin_change)

            # ── 隔夜外盘联动 (A50/CNH/金龙, 预判开盘情绪) ──
            from src.data.overnight import fetch_overnight_sentiment
            overnight = fetch_overnight_sentiment()
            self._status["overnight_sentiment"] = overnight["sentiment"]
            self._status["overnight_score"] = overnight["score"]
            self._status["a50_change"] = overnight["a50_change"]

            # ── 限售解禁风险 (防踩雷: 持仓股近期解禁则标记) ──
            from src.data.unlock_fetcher import get_unlock_fetcher
            uf = get_unlock_fetcher()
            held_syms = []
            try:
                from src.simulation.portfolio import PaperPortfolio
                for pn in ["main_paper", "portfolio_2"]:
                    with PaperPortfolio(use_sqlite3=True, name=pn) as pf:
                        for pos in pf.get_active_positions():
                            held_syms.append(pos["symbol"] if isinstance(pos, dict) else pos.symbol)
            except Exception:
                pass
            unlock_risks = uf.check_portfolio_risk(held_syms, days=14)
            if unlock_risks:
                self._status["unlock_risk"] = len(unlock_risks)
                logger.warning("持仓解禁风险: %d 只近期解禁", len(unlock_risks))
                # ── 解禁联动减仓(方案五): 大额解禁持仓减仓50% ──
                for risk in unlock_risks:
                    try:
                        self._reduce_unlock_risk(risk["symbol"])
                    except Exception:
                        pass
            else:
                self._status["unlock_risk"] = 0

            # ── 股东减持公告 (防踩雷: 持仓股近期减持预披露 → 强制清仓) ──
            from src.data.reduction_fetcher import get_reduction_fetcher
            rf = get_reduction_fetcher()
            red_risks = rf.check_portfolio_risk(held_syms, days=7)
            if red_risks:
                self._status["reduction_risk"] = len(red_risks)
                logger.warning("持仓减持风险: %d 只近期减持公告", len(red_risks))
                for risk in red_risks:
                    try:
                        self._clear_reduction_risk(risk["symbol"])
                    except Exception:
                        pass
            else:
                self._status["reduction_risk"] = 0
        except Exception:
            pass

        # ── Check GlobalState safe_mode + panic_mode before trading (#8) ──
        #   ⚠ 2026-10-07（`T7` 残余接线）：本段抽成 `_pre_trade_risk_gate()` —— 它内含两件事：
        #     补 `panic_mode` 的生产写者 + 「保护性退出优先于早退」。见该函数的 docstring。
        _gate = self._pre_trade_risk_gate()
        if _gate:
            self._status["status"] = _gate
            return
        # ── Risk level from pre-market: high → conservative sizing ──
        if self._risk_level == "high":
            self._status["risk_level"] = "high"

        # Dynamic frequency check (every 5 minutes — not every tick)
        if not hasattr(self, '_freq_engine'):
            from src.agent.frequency_engine import FrequencyEngine
            self._freq_engine = FrequencyEngine()
        if int(time.time()) % 300 < SCAN_INTERVAL:  # Once per 5 min
            try:
                env = self._freq_engine.assess_environment()
                self._status["frequency_mode"] = env.get("frequency_mode", "?")
                self._status["position_multiplier"] = env.get("position_multiplier", 1.0)
            except Exception:
                pass

        # SCAN] {datetime.now().strftime('%H:%M:%S')} pre-execute", file=sys.stderr)
        # ── Hunter liquidity + holding-time guard ──
        if session in ("normal_trading", "closing_rush", "morning_close"):
            try:
                from src.simulation.portfolio import PaperPortfolio
                with PaperPortfolio(use_sqlite3=True, name="main_paper") as pf:
                    cash_ratio = pf.cash / max(pf.total_value, 1)
                    if cash_ratio < 0.20:
                        logger.info("Hunter liquidity low (%.0f%%), skipping new trades", cash_ratio*100)
                    else:
                        # Force-reduce positions held > 7 days
                        for pos in pf.get_active_positions():
                            days = pos.holding_days or 0
                            if days > 7 and pos.total_qty and pos.total_qty >= 200:
                                reduce_qty = int(pos.total_qty * 0.5 / 100) * 100
                                if reduce_qty >= 100:
                                    try:
                                        from src.simulation.paper_broker import PaperBroker
                                        broker = PaperBroker(pf)
                                        sell_price = pos.current_price or pos.avg_cost or 0
                                        result = broker.place_order(symbol=pos.symbol, direction="SELL",
                                            quantity=reduce_qty, order_type="MARKET",
                                            limit_price=sell_price,
                                            notes=f"Force-reduce: held {days}d > 7d")
                                        if result.get("success"):
                                            self._status["trades_today"] += 1
                                            self._record_trade_memory(pos.symbol, "SELL", "risk_control",
                                                f"Force-reduce: held {days}d > 7d", sell_price, reduce_qty,
                                                portfolio_name=pn)
                                            logger.info("Force-reduce %s: %d股@%.2f (held %dd)", pos.symbol, reduce_qty, sell_price, days)
                                    except Exception:
                                        pass
            except Exception:
                pass
            self._execute_trading_cycle(today, session, "main_paper", gen_at_entry)

        # Large account: trade on ALL sessions including opening_volatile
        # (50万 capital can handle opening volatility with proper risk sizing)
        self._execute_trading_cycle(today, session, "portfolio_2", gen_at_entry)

        # Random exploration (机制5): 5% chance on small account
        try:
            import random as _random
            if _random.random() < 0.05:
                from src.simulation.dual_portfolio import DualPortfolioManager
                dpm = DualPortfolioManager()
                import sqlite3 as _sql
                from src.utils.config_loader import get_data_dir
                # ⭐⭐ 2026-09-27（新立项）：**原为 `SELECT code FROM stocks LIMIT 500`（无 ORDER BY）** ——
                #   ⚠ SQLite 无 `ORDER BY` 时按 rowid 顺序 ⇒ ⭐ **取到的永远是同一批 500 只**
                #   ⇒ `random_exploration_signal` 里面的 `random.choice(symbols)` 只在那 500 只里抽
                #   ⇒ ⚠ **而它自己的 docstring 逐字自称「the 'vaccine' against over-fitting」**
                #   ⇒ ⛔ **疫苗只覆盖 500/8617 ≈ 5.8% 的宇宙（94% 盲区）**。
                #   ✅ 修法 = **传【全量】让 `random.choice` 自己抽**（⛔ 不是在这儿再抽一次 ——
                #      ⚠ 那会把「随机」分成两段、且让池子大小隐式决定中签概率）。
                _c = _sql.connect(str(get_data_dir() / "database" / "market_data.db"), timeout=30)
                all_codes = [r[0] for r in _c.execute("SELECT code FROM stocks").fetchall()]
                _c.close()
                random_signal = dpm.random_exploration_signal(all_codes)
                if random_signal:
                    # ⚠ 这里**只记录、不下单**（⚠ 与 `:813` 原注释「Execute inline」不符 —— 原注释
                    #   是**关于意图的描述**，⛔ 而代码从来没有执行过）。⭐ 要有意保留「只记录」的话，
                    #   应把它写成【显式】的（⚠ 现在这句注释已改成与代码一致）。
                    logger.info("Random exploration(仅记录, 未下单): %s",
                                random_signal.get("symbol", "?"))
        except Exception as e:
            # ⚠ 原为裸 `pass`（静默）⇒ ⭐ 同 `#131` 形状：**失败与「本来就没信号」不可区分**。
            logger.warning("随机探索信号生成失败（⛔ 原为静默）: %s", e)

        # ⚠ 止损**已上移**进 `_pre_trade_risk_gate()`（2026-10-07，`T7` 残余接线）：
        #   它必须**优先于** panic/safe 早退，否则恐慌/安全日连保护性退出一起被冻掉。
        #   ⛔ 别再在这里补一次（会跑两遍）。

    def _execute_trading_cycle(self, today: date, session: str = "normal_trading",
                               portfolio_name: str = "main_paper",
                               gen_at_entry: int = None):
        """Execute one trading scan on a specific portfolio with risk-based sizing.

        `gen_at_entry`: 调用方进入 cycle 时的代际。`None` ⇒ 以**本函数进入时**为基线
        (⛔ 不是「关闭校验」—— 走缺省值的调用者同样受校验, 只是基线偏后)。
        """
        # ── E2 / #82 (2026-10-02): 代际基线自捕获 ──
        #   `_tick` 显式传它的 `gen_at_entry`(:446)进来 ⇒ 覆盖范围自【tick 入口】起算;
        #   走缺省值的调用者(如仓根 `audit_final.py`) ⇒ 下界是【本函数入口】,
        #   仍挡得住 cycle 内部的 force_restart。
        if gen_at_entry is None:
            gen_at_entry = self._generation
        # CYCLE] {datetime.now().strftime('%H:%M:%S')} {portfolio_name} start", file=sys.stderr)
        t0 = time.time()

        # ── CRITICAL FIX #10: FrequencyEngine daily trade limits ──
        try:
            if not hasattr(self, '_freq_engine'):
                from src.agent.frequency_engine import FrequencyEngine
                self._freq_engine = FrequencyEngine()
            import sqlite3 as _sql
            _pc = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            try:
                _pid = _pc.execute("SELECT id FROM sim_portfolios WHERE name=?",
                                   (portfolio_name,)).fetchone()
                n_positions = _pc.execute(
                    "SELECT COUNT(*) FROM sim_positions WHERE portfolio_id=? AND total_qty>0",
                    (_pid[0],)).fetchone()[0] if _pid else 0
            finally:
                _pc.close()
            # account 须传 "main_paper"/"portfolio_2"(should_trade 据此区分探索者/验证者),
            # 键名是 "approved"(此前 "can_trade" 不匹配 → 频率闸门永远放行)。
            # signal_confidence 传 0.9: 频率闸门只负责"日上限+持仓饱和", 个股 conf 门槛
            # 由信号层 _calc_confidence 处理, 不应在此用写死的 0.5 误拒。
            result = self._freq_engine.should_trade(
                signal_confidence=0.9, account=portfolio_name, current_positions=n_positions)
            if not result.get("approved", True):
                logger.info("频率闸门拒绝 %s: %s", portfolio_name, result.get("reason", ""))
                return
        except Exception:
            pass

        try:
            from src.data.sources.sina_client import SinaClient
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            from src.simulation.fee_calculator import calculate_total_fee
            from src.simulation.constraints import (
                check_t1_constraint, check_price_limit, check_circuit_breaker,
                check_st_stock, check_board_lot,
            )

            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            # Graded scanning: core scan (positions) every tick, full scan every N ticks
            self._tick_counter += 1
            # 全扫判定走每账户独立计数器(见 __init__ 中 _acct_tick 的说明), 保证两个账户
            # 都能每 10 个「自己的」tick 全扫一次。相位错开半个周期(猎豹 %10==5、鳄鱼 %10==0),
            # 避免同一 tick 内两账户同时发 3 批请求。
            # 请求量: 全扫 = 750/250 = 3 批, 每账户每 10 分钟一次 → 均摊 +0.3 次/分钟,
            # 远低于反爬红线(200 次/分钟)。
            _at = self._acct_tick.get(portfolio_name, 0) + 1
            self._acct_tick[portfolio_name] = _at
            _full_phase = 0 if portfolio_name == "portfolio_2" else FULL_SCAN_EVERY_N // 2
            _is_full_scan = (_at % FULL_SCAN_EVERY_N) == _full_phase

            import sqlite3 as _sql
            _db = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            if _is_full_scan:
                # Full scan: rotating 750-stock batches
                # ⚠ 必须排退市票: 原 SQL 无过滤, 全表 99 只已标退市的票天天进扫描宇宙,
                #   Sina 取不到价 → chg=-100% → 伪造顶格卖出信号(见下方 anomaly 守卫)。
                #   COUNT 与 SELECT 的 WHERE 必须**完全一致**, 否则 num_batches 与实际行数
                #   不匹配, 轮转 offset 会漂移/越界导致某几批永远扫不到。
                # 北交所(43/83/87/88/92 开头)显式排除 —— 下方候选池 SQL 一直写着
                # NOT LIKE '8%' AND NOT LIKE '4%', 即设计上就不做北交所; 但轮转 SQL 漏了这条,
                # 之前是靠 num_batches 整除截断「碰巧」把它们切掉的。意图要写明, 不能靠 bug 实现。
                _alive = ("WHERE (delist_date IS NULL OR delist_date = '') "
                          "AND code NOT LIKE '4%' AND code NOT LIKE '8%' AND code NOT LIKE '92%'")
                total = _db.execute(f"SELECT COUNT(*) FROM stocks {_alive}").fetchone()[0]
                # ⚠ ceil 而非整除: total//MAX_SYMBOLS 会把尾批截掉, 实测漏 443 只
                # (340 北交所 + 102 科创板 688660~), 其中 103 只 08-27 成交额>1000万,
                # 即「够格交易但扫描器从没见过」。整除截断 = 静默丢失宇宙尾部。
                num_batches = max(1, -(-total // MAX_SYMBOLS))
                # 轮转序号也走每账户计数器, 否则两账户共用 _tick_counter 会各自跳批,
                # 每个账户实际只能看到宇宙的一半。
                offset = (_at // FULL_SCAN_EVERY_N) % num_batches * MAX_SYMBOLS
                symbols = [r[0] for r in _db.execute(
                    f"SELECT code FROM stocks {_alive} ORDER BY code LIMIT ? OFFSET ?",
                    (MAX_SYMBOLS, offset)).fetchall()]
            else:
                # Core scan: positions + Hunter activity pool
                portfolio_symbols = set()
                try:
                    for pn in ["main_paper", "portfolio_2"]:
                        with PaperPortfolio(use_sqlite3=True, name=pn) as pf:
                            for pos in pf.get_active_positions():
                                portfolio_symbols.add(pos["symbol"] if isinstance(pos,dict) else pos.symbol)
                except Exception:
                    pass
                # Add Hunter activity pool (Top60 by activity score)
                try:
                    activity_pool = self._hunter.build_activity_pool(self._tick_counter)
                    portfolio_symbols.update(activity_pool)
                except Exception:
                    pass
                # Stock + ETF pools: 独立构建(每3 tick 刷新, 不受 activity_pool 数量影响)
                if self._tick_counter - self._pool_cache_tick >= 3:
                    try:
                        import sqlite3 as _sql
                        _dc = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                        self._cached_stock_pool = [r[0] for r in _dc.execute(
                            "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
                            "AND close>0 AND amount>10000000 "
                            "AND code NOT LIKE '1%' AND code NOT LIKE '5%' "
                            "AND code NOT LIKE '92%' "
                            "AND code NOT LIKE '8%' ORDER BY amount DESC LIMIT 50").fetchall()]
                        self._cached_etf_pool = [r[0] for r in _dc.execute(
                            "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
                            "AND close>0 AND amount>5000000 "
                            "AND (code LIKE '51%' OR code LIKE '15%' OR code LIKE '58%') "
                            "AND code NOT LIKE '511%' ORDER BY amount DESC LIMIT 15").fetchall()]
                        _dc.close()
                        self._pool_cache_tick = self._tick_counter
                    except Exception:
                        self._cached_stock_pool = ["000001","600519","300750","000725","688981","603259"]
                        self._cached_etf_pool = []
                portfolio_symbols.update(self._cached_stock_pool)
                portfolio_symbols.update(self._cached_etf_pool)
                symbols = list(portfolio_symbols)[:self._hunter.params["pool_size"]]
            # 注入池: 热点/新闻票**单独收集**, 不直接并进 symbols。
            # 原因见下面组批处的注释 —— 并进去会被 min(,MAX_SYMBOLS) 随机截掉,
            # 把 750 轮转刚建立的「10 批覆盖全市场」保证当场作废。
            _inject: list[str] = []
            # Full scan: inject cached hotspots (rebuild every 3 ticks)
            # 必须与上面用同一个 _is_full_scan —— 早先这里重复写了一遍 %FULL_SCAN_EVERY_N,
            # 两处判定一旦不同步, 会出现「走了全扫分支却不注入热点」或反之。
            if _is_full_scan:
                try:
                    if self._tick_counter - self._pool_cache_tick >= 3:
                        import sqlite3 as _sql2
                        _dc2 = _sql2.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                        self._cached_hotspots = [r[0] for r in _dc2.execute(
                            "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
                            "AND close>0 AND amount>10000000 "
                            "AND code NOT LIKE '8%' AND code NOT LIKE '4%' "
                            "AND code NOT LIKE '92%' "
                            "ORDER BY amount DESC LIMIT 80").fetchall()]
                        _dc2.close()
                    if self._cached_hotspots:
                        _inject += self._cached_hotspots
                except Exception: pass
            _db.close()

            # ── 新闻事件闸门: 采盘中电报→观察池, 候选股票纳入本次扫描(行情确认前置) ──
            try:
                if self._news_gate is None:
                    from src.agent.news_event_gate import NewsEventGate
                    self._news_gate = NewsEventGate()
                self._news_gate.collect_intraday_events()
                watch_syms = self._news_gate.get_watch_symbols()
                if watch_syms:
                    _inject += watch_syms
            except Exception:
                pass

            # Parallel batch fetch — 250 per batch, 3 concurrent workers
            from concurrent.futures import ThreadPoolExecutor, as_completed
            all_quotes = []
            # ⚠ 原实现: batches = [... for i in range(0, min(len(symbols), MAX_SYMBOLS), 250)]
            #   两个缺陷叠加, 把上面刚建立的「10 批轮转覆盖全市场」保证当场作废:
            #   1) 注入热点/新闻后 symbols 常 >750, min() 把尾部截回 750 → 注入的票白采;
            #   2) 被截掉的是**哪些**票不确定 —— 原来用 list(set(...)) 合并, 而 set 的
            #      迭代序取决于字符串哈希, 同一批票每次进程重启顺序都不同 → 轮转到的
            #      750 只里会随机丢一部分, 且重放无法复刻当日实际扫描宇宙。
            # 修法: 轮转集合全量保留(它是覆盖率保证的载体), 注入集合去重后**追加**,
            #   只在总量超硬上限时截注入部分并告警。保序去重 → 组批确定可复现。
            _base = list(dict.fromkeys(symbols))
            _seen = set(_base)
            _extra = [s for s in dict.fromkeys(_inject) if s and s not in _seen]
            _cap = MAX_SYMBOLS + 400          # 750 轮转 + 80 热点 + 新闻观察池的余量
            if len(_base) + len(_extra) > _cap:
                logger.warning("扫描标的 %d 超上限 %d, 截断注入部分(轮转集合不动): "
                               "热点/新闻注入 %d 只", len(_base) + len(_extra), _cap, len(_extra))
                _extra = _extra[:max(0, _cap - len(_base))]
            symbols = _base + _extra
            batches = [symbols[i:i + 250] for i in range(0, len(symbols), 250)]
            # 09-03 开盘冻结根治(第二处): get_stock_quotes 同步无超时, 这里 as_completed 无
            # timeout + with 退出时 shutdown(wait=True) 双重卡死主循环(09:35 opening_volatile
            # 时 portfolio_2 无条件跑本函数)。加 30s 超时 + 非阻塞 shutdown, 超时后保留已完成
            # 批次继续走, 未完成线程(daemon=False 的池线程)自然被 GC, 主循环不再被卡住。
            pool = ThreadPoolExecutor(max_workers=3)
            try:
                futures = {pool.submit(sc.get_stock_quotes, b): b for b in batches if b}
                for f in as_completed(futures, timeout=30):
                    try:
                        q = f.result()
                        if q is not None and len(q) > 0: all_quotes.append(q)
                    except Exception: continue
            except TimeoutError:
                logger.warning("批量行情抓取超时(30s), 已采 %d/%d 批, 用部分数据继续",
                               len(all_quotes), len(batches))
            except Exception:
                logger.warning("批量行情抓取异常, 用部分数据继续", exc_info=True)
            finally:
                pool.shutdown(wait=False, cancel_futures=True)

            if not all_quotes:
                return

            import pandas as pd
            quotes = pd.concat(all_quotes, ignore_index=True).drop_duplicates(subset=["code"])
            # Per-symbol exchange quote time (Sina fields 30/31, carried as the
            # ``data_time`` column). A batch max would certify a stale symbol
            # with the freshest quote in the same batch, so keep it per symbol
            # (C3). The column is absent when a fallback source supplied the
            # quotes; those signals are then uncertified and skipped.
            self._quote_data_time_by_symbol = {}
            try:
                if "data_time" in quotes.columns:
                    self._quote_data_time_by_symbol = {
                        str(code): str(dt)
                        for code, dt in zip(quotes["code"], quotes["data_time"])
                        if code and isinstance(dt, str) and dt.strip()
                    }
            except Exception:
                self._quote_data_time_by_symbol = {}

            # Minute data collection (builds training dataset over time)
            try:
                from src.ml.minute_collector import MinuteBarCollector
                collector = MinuteBarCollector()
                collector.collect_snapshot(quotes)
            except Exception:
                pass

            # ML model predictions as additional signals (will be appended after scan)
            _ml_signals = []
            try:
                from src.ml.predictor import MLPredictor
                predictor = MLPredictor()
                _ml_signals = predictor.generate_signals(quotes) or []
                self._status["ml_signals"] = len(_ml_signals)
            except Exception:
                pass

            elapsed = time.time() - t0
            self._status["last_scan"] = datetime.now().strftime("%H:%M:%S")
            self._status["symbols_scanned"] = len(quotes)
            self._status["scan_time_ms"] = int(elapsed * 1000)
            # Update ATR cache for dynamic stop-loss/take-profit
            _update_atr_cache_from_quotes(quotes)

            regime, insight = self._ai_analyze(quotes)
            self._status["regime"] = regime
            self._status["last_insight"] = insight[:100] if insight else ""
            # ── Sync regime to GlobalState for Crocodile filter ──
            try:
                from src.utils.global_state import global_state
                global_state.current_regime = regime
            except Exception:
                pass

            # Session-aware: be more conservative during opening volatility
            # Update adaptive parameters from market data
            try:
                from src.agent.market_adaptive import get_adaptive
                adaptive = get_adaptive()
                # Quick ADX check from index
                from src.data.sources.sina_client import SinaClient
                sc_idx = SinaClient(cache_enabled=True)
                # ⚠ 2026-09-30（账本 `W7` 的人读复核查出）：本行原来**裸调** ⇒ 它是本文件
                #   「**tick 线程上的同步无界网络调用**」的第 **5** 处。
                #   ⚠ 为什么此前没人发现：`_bounded_fetch` 的 docstring 自己只列了 4 处，
                #     而它列的「第 4 处」是 `signals[:3]` 那条 **`chart_math`** 路径，⛔ 不是本行；
                #     且普查 `--loops` **只标循环内**的调用，而本行不在任何循环里
                #     ⇒ ⭐ 「**没红 ≠ tick 路径干净**」（本仓记忆 `finagent-tick-path-unbounded-network`
                #       自己写着这句；它列的四处里，第 4 处的括号写明是 `chart_math`）。
                #   ⭐ 下游下一行 `if idx is not None and len(idx) >= 14:` **本来就容忍拿不到**
                #     ⇒ 包一层**不引入新的失败模式**（与 `:1199-1200` 那条同款理由）。
                idx = self._bounded_fetch(
                    lambda: sc_idx.get_stock_daily("000001",
                        (date.today()-timedelta(days=30)).strftime("%Y%m%d"),
                        date.today().strftime("%Y%m%d")),
                    "adx-000001")
                if idx is not None and len(idx) >= 14:
                    c = idx["close"].values; h = idx["high"].values if "high" in idx.columns else c
                    l = idx["low"].values if "low" in idx.columns else c
                    tr = [max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])) for i in range(1,len(c))]
                    atr = np.mean(tr[-14:]) if len(tr)>=14 else 1
                    dm_p = [max(h[i]-h[i-1],0) if h[i]-h[i-1]>l[i-1]-l[i] else 0 for i in range(1,len(h))]
                    dm_m = [max(l[i-1]-l[i],0) if l[i-1]-l[i]>h[i]-h[i-1] else 0 for i in range(1,len(l))]
                    di_p = np.mean(dm_p[-14:])/max(atr,0.01)*100
                    di_m = np.mean(dm_m[-14:])/max(atr,0.01)*100
                    adx = abs(di_p-di_m)/max(di_p+di_m,0.01)*100
                    adaptive.update_regime(adx, di_p, di_m)
            except Exception:
                adaptive = None

            signals = self._scan_signals(quotes, regime, session, adaptive,
                                         portfolio_name=portfolio_name)
            if _ml_signals:
                # ── Smart Arbitrator: ML + rule-based signal fusion ──
                for ml_sig in _ml_signals:
                    if "strategy_name" not in ml_sig:
                        ml_sig["strategy_name"] = ml_sig.get("source", "ml_model")
                rule_map = {s["symbol"]: s for s in signals}
                for ml_sig in _ml_signals:
                    sym = ml_sig.get("symbol", "")
                    if sym in rule_map:
                        rule = rule_map[sym]
                        same_dir = ml_sig.get("direction") == rule.get("direction")
                        if same_dir:
                            # Agreement → boost confidence by 15%
                            rule["confidence"] = min(0.95, rule.get("confidence", 0.5) * 1.15)
                            rule["reason"] = rule.get("reason", "") + " [ML确认]"
                            rule.setdefault("trace", []).append(f"ML确认 conf={rule['confidence']:.2f}")
                        else:
                            # Conflict → keep higher confidence, reduce position
                            ml_conf = ml_sig.get("confidence", 0)
                            rule_conf = rule.get("confidence", 0)
                            if ml_conf > rule_conf * 1.2:
                                rule_map[sym] = ml_sig  # ML overrides
                                rule["confidence"] = max(0.3, ml_conf * 0.7)  # Penalized
                                ml_sig.setdefault("trace", [f"生成 conf={ml_conf:.2f} | ML信号"]).append(f"ML覆盖 conf={rule['confidence']:.2f}")
                            # else: keep rule-based, drop ML
                    else:
                        # ETF calibration: pull ML confidence toward 0.5 (lower vol = less extreme)
                        is_etf_ml = sym[0] in ("1","5") and len(sym)==6
                        if is_etf_ml:
                            ml_conf = ml_sig.get("confidence", 0.5)
                            ml_sig["confidence"] = 0.5 + (ml_conf - 0.5) * 0.6  # Squeeze toward 0.5
                        # ── 分钟模型弱看空保护: 0.597 准确率下 prob>0.2 的看空不可靠，
                        #    不卖，让移动止盈/止损处理真正的下跌(卖飞根因) ──
                        if (ml_sig.get("direction") == "SELL"
                                and ml_sig.get("source") == "ml_minute"
                                and ml_sig.get("confidence", 0) < 0.45):
                            logger.info("分钟模型弱看空跳过(conf=%.2f): %s",
                                        ml_sig.get("confidence", 0), sym)
                            continue
                        signals.append(ml_sig)  # New signal from ML
            self._status["signals_today"] += len(signals)

            # AI Advantage: anomaly detection on ALL scanned stocks
            try:
                from src.analysis.ai_advantage import AnomalyDetector, PredictiveScorer
                for _, r in quotes.iterrows():
                    code = str(r["code"])
                    price = float(r["price"])
                    vol = float(r.get("volume", 0))
                    chg = float(r["change_pct"])
                    # ⚠ 无效行情先挡掉, 否则会伪造出最高强度的卖出信号。
                    # 退市/停牌票 Sina 取不到价 → price=0 → change_pct=-100%, 命中下面的
                    # abs(chg)>5, 且 score=|-100|*0.08=8.0 直接顶格。08-27 实测 13 条
                    # (12 只 08-20 已标退市的 ETF + 1 只停牌股 002274), 当时恰好都不在持仓里
                    # 才没造成误卖 —— 是运气不是防线。
                    # 阈值用 -99 而非 ±11: A股涨跌停上限因板块而异(主板10/双创20/北交30/
                    # 新股首日无限制), 卡死数值会误杀真实大涨; 但任何真票都不可能单日 -99%。
                    if not (price > 0) or not np.isfinite(chg) or chg <= -99.0:
                        continue
                    # Anomaly: unusual volume or price move.
                    # ⚠ 开盘波动期成交量分位数不可靠(开盘瞬间全市场量≈0, 任意有量即破95分位)。
                    # 08-27 鳄鱼 09:30 因 vol 分位误判 300327「异常」(chg-0.1% vol0M)→误卖。
                    # 故开盘波动期只留真实价格异动(abs(chg)>5), 弃成交量分位触发。
                    _vol_trigger = (vol > 0 and vol > quotes["volume"].quantile(0.95)) \
                        if session != "opening_volatile" else False
                    if abs(chg) > 5 or _vol_trigger:
                        signals.append({
                            "symbol": code, "name": str(r.get("name", code)),
                            "code": code, "source": "anomaly",
                            "strategy_name": "anomaly",
                            "direction": "BUY" if chg > 0 else "SELL",
                            "price": price,
                            "confidence": 0.45,
                            "reason": f"⚠异常检测: chg{chg:+.1f}% vol{vol/1e6:.0f}M",
                            # ⚠ 必须封顶(min 20%): 信号按 score 降序排, 只执行 top3。
                            # 未封顶时 score=|chg|*0.08 无上限, 一条 chg=+500% 的脏数据
                            # (prev_close 损坏)算出 40 分, 直接压过 momentum 满分(~5.0)
                            # 抢占第一顺位买入。且 anomaly 是 confidence 写死 0.45 的兜底
                            # 策略, 本就不该排在高确信信号之前 —— 封顶后最高 1.6 分。
                            # 不在上游直接丢弃 chg>阈值 的行: 新股首日合法涨幅可达 +200%。
                            "score": min(abs(chg), 20.0) * 0.08,
                            "priority": 0.6,
                        })
            except Exception:
                pass

            # Chart math patterns — use historical daily data for top candidates
            if portfolio_name == "main_paper" and signals:
                try:
                    from src.analysis.chart_math import ChartMathEngine
                    from src.data.sources.sina_client import SinaClient
                    engine = ChartMathEngine()
                    # Fetch daily data for top 3 signal candidates
                    top_candidates = [s["symbol"] for s in signals[:3] if s.get("symbol")]
                    sc_hist = SinaClient(cache_enabled=True)  # Cache daily data
                    # ⚠ **有界**（本文件第 4 处同类）：本段在 **tick 线程**上，而
                    #   `get_stock_daily` 走 `first_success` 多源回退链
                    #   （sina→baostock→tencent→zzshare→akshare，链深 5~7），
                    #   链上任一环慢/挂都阻塞 tick ⇒ `last_tick` 变旧 ⇒ watchdog 判 FROZEN。
                    #   ⇒ 用同一个 `_bounded_fetch`（不再第 4 次各修各的，准则 17）。
                    #   ⚠ 拿不到就跳过该 symbol 的形态信号 —— **这正是代码本来就容忍的状态**
                    #     （原本 `daily is None or len<20` 也走同一条跳过路径），
                    #     且 `chart_math` 的 BUY 已在 `factor_graveyard` 封禁名单里
                    #     ⇒ **不引入新的失败模式**。
                    for sym in top_candidates:
                        try:
                            daily = self._bounded_fetch(
                                lambda s=sym: sc_hist.get_stock_daily(
                                    s, (date.today()-timedelta(days=60)).strftime('%Y%m%d'),
                                    date.today().strftime('%Y%m%d')),
                                f"daily-{sym}")
                            if daily is not None and len(daily) >= 20:
                                closes = daily["close"].tolist() if "close" in daily.columns else []
                                highs = daily["high"].tolist() if "high" in daily.columns else closes
                                lows = daily["low"].tolist() if "low" in daily.columns else closes
                                volumes = daily["volume"].tolist() if "volume" in daily.columns else []
                                chart = engine.analyze(highs, lows, closes, volumes, "small")
                                for cs in chart.get("signals", []):
                                    signals.append({
                                        "symbol": sym, "name": sym, "code": sym,
                                        "source": "chart_math",
                                        "strategy_name": "chart_math",
                                        "direction": cs["direction"],
                                        "price": closes[-1] if closes else 10,
                                        "confidence": cs["confidence"],
                                        "reason": f"📐{cs['pattern']}: {cs['reason']}",
                                        "score": cs["confidence"] * 0.7,
                                        "priority": 0.8,
                                    })
                        except Exception:
                            continue
                except Exception:
                    pass

            # ── 新闻事件确认: 用实时价量裁决观察池(两段闸门第二阶段) ──
            try:
                if self._news_gate is not None:
                    news_sigs = self._news_gate.confirm_candidates(quotes, regime)
                    for ns in news_sigs:
                        ns.setdefault("trace", []).append(
                            f"新闻事件确认 conf={ns.get('confidence', 0):.2f} | {ns.get('reason', '')[:40]}")
                        signals.append(ns)
            except Exception:
                pass

            # ── Normalize: ensure ALL signals have strategy_name (#3) ──
            for sig in signals:
                if "strategy_name" not in sig:
                    # ⚠⚠ 2026-09-27（账本 `A110`）—— **这一行是【默认值】，它决定生死**：
                    #   `_scan_signals` 的三个 BUY 分支（`signal_variant` = `bull_chase` /
                    #   `bear_dip` / `range`）**写作时没有 `source`** ⇒ 曾在这里**兜成
                    #   `momentum`** ⇒ 下游 `block_dead_buys` 把 `momentum` 列在死族里
                    #   ⇒ ⭐ **它们死于【名字的默认值】，⛔ 不是因为被证伪**。
                    # ⚠⚠ **上面「都没有 `source`」已【过期】（2026-10-14 复核）** —— 曾为真、现为假：
                    #   同一夜的后一笔 `b7caf55c`（09-27 00:18，本段写作后 **4 分钟**）给那三支
                    #   **显式**写了 `source="momentum"`（⛔ 零行为变化）⇒ **默认值那条通路已不再是
                    #   它们被挡的原因**（三支现自带 `source`）。⭐ 而那次显式写法**正是下面
                    #   『决策固化』那一支**（那夜无配套裁决 —— 2026-10-14 已实测回答，见块末）。
                    #   ⇒ ⚠ 下面那条「把误杀合法化」的警告：**先判定了才知道是不是误杀**。
                    #   ⛔ 结局未变：三支**仍被 `block_dead_buys` 挡着**（`momentum` 在死族里）。
                    # ⛔ **本笔【不改行为】** —— 只是把这件事**标出来**，因为改法本身是决策：
                    #   · 若这三个分支**本质是动量**（都基于当日 `chg`）⇒ 被挡**正是** 2026-09-06
                    #     「短线 alpha 已死」那次收口 ⇒ 那可以**显式**写 `source="momentum"`
                    #     ⇒ ⚠ 但那**不是清理、是【决策固化】**（隐式写法会被动跟随死族名单，
                    #     显式之后就**可被单独修改**）；
                    #   · 若它们是**独立 regime**（牛涨/震荡突/熊超跌抄底）⇒ 默认标签就是**误杀**
                    #     ⇒ 但改它 = 改**哪类信号能到 broker** = **推翻那次收口**（交易路径）。
                    # ⚠⚠ **最危险的一种做法**：在【没判定它们是不是动量】的情况下就显式写成
                    #   `momentum` ⇒ 那等于**把误杀合法化（从 bug 变成 feature）**
                    #   —— 见外部意见 `docs/audit-staleness-20260925/deepseek-a110-a111-decision-20260927.md`。
                    # ⇒ ⭐ **2026-10-14 已【实测】回答（⛔ 不再是待裁）**：三支各自的实现收益**都无正边** ——
                    #   被拦的那 2,474 笔 BUY（`gate_rejections` 里 `strategy_name='momentum'` 的 BUY），
                    #   T+5 相对同日全市场超额 **−2.7%~−6.1%**（t=−3.87 / −6.28），T+1 在「次日开盘」
                    #   口径下**不显著**（t=−1.02）⇒ ⭐ **拦对了，不是误杀**。
                    #   ⛔ 故正解 = **保持现有【显式 `momentum` 标签 + 拦截】，⛔ 不改交易路径**。
                    #   证据（可复跑）：`docs/audit-20261014/a110-three-branches-expectancy-20261014.md`
                    sig["strategy_name"] = sig.get("source", "momentum")
                if "priority" not in sig:
                    sig["priority"] = 1.0

            # ── 因子生死簿闸门: 挡死已证伪的 BUY 信号源(动量/异动/形态/ML) ──
            # 死因子只挡 BUY, SELL(降敞口)永远放行。
            # ⚠ 2026-09-26（账本 `A92`）：原注释在此**指向** `factor_graveyard.FACTOR_GRAVEYARD_RECORD_ONLY`
            #   （"True=只记录不真挡"），⛔ 已删 —— 那个开关**双重失效**
            #   （`FACTOR_GRAVEYARD_RECORD_ONLY = False` **且** `FACTOR_GRAVEYARD_ACTIVATE_DATE` 已过期
            #    ⇒ 取 True 也已 inert，见 `W54` 与 `factor_graveyard.py:33-36` 的注释）。
            #   ⭐ 保留这句是因为：**指向一个已死的开关，会让读者以为 daemon 还在用它**。
            signals, _dead_buys = block_dead_buys(signals, portfolio_name)
            # ⚠ 2026-10-16 措辞订正（用户授权；**判决 ⛔ 不变**）：原写「已证伪因子[...]」= 一个
            #   **证伪判决**，比闸门自己的口径更狠。`factor_graveyard.py:30` 自陈口径 = 「42 因子
            #   短线规则交易**扣费后 <=0**」，且逐字 ⛔「不是『短线 alpha 已死』、⛔ 也不是『短线不该做』」。
            #   ⇒ 标签只描述**闸门口径**（扣费后无正边），⛔ 不冒充「已证伪」。
            #   ⚠ 历史 `gate_rejections.reason` 行仍为旧词 —— **未改写**（改写落盘的历史 = 改证据记录，
            #     另需单独授权；本笔只改**未来写入**的模板）。
            for _d in _dead_buys:
                self._log_gate_rejection(
                    _d, "factor_graveyard", "reject",
                    f"因子闸门:扣费后无正边[{_d.get('strategy_name') or _d.get('source')}]", portfolio_name)

            # ── Northbound resonance filter (已停用 09-06 G3 修复) ──
            # 北向资金是已证伪死因子(资金流因子全死, dt_inst_net 09-04 转负, 机构-only 唯一真信号,
            # 见 finagent-moneyflow-factor-dead)。原在此作 BUY confidence 乘数 = 「死因子回流」,
            # 与 factor_graveyard 挡死已证伪因子的目标相悖。停用: 不再 fetch、不再乘 confidence。
            # 若北向作为独立因子重新过 10 闸门(net_t>=2)再单独接线。

            # ── 涨停次日不追: 昨日涨停股次日开盘追高 = 负期望(回测17K样本) ──
            # 回测证明: 涨停的"次日溢价"全是隔夜跳空, 次日开盘追入 -0.2%~-0.8%、
            # 胜率<46%, 连板越高越差。故盘中禁买"昨日涨停"股, 从源头掐掉追高尾段。
            # 超级牛市除外: STRONG_BULL 情绪高涨时涨停次日溢价可转正, 解除该过滤。
            try:
                from src.analysis.limit_up import get_prev_day_limitup_set
                from src.analysis.regime import get_current_regime
                _ylu = get_prev_day_limitup_set()
                _regime = get_current_regime()
                if _ylu and _regime != "STRONG_BULL":
                    _before = len(signals)
                    _ylu_dropped = [s for s in signals
                                    if s.get("direction") == "BUY" and s.get("symbol") in _ylu]
                    signals = [s for s in signals
                               if not (s.get("direction") == "BUY" and s.get("symbol") in _ylu)]
                    if len(signals) < _before:
                        logger.info("涨停次日不追(regime=%s): 过滤 %d 个 BUY(昨日涨停)",
                                    _regime, _before - len(signals))
                    # ⚠ 2026-10-14：**丢弃必须落库**，否则归因的 `signal` 桶里混着
                    #   「被本闸丢弃」的 BUY（与 09-19 为 `chase_tail_filter` /
                    #   `capacity_top3` 立的那两条**同因**，那两处注释逐字写着「归因看不见」）。
                    #   ⛔ 只增加可见性：过滤动作/阈值/顺序**一字未改**
                    #   （`_ylu_dropped` 与旧式 `_before - len(signals)` 是同一个集合）。
                    #   幂等 + 失败静默 + 批量（见 `_log_gate_rejections_bulk` docstring）。
                    self._log_gate_rejections_bulk(
                        _ylu_dropped, "prev_day_limitup", "reject",
                        "涨停次日不追: 昨日涨停股次日开盘追高=负期望(回测17K样本)", portfolio_name)
            except Exception:
                pass

            # ── 隔夜外盘大跌 → 猎豹不开新仓(前向风险闸门, 不参与个股评分) ──
            # 仅作用于猎豹(main_paper): 外围 A50/金龙 大跌时预判开盘低开, 不开新仓。
            if portfolio_name == "main_paper":
                _ov = float(self._status.get("overnight_score", 0.0) or 0.0)
                if _ov <= -0.5:
                    _before = len(signals)
                    _ov_dropped = [s for s in signals if s.get("direction") == "BUY"]
                    signals = [s for s in signals if s.get("direction") != "BUY"]
                    if len(signals) < _before:
                        logger.info("隔夜外盘大跌(score=%.2f)→猎豹不开新仓: 过滤 %d 个 BUY",
                                    _ov, _before - len(signals))
                    # ⚠ 2026-10-14：丢弃落库（同 `prev_day_limitup`；⛔ 阈值 -0.5/动作未改）。
                    self._log_gate_rejections_bulk(
                        _ov_dropped, "overnight_gap_down", "reject",
                        "隔夜外盘大跌(≤-0.5)→猎豹不开新仓：该 BUY 被丢弃", portfolio_name)

            if not signals:
                return

            # === 风控规则引擎 ===
            with PaperPortfolio(use_sqlite3=True, name=portfolio_name) as portfolio:
                total_value = portfolio.total_value
                invested_pct = (total_value - portfolio.cash) / total_value if total_value > 0 else 0
                is_over = invested_pct > 0.80
                is_small = total_value < 100000
                dead_days = DEAD_MONEY_SMALL_DAYS if is_small else DEAD_MONEY_LARGE_DAYS

                # ── 2026-09-25 修（总账 W8/W16）：把 `should_sell` 内的【逐股】取数提举为每 tick 一次 ──
                # 改前：`should_sell` 里 `get_relative_strength([symbol])` 与 `get_market_temperature()`
                #   是【无调用方侧截止】的同步网络调用，且**在 for pos 循环内**。
                #   次数口径（订正过一次偏小）：每仓位 **2 个出网**（`get_relative_strength`
                #   内部先取指数、再取个股，`intelligent_sell.py:113/116`），外加温度 1 个
                #   ⇒ 改前约 **4M + 2 次/tick**（M = 两账户活跃仓位数），改后 **2 次/tick**。
                # ⚠ `get_stock_quotes` **会按 `_MAX_SYMBOLS_PER_REQUEST`(50) 分片**
                #   （`sina_client._fetch_quotes_sina` 的 `range(0, len, ...)`）
                #   ⇒ 批量**不会因为单请求上限而丢股**。
                #   ⛔ **但这不等于「批量路径无静默缺口」**（我第一版写成「已核、不会静默丢股」，过度声明）：
                #      该分片循环里**没有 per-batch 的 try**（`sina_client.py:970-974`）
                #      ⇒ 某一批失败会让那批股票**静默缺失**，而 `result.get(symbol, 0)` 会把它读成 0。
                #      这是**批量路径自带的**缺口，**本改单不解决**；改前的逐股调用同样会静默取成 0
                #      （`get_relative_strength` 的 `except` ⇒ `{}`）⇒ 两者在「失败取值」上等价。
                # ⚠ `decider` 提到循环外：该类**无实例状态**（`__init__` 只声明 `_index_cache`，从不使用）
                #   ⇒ 不改变行为，只省掉每仓位一次构造。
                # ⚠ 惰性（`_rel_map is None` / `_temp_taken`）：**没有**仓位走到 should_sell 那一步时，
                #   出网次数与改前一样是 0，且出网【时刻】不提前。
                # ⚠ `positions` 按值取出（`portfolio.get_active_positions() -> list`，返回列表字面量）
                #   ⇒ 可安全遍历两次（下面收集符号），⛔ 不是生成器、不会耗尽。
                from src.agent.intelligent_sell import IntelligentSellDecider
                positions = portfolio.get_active_positions()
                decider = IntelligentSellDecider()
                _rel_map = None      # None = 本 tick 尚未取（惰性一次性）
                _temp_v = None
                _temp_taken = False

                for pos in positions:
                    pnl = ((pos.current_price or pos.avg_cost or 0) - (pos.avg_cost or 0)) / (pos.avg_cost or 1)
                    avail = int(pos.available_qty or 0)
                    if avail < 100: continue

                    # 规则1: 移动止盈保本线 — 曾触+7%则锁保本
                    peak_pnl = getattr(pos, 'peak_pnl', 0) or 0
                    if pnl > BREAKEVEN_LOCK_PCT:
                        pos.peak_pnl = max(peak_pnl, pnl)  # Track peak
                    threshold = DEAD_MONEY_GAIN_PCT if peak_pnl < TRAILING_STOP_PCT else BREAKEVEN_LOCK_PCT

                    # 规则2: 智能卖出决策 (市场+模型+相对强弱)
                    holding_days = getattr(pos, 'holding_days', 0) or 0
                    if holding_days <= 0:
                        holding_days = 3
                    try:
                        # ⚠ W8/W16（2026-09-25）：`decider` 已提到 for 循环外（该类无实例状态）——
                        #   原地的 `from ... import` + 构造已删，避免每仓位一次构造。
                        # Break-even recovery: if held >3 days and just turned profitable
                        if holding_days > 3 and 0 < pnl < 0.03:
                            recovery = decider.break_even_recovery(
                                pos.symbol, holding_days, pnl, portfolio_name)
                            if recovery["action"] == "SELL_ALL":
                                decision = {"sell": True, "reason": recovery["reason"], "urgency": "high"}
                            elif "ADJUST" in recovery.get("action", ""):
                                if recovery.get("adjust_stop_loss_to_cost"):
                                    pos.avg_cost = pos.avg_cost
                                if recovery.get("adjust_stop_loss_to_breakeven"):
                                    pass
                                decision = {"sell": False, "reason": recovery["reason"], "urgency": "none"}
                            elif recovery["action"] == "HOLD_3MORE_DAYS":
                                # Enforce hard exit after deadline
                                hard_days = recovery.get("hard_exit_days", 3)
                                deadline = str(date.today() + timedelta(days=hard_days))
                                if not hasattr(self, '_hard_exit_deadlines'):
                                    self._hard_exit_deadlines = {}
                                self._hard_exit_deadlines[pos.symbol] = deadline
                                decision = {"sell": False, "reason": recovery["reason"], "urgency": "none"}
                            else:
                                decision = {"sell": False, "reason": recovery["reason"], "urgency": "none"}
                        # Check hard_exit_deadlines from prior HOLD_3MORE_DAYS decisions
                        elif (hasattr(self, '_hard_exit_deadlines')
                              and pos.symbol in self._hard_exit_deadlines):
                            if str(date.today()) >= self._hard_exit_deadlines[pos.symbol]:
                                decision = {"sell": True,
                                    "reason": f"硬退出截止日已到→强制卖出",
                                    "urgency": "high"}
                                del self._hard_exit_deadlines[pos.symbol]
                            else:
                                decision = {"sell": False,
                                    "reason": "等待硬退出截止日", "urgency": "none"}
                        else:
                            # ⭐ W8/W16（2026-09-25）：本 tick **惰性**取一次，之后复用。
                            #   ⛔ 用【即时列表推导】取符号，**不用 lambda** —— `_bounded_fetch`
                            #      超时后线程仍在跑，闭包会晚绑定读到循环的下一个 `pos`（v2 已记此坑）。
                            #   ⚠ 只收集 `available_qty >= 100` 的（= 循环体真正会处理的那些，见上方 continue）。
                            if _rel_map is None:
                                _syms = [p.symbol for p in positions
                                         if int(p.available_qty or 0) >= 100]
                                # ⚠ 与提举**互补**（不是二选一）：提举解决「次数」，
                                #   `_bounded_fetch` 解决「单次无调用方侧截止」。
                                #   只做前者 ⇒ 这 1 次仍可无限挂住 tick；只做后者 ⇒ 退化成
                                #   逐仓位排队、把全局额度（`_QUOTE_THREADS_MAX=6`）吃光
                                #   ⇒ **风控通道的取数被闸门直接拒绝**（风控被非风控路径挤出）。
                                # ⚠ 次数口径（订正过一处偏小）：改前 = 2 账户 × M 仓位 ×
                                #   **每次 2 个出网**（`get_relative_strength` 内部先取指数再取个股，
                                #   见 intelligent_sell.py:113/116）；`get_market_temperature`
                                #   另算（它取 30 天日线，每次 1 个）。⇒ 改前约 **4M+2** 次/tick，
                                #   改后 **2 次/tick**（且这 2 次都封顶）。
                                # ⚠ `_syms` 取的是 `available_qty >= 100` 的那批 —— 它是
                                #   循环体**真正会处理**的那批的**超集**（`⊇`：有些仓位会在更早的
                                #   规则分支就 return，轮不到 should_sell）。
                                # ⚠ 默认参数 `_s=_syms` 是**防御性写法**（v2 的建议）：本处 `_syms`
                                #   **不是**循环变量，所以晚绑定风险本来就不存在；但 `_bounded_fetch`
                                #   超时后线程仍在跑，沿用「绑死本次值」的形状可以避免将来有人
                                #   把它改成捕获循环变量的写法。
                                _rel_map = self._bounded_fetch(
                                    lambda _s=_syms: decider.get_relative_strength(_s),
                                    "rel-strength-batch") or {}
                            if not _temp_taken:
                                _temp_taken = True
                                # ⚠⚠ 必须给兜底值 `"RANGING"`（= `get_market_temperature` 自己在
                                #   异常分支的返回值，见 intelligent_sell.py:44/46）。
                                #   ⛔ 不加它的话：超时 ⇒ `_temp_v = None` ⇒ `should_sell` 视其为
                                #   「没传」⇒ **回退自己取** ⇒ 每个仓位一次**无界**出网 ⇒
                                #   **恰好在我要修的那条失败路径上，比改前更差**。
                                #   （独立对抗性复核 F2 实测：`get_market_temperature` 被调 M 次。）
                                _temp_v = self._bounded_fetch(
                                    decider.get_market_temperature,
                                    "market-temperature") or "RANGING"

                            decision = decider.should_sell(
                                pos.symbol, holding_days, pnl, portfolio_name, session=session,
                                rel_strength_map=_rel_map, market_temp=_temp_v)
                        if decision["sell"] and pnl > -STOP_LOSS_PCT:
                            signals.append({"source": "intelligent_sell", "symbol": pos.symbol,
                                "name": pos.symbol, "code": pos.symbol, "direction": "SELL",
                                "price": pos.current_price or pos.avg_cost,
                                "confidence": 0.8, "priority": 1.5,
                                "reason": decision["reason"],
                                "score": 1.2 if decision.get("urgency") == "high" else 0.8})
                    except Exception:
                        # Fallback to simple dead-money rule（账户差异化: 猎豹5天/鳄鱼20天）
                        if holding_days > dead_days and abs(pnl) < 0.02 and pnl > -STOP_LOSS_PCT:
                            signals.append({"source": "dead_money", "symbol": pos.symbol,
                                "name": pos.symbol, "code": pos.symbol, "direction": "SELL",
                                "price": pos.current_price or pos.avg_cost,
                                "confidence": 0.7, "priority": 1.3,
                                "reason": f"死资金(持{holding_days}d盈{pnl:.1%})",
                                "score": 0.9})

                # 规则3: 禁止浮亏补仓
                for sig in signals:
                    if sig.get("direction") == "BUY":
                        for pos in portfolio.get_active_positions():
                            if pos.symbol == sig.get("symbol"):
                                pos_pnl = ((pos.current_price or pos.avg_cost or 0) - (pos.avg_cost or 0)) / (pos.avg_cost or 1)
                                if pos_pnl < NO_ADD_LOSS_PCT:
                                    sig["confidence"] = 0
                                    sig["reason"] = "浮亏>3%禁止补仓"
                                break

                # 规则4(已移除): 止盈半仓后跟踪止损
                # 峰值回撤止盈已统一由 _check_stop_loss_portfolio_sqlite 执行路径处理
                # (ATR动态阈值 + 账户差异化3%/5% + 持久化peak_price), 避免双路径阈值不一致

                if is_over:
                    _over_dropped = [s for s in signals if s.get("direction") == "BUY"]
                    signals = [s for s in signals if s.get("direction") == "SELL"]
                    # ⚠ 2026-10-14：丢弃落库（同 `prev_day_limitup`；⛔ `is_over` 阈值/动作未改）。
                    self._log_gate_rejections_bulk(
                        _over_dropped, "invested_over_80pct", "reject",
                        "满仓(>80%仓)不开新仓：该 BUY 被丢弃", portfolio_name)

            if not signals:
                return

            # ── High risk: reduce position sizes by 40% ──
            risk_mult = 0.6 if self._risk_level == "high" else 1.0
            # ── 双岔口仓位乘数 (盲区②): 宏观(岔口1) × 政策(岔口2), 双向但升仓保守 ──
            # 宏观 position_multiplier 现已双向[0.5,1.10](含海外美CPI/美债折入),
            # 政策 policy_multiplier[0.70,1.10](强政策事件滚动5日净额)。
            # 升侧封顶+10%, 组合 clamp[0.35,1.15]兜「升仓保守」; 降侧可到 -50%/-30%(狠)。
            macro_mult_full = float(self._status.get("macro_multiplier", 1.0) or 1.0)
            macro_mult_full = max(0.5, min(1.10, macro_mult_full))
            policy_mult_full = float(self._status.get("policy_multiplier", 1.0) or 1.0)
            policy_mult_full = max(0.70, min(1.10, policy_mult_full))
            # 按账户分幅: 鳄鱼(portfolio_2)=全幅; 猎豹(main_paper)=减半幅(盘中快交易不over-react慢信号)
            if portfolio_name == "main_paper":
                macro_mult = 1.0 + (macro_mult_full - 1.0) * 0.5
                policy_mult = 1.0 + (policy_mult_full - 1.0) * 0.5
            else:
                macro_mult = macro_mult_full
                policy_mult = policy_mult_full
            news_mult = macro_mult * policy_mult
            news_mult = max(0.35, min(1.15, news_mult))
            if news_mult < 0.85 or news_mult > 1.05:
                logger.info("双岔口乘数 news_mult=%.2f (macro=%.2f policy=%.2f) %s",
                            news_mult, macro_mult, policy_mult, portfolio_name)

            # ── 信号冲突解决层: 同一股票 BUY+SELL 冲突，SELL 优先(保护本金) ──
            # signals 已按 score 降序排序(第1741行)，此处按 symbol 去重
            _resolved = []
            _seen = {}
            for _sig in signals:
                _sym = _sig.get("symbol", "")
                if _sym not in _seen:
                    _seen[_sym] = _sig
                    _resolved.append(_sig)
                else:
                    _prev = _seen[_sym]
                    # SELL 优先: 保护本金比追利润更重要
                    if _sig.get("direction") == "SELL" and _prev.get("direction") == "BUY":
                        _resolved[_resolved.index(_prev)] = _sig
                        _seen[_sym] = _sig
                        _sig.setdefault("trace", _prev.get("trace", [])).append(
                            f"冲突解决: SELL优先(弃BUY conf={_prev.get('confidence', 0):.2f})")
                    # 同方向或 SELL 已在前: 保留 score 更高者(降序中先到者 score 更高)
            signals = _resolved

            # ⭐ agent 控制面：影子镜像（flag 关闭时零行为；shadow 不成交）。
            self._mirror_signals_to_agent_paper(signals, portfolio_name, today, session)

            # ── 执行顺序: SELL 优先, 其余按置信度降序 ──
            # 修前 signals 是「A级(按confidence降序) + append顺序(ML/anomaly/chart/news/
            # 智能卖/死资金)」的拼接, 而执行只取 signals[:3]。A级 BUY ≥3 个时, 后面
            # append 的持仓退出 SELL 全被挤出 top3 → 风险退出被投机 BUY 饿死。
            # (止损走 _check_stop_loss_portfolio_sqlite 独立路径, 不受影响; 但智能卖/
            # 死资金这种「非止损性退出」确实会饿死。) 故 SELL 提到前面, 保护本金优先。
            # BUY 之间按置信度排(ML/anomaly/chart/news 原本没排序, 谁先 append 谁先上)。
            signals.sort(key=lambda s: (0 if s.get("direction") == "SELL" else 1,
                                        -float(s.get("confidence", 0) or 0)))

            # ── 落库信号生成阶段终态(pre-gate): 重放对账真实基准, 按账户 tag ──
            self._persist_pre_gate_signals(signals, portfolio_name)

            # ── E2 / #82 (2026-10-02) 代际重校验 ────────────────────────────────
            # `_tick` 的校验(:585)在**本函数之前**; 而本函数自己还要扫信号(内含网络
            # I/O)再下单 ⇒ 中途 force_restart 时, 旧线程会带**旧价**走完整个 cycle
            # 下单 = 08-25 幽灵单的**同一类**, 只是换了调用点(准则 18: 照「见过的那
            # 一次」造的守卫, 只在那个方向上有效)。
            # ⚠ 止损走 `_check_stop_loss_portfolio_sqlite` 独立路径, 不受此处 return 影响。
            if gen_at_entry != self._generation:
                logger.warning("Cycle aborted: generation %s != %s (force-restart mid-cycle) %s",
                               gen_at_entry, self._generation, portfolio_name)
                return

            with PaperPortfolio(use_sqlite3=True, name=portfolio_name) as portfolio:
                total_value = portfolio.total_value

                # ── 组合峰值回撤熔断(RiskManager check_trade 规则#3, daemon 此前缺) ──
                # panic_mode 只看「3 连亏日」, 分散多日的阴跌不会触发; 这里补峰谷回撤熔断。
                # 峰值 = 该账户历史 EOD 快照 MAX(total_value)(持久化, 重启不丢)与当前值取大。
                _drawdown_halt, _dd_pct = False, 0.0
                try:
                    import sqlite3 as _sql
                    _dc = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
                    try:
                        _pfrow = _dc.execute(
                            "SELECT id FROM sim_portfolios WHERE name=?", (portfolio_name,)).fetchone()
                        _peak = _dc.execute(
                            "SELECT MAX(total_value) FROM sim_daily_snapshots WHERE portfolio_id=?",
                            (_pfrow[0],)).fetchone()[0] if _pfrow else None
                    finally:
                        _dc.close()
                    _peak = max(float(_peak or 0), float(total_value or 0))
                    if _peak > 0:
                        _dd_pct = (_peak - float(total_value)) / _peak
                        _drawdown_halt = _dd_pct > MAX_DRAWDOWN_HALT
                except Exception:
                    _drawdown_halt = False

                # ── 板块持仓市值映射(板块集中度闸门用, RiskManager 规则#5) ──
                _sector_value = {}
                try:
                    for _p in portfolio.get_active_positions():
                        _sec = self._get_sector(_p.symbol)
                        if _sec:
                            _sector_value[_sec] = _sector_value.get(_sec, 0.0) + float(_p.market_value or 0)
                except Exception:
                    _sector_value = {}

                # ⚠ 2026-09-19: **被 top3 容量截断的信号也要落 `gate_rejections`**。
                #   此前 `signals[3:]` 被**静默丢弃**（既不执行、也不落库）⇒ 归因看不见
                #   ⇒ 与「压根没产生信号」混在同一个 `signal` 桶里。
                #   ⇒ 归因的 `signal` 桶（实测 09-16 main_paper = **1003**）中的一部分
                #   其实是「有信号但排不进 top3」，学习层据此会得出「无信号」的错结论
                #   （正是本项要修的目标）。
                #   ⚠ **只增加可见性，不改 top3 的选取逻辑/顺序/阈值**。
                #   幂等：`_log_gate_rejection` 是 INSERT OR IGNORE + 唯一键
                #   `(date,symbol,portfolio,signal_type,gate)` ⇒ 每天每 symbol 至多一行。
                _dropped_buys = [s for s in signals[3:] if s.get("direction") == "BUY"]
                # 同样走**批量**版（一次连接一次 commit），避免在交易循环里逐条开连接。
                self._log_gate_rejections_bulk(
                    _dropped_buys, "capacity_top3", "reject",
                    "执行容量只取 top3：该 BUY 已生成但未进入执行",
                    portfolio_name)

                for sig in signals[:3]:
                    symbol = sig["symbol"]
                    direction = sig["direction"]
                    price = sig["price"]
                    code = sig["code"]

                    # ST check — 从 DB 取真实 is_st(信号从不携带, 此前恒 0 导致 ST 未被排除)
                    is_st_val = sig.get("is_st") or self._get_is_st(symbol)
                    allowed, reason = check_st_stock(is_st_val, exclude_st=True)
                    if not allowed:
                        self._log_gate_rejection(sig, "ST", "reject", f"ST排除:{reason}", portfolio_name)
                        continue

                    # ── 组合回撤熔断: 只挡买入(卖出降险放行), 与 panic_mode 互补 ──
                    if direction == "BUY" and _drawdown_halt:
                        self._log_gate_rejection(sig, "drawdown_halt", "reject",
                            f"组合峰值回撤{_dd_pct:.1%}>{MAX_DRAWDOWN_HALT:.0%}熔断", portfolio_name)
                        continue

                    # ── 板块集中度: 同申万一级行业持仓市值占比超上限则拒买 ──
                    if direction == "BUY":
                        _sec = self._get_sector(symbol)
                        if _sec and total_value > 0:
                            _sec_pct = _sector_value.get(_sec, 0.0) / total_value
                            if _sec_pct > MAX_SECTOR_PCT:
                                self._log_gate_rejection(sig, "sector_concentration", "reject",
                                    f"板块{_sec}集中度{_sec_pct:.0%}>{MAX_SECTOR_PCT:.0%}", portfolio_name)
                                continue

                    # ── Tiered position sizing by confidence (Hunter) ──
                    conf = sig.get("confidence", 0.5)
                    if portfolio_name == "main_paper":  # Hunter account
                        if conf > 0.70:
                            pos_pct = 0.25   # High confidence → 25% = 12,500
                        elif conf > 0.60:
                            pos_pct = 0.20   # Good confidence → 20% = 10,000
                        else:
                            pos_pct = 0.12   # Moderate → 12% = 6,000
                        max_qty = 10000
                        # ── Crocodile filter: regime-weighted position sizing ──
                        pos_pct = _apply_crocodile_filter(symbol, pos_pct)
                    else:  # Validator account — conservative
                        pos_pct = 0.08
                        max_qty = 5000
                    # 宏观熔断只作用于买入(熊市少买、不减少卖出), 卖出量不受影响
                    _mult = news_mult if direction == "BUY" else 1.0
                    qty = int(total_value * pos_pct * risk_mult * _mult / price / 100) * 100
                    qty = max(100, min(qty, max_qty))
                    valid, adjusted = check_board_lot(qty, symbol=symbol)
                    if not valid:
                        self._log_gate_rejection(sig, "board_lot", "reject", "手数校验失败", portfolio_name)
                        continue
                    qty = adjusted

                    # DeepThinker: Monte Carlo validation for high-confidence BUY
                    if direction == "BUY" and conf > 0.65:
                        try:
                            from src.agent.deep_thinker import DeepThinker
                            dt = DeepThinker()
                            mc = dt.monte_carlo_risk_check(price, price*0.95, n_paths=200, n_steps=5)
                            if not mc["approved"]:
                                logger.info("DeepThinker blocked %s: %s", symbol, mc["reason"])
                                self._log_gate_rejection(sig, "deep_thinker", "reject", mc["reason"], portfolio_name)
                                continue
                        except Exception: pass

                    # Fee-aware: skip if fees > 1% of trade value
                    trade_amount = price * qty
                    if trade_amount < MIN_TRADE_VALUE and direction == "BUY":
                        self._log_gate_rejection(sig, "min_trade_value", "reject", "成交额过低", portfolio_name)
                        continue
                    fees = calculate_total_fee(trade_amount, symbol, direction)
                    fee_pct = fees["total"] / trade_amount if trade_amount > 0 else 1
                    if fee_pct > 0.01:  # Fees > 1% of trade = not worth it
                        qty = max(100, int(MIN_TRADE_VALUE / price / 100) * 100)
                        trade_amount = price * qty
                        fees = calculate_total_fee(trade_amount, symbol, direction)

                    is_etf = symbol[0] in ("5","1") and len(symbol)==6
                    # T+1 豁免仅限真正的 T+0 ETF(货币/债券511, 跨境513, 商品518); 股票型ETF(510/512/588/159)仍是T+1
                    is_t0_etf = is_etf and symbol[:3] in ("511", "513", "518")
                    # T+1 for SELL — only T+0 ETFs exempt
                    if direction == "SELL":
                        if not is_t0_etf:
                            pos = portfolio.get_position(symbol)
                            if not pos:
                                self._log_gate_rejection(sig, "t1_no_position", "reject", "无可卖持仓", portfolio_name)
                                continue
                            # 卖出数量绑定实际可卖持仓: SELL 的 qty 按"总资产×仓位%"算的是
                            # 虚拟仓(如 700 股), 与实际持仓解耦。其它卖出路径(持仓>7天减半/
                            # 隔夜跳空止损/异步verify单/峰值回撤止盈/T+3波段)减仓后, 主循环仍按
                            # 虚拟仓下单会超卖, 报 "Insufficient shares: have 0 need 700"。
                            # 收紧到 available_qty 并取整手, 不足一手跳过。
                            avail = int(getattr(pos, "available_qty", 0) or 0)
                            qty = min(qty, avail)
                            qty = (qty // 100) * 100
                            if qty < 100:
                                self._log_gate_rejection(sig, "t1_qty", "reject", "可卖不足一手", portfolio_name)
                                continue
                            t1_ok, t1_reason = check_t1_constraint(pos, "SELL", qty)
                            if not t1_ok:
                                self._log_gate_rejection(sig, "t1_constraint", "reject", t1_reason, portfolio_name)
                                continue
                    # ETF bonus: lower MIN_TRADE_VALUE + no stamp tax
                    if is_etf and direction == "BUY":
                        if trade_amount < 500:  # ETFs can trade smaller lots
                            qty = max(100, int(600 / price / 100) * 100)
                            trade_amount = price * qty
                    # Position sizing: ETF gets 30% boost (cheaper to trade, less volatile)
                    if is_etf and direction == "BUY":
                        qty = int(qty * 1.3 / 100) * 100
                        qty = max(100, min(qty, max_qty))

                    # Price limits
                    from src.simulation.constraints import _detect_market_from_symbol
                    market = _detect_market_from_symbol(code)
                    prev_close = sig.get("prev_close") or 0
                    if not prev_close or prev_close <= 0:
                        # 从 stock_daily 查 pre_close(前收盘, 非今日 close), 避免涨跌停基准错误导致涨停不拦截
                        try:
                            import sqlite3 as _sql
                            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                            _r = _c.execute("SELECT pre_close FROM stock_daily WHERE code=? AND pre_close>0 ORDER BY date DESC LIMIT 1", (symbol,)).fetchone()
                            _c.close()
                            prev_close = float(_r[0]) if _r else price
                        except Exception:
                            prev_close = price
                    # ⚠⚠ **T10 修复（2026-09-24 用户拍板）—— 断路检查必须用【实际下单限价】，而不是现价**：
                    #   同步 LIMIT 路径的下单价是 `price*1.005`（见下方 `place_order` 的 `limit_price`），
                    #   而原检查只查 `price` ⇒ ⚠ **当 `price ∈ (涨停/1.005, 涨停)` 时检查通过、
                    #   却以【高于涨停】的价成交**（例：涨停 110.00、现价 109.80 ⇒ 成交价 110.35）。
                    #   `check_price_limit` 自己的语义就是「**买入价 ≥ 涨停价 买不进**」（其 `:227`），
                    #   ⇒ 拿现价去问它，问的不是那笔单的价格。
                    #   ⚠ 实测至今 **0 行**越界（`sim_trades` vs `stock_daily.limit_up/limit_down` 全表对账）
                    #     —— 但那是被 `#23`/`#24~#28` 追涨过滤**经验性地**挡着，⛔ 不是安全保证。
                    _limit_o = round(price * 1.005, 2) if direction == "BUY" else round(price * 0.995, 2)
                    limits = check_price_limit(symbol, _limit_o, prev_close, market, is_st_val)
                    circ_ok, circ_reason = check_circuit_breaker(
                        limits.get("is_limit_up", False),
                        limits.get("is_limit_down", False), direction)
                    if not circ_ok:
                        self._log_gate_rejection(sig, "circuit_breaker", "reject", circ_reason, portfolio_name)
                        continue

                    # ── 追涨硬闸门 #24~#28(鳄鱼专用): 多日动量尾段/温和反弹/基本面/主力净流出/ETF溢价 ──
                    # 2026-08-26 下沉: 原实现在 orchestrator 盘后(15:05)路径, 但鳄鱼盘中交易
                    # 实际走 daemon._execute_trading_cycle("portfolio_2")——orchestrator 的 act
                    # 阶段被 _is_trading_time 闸门整段跳过(15:05 后非交易时段), #24~#28 从未真正
                    # 执行。as-of-date 全量复验(09-15): 08-26 前 84 笔 BUY 中 58 笔按买入日时点数据
                    # 会触发追涨闸(#29板块胜者35/#30资金流追高31/#24动量17), 08-25 只是最后一批漏网。
                    # 现下沉到 daemon 下单前, 与熔断并列。
                    # 只对 portfolio_2(鳄鱼)生效; 猎豹有独立的 #23冲高未涨停 + 软资金流 ±0.08 + 风险体系。
                    if portfolio_name == "portfolio_2" and direction == "BUY":
                        try:
                            from src.analysis.chase_filters import apply_chase_filters
                            _reject = apply_chase_filters(symbol)
                            if _reject:
                                logger.info("追涨过滤(portfolio_2): %s %s 禁追", symbol, _reject)
                                self._log_gate_rejection(sig, "chase_filter", "reject", str(_reject), portfolio_name)
                                continue
                        except Exception:
                            pass

                    # ── 追涨多维闸门 #29+#30(猎豹专用): 板块内胜者 + 资金流追高 ──
                    # 猎豹追涨负α主源(一个月 -6.7%)此前只有 #23冲高未涨停(单维价格) +
                    # 软资金流 ±0.08, 未接多维。现补 #29/#30(与价格动量正交, 独立抓板块
                    # 普涨里的补涨追高 + 资金流追高接盘), 只拦 BUY, 不含鳄鱼专用的 #24~#28。
                    if portfolio_name == "main_paper" and direction == "BUY":
                        try:
                            from src.analysis.chase_filters import apply_chase_filters_hunter
                            _reject = apply_chase_filters_hunter(symbol)
                            if _reject:
                                logger.info("追涨多维过滤(main_paper): %s %s 禁追", symbol, _reject)
                                self._log_gate_rejection(sig, "chase_filter", "reject", str(_reject), portfolio_name)
                                continue
                        except Exception:
                            pass

                    # ── 候选策略(可测开关): 鳄鱼买入因果动量闸门 ──
                    # 反事实回测铁证「追高买赢/中段买亏」→ 只追高(买价靠近当日至今高点),
                    # 砍掉中段/低吸弱买。默认关闭(BUY_MOMENTUM_CAUSAL_MIN=0.0); 测时设 0.8。
                    if BUY_MOMENTUM_CAUSAL_MIN > 0.0 and portfolio_name == "portfolio_2" and direction == "BUY":
                        _cpos = self._causal_buy_momentum(symbol, price)
                        if _cpos is not None and _cpos < BUY_MOMENTUM_CAUSAL_MIN:
                            self._log_gate_rejection(sig, "buy_momentum_causal", "reject",
                                f"因果买点动量{_cpos:.2f}<{BUY_MOMENTUM_CAUSAL_MIN}(追涨闸门, 中段/低吸禁买)", portfolio_name)
                            continue

                    # Position size — use HunterStrategy for main_paper
                    if direction == "BUY":
                        if portfolio_name == "main_paper":
                            # Hunter: risk-based sizing via hunter_strategy
                            target_qty = self._hunter.calculate_position_size(total_value, price)
                            # 概率动态仓位: 置信度越高仓位越大(0.5~1.0)
                            conf_sig = sig.get("confidence", 0.5)
                            _min_conf = self._hunter.params.get("min_confidence", 0.6)
                            prob_factor = _confidence_size_factor(conf_sig, _min_conf)
                            target_qty = max(100, int(target_qty * prob_factor / 100) * 100)
                            # 宏观熔断 + 高风险降仓也作用于猎豹 risk-based 目标仓位:
                            # 否则被下方 min(qty, target_qty) 掩盖(单仓 5-8% 远小于 tier 12-25%),
                            # 熊市降仓/高风险降 40% 对猎豹实际失效(2026-08-20 修复)
                            target_qty = max(100, int(target_qty * risk_mult * news_mult / 100) * 100)
                            # 当日累计持仓检查: 已达目标仓位则不再加仓, 避免每个扫描周期重复补 1 手
                            existing = portfolio.get_position(symbol)
                            existing_qty = int(existing.total_qty or 0) if existing else 0
                            if existing_qty >= target_qty:
                                self._log_gate_rejection(sig, "position_saturated", "skip_already_positioned", "已建够仓位", portfolio_name)
                                continue  # 已建够仓位(防碎片化/高周转)
                            qty = min(qty, target_qty - existing_qty)
                            qty = max(100, (qty // 100) * 100)
                            # Recalculate trade_amount after qty adjustment
                            trade_amount = price * qty
                            # 费用阈值复查: 之前的 MIN_TRADE_VALUE 检查发生在缩量前, 缩量后可能 <1100 元
                            if trade_amount < MIN_TRADE_VALUE:
                                self._log_gate_rejection(sig, "min_trade_value_shrink", "reject", "缩量后微单", portfolio_name)
                                continue  # 微单不值得交易(5元佣金占0.5%+)
                            fees = calculate_total_fee(trade_amount, symbol, direction)
                        else:
                            max_single = total_value * 0.15  # Validator: 15%
                            existing = portfolio.get_position(symbol)
                            existing_val = (existing.market_value or 0) if existing else 0
                            if existing_val + qty * price > max_single:
                                self._log_gate_rejection(sig, "max_single", "reject", "超单仓15%上限", portfolio_name)
                                continue
                        total_cost = trade_amount + fees["total"]
                        if total_cost > portfolio.cash:
                            self._log_gate_rejection(sig, "insufficient_cash", "reject", "现金不足", portfolio_name)
                            continue

                    # Total invested limit
                    if direction == "BUY":
                        invested = portfolio.positions_value + qty * price
                        max_invested = 0.70 if portfolio_name != "main_paper" else self._hunter.params["single_position_pct"] * self._hunter.params["max_positions"]
                        if invested > total_value * max_invested:
                            self._log_gate_rejection(sig, "invested_limit", "reject", "总投资上限", portfolio_name)
                            continue

                    # 行业集中度约束(防单一行业重仓 — 归因分析发现猎豹曾70%押机械, 负alpha主因)
                    if direction == "BUY":
                        try:
                            from src.agent.knowledge_graph import KnowledgeGraph
                            over, ind_name, new_w = KnowledgeGraph().check_industry_concentration(
                                symbol, qty * price, total_value, portfolio_name, max_weight=0.40)
                            if over:
                                sig.setdefault("trace", []).append(
                                    f"行业约束: {ind_name} 将达{new_w:.0%}>40%")
                                self._log_gate_rejection(sig, "industry_concentration", "reject", f"{ind_name}{new_w:.0%}", portfolio_name)
                                continue
                        except Exception:
                            pass

                    # Cross-account blacklist: use module_state
                    if direction == "BUY":
                        from src.utils.module_state import module_state
                        if module_state.is_blacklisted(symbol):
                            self._log_gate_rejection(sig, "blacklist", "reject", "黑名单", portfolio_name)
                            continue
                        if module_state.has_conflicting_order(symbol, direction, portfolio_name):
                            self._log_gate_rejection(sig, "conflicting_order", "skip_conflict", "跨账户冲突", portfolio_name)
                            continue
                        # 防重复挂单: 已有未成交买单则跳过(异步订单 pending 期间持仓未变)
                        if self._has_pending_buy(symbol, portfolio_name):
                            self._log_gate_rejection(sig, "pending_buy", "skip_pending", "已有未成交买单", portfolio_name)
                            continue
                        # #142 修(09-18): **session 内同 symbol 重复 BUY 去重**。
                        # 实测 08-05 `300290`：信号路径 11:14:24 与 11:22:17 各买 5000 股（同一
                        # `morning_close` session）。这与上面的「未成交买单」**不是同一件事**：
                        # 那条管**挂单期间**，这条管**已成交后 30 分钟**。
                        # ⚠ **必须判在「每个 signal」这一层，不能判在「每笔订单」前** ——
                        # 猎豹 BUY 走 `place_batch_orders`(同一次拆 3 笔)，逐笔判会把第 2/3 笔
                        # 一起拦掉 ⇒ 破坏合法的分批建仓。
                        if self._session_bought(symbol):
                            self._log_gate_rejection(sig, "rebuy_dedup", "skip_rebuy",
                                                     "30min 内已买过同标的(#142)", portfolio_name)
                            continue

                    # ── Goal 账本: 目标-研究分离（信号≠决策，防冲动追高）──
                    if direction == "BUY":
                        from src.agent.goal_ledger import validate_buy_intent
                        ok, gate_reason = validate_buy_intent(sig, portfolio_name)
                        if not ok:
                            sig.setdefault("trace", []).append(f"Goal账本否决: {gate_reason}")
                            logger.info("Goal账本否决 %s %s | 链路: %s",
                                        portfolio_name, symbol,
                                        " → ".join(sig.get("trace", [])))
                            self._log_gate_rejection(sig, "goal_ledger", "reject", gate_reason, portfolio_name)
                            continue

                    # ── 信号落库: 建立「信号→订单→成交」追溯链(此前 strategy_signals 恒空) ──
                    _sig_id = self._persist_signal(sig)

                    # Execute — 猎豹 BUY 用异步订单(动态限价/分批), 其他即时成交
                    if portfolio_name == "main_paper" and direction == "BUY":
                        # 研究轨只读: BUY async 挂单(直写 pending_orders)也拦, 只产信号不下单(09-15 补)
                        if FAST_TRACK_READ_ONLY and portfolio_name in FAST_TRACK_ACCOUNTS:
                            continue
                        # 异步订单: 高置信度限价单, 中等置信度分批入场
                        if self._async_orders is None:
                            from src.simulation.async_orders import AsyncOrderManager
                            self._async_orders = AsyncOrderManager()
                        conf = sig.get("confidence", 0.5)
                        if conf >= 0.80:
                            # 动态限价单: 挂限价 = 现价*(1 - 0.3%*conf)
                            limit = round(price * (1 - 0.003 * conf), 2)
                            self._async_orders.place_limit_order(
                                symbol, qty, limit, portfolio_name, conf,
                                notes=sig['reason'][:40], signal_id=_sig_id,
                                strategy_name=sig.get("strategy_name", ""))
                        else:
                            # 分批入场: 拆3笔匀速
                            self._async_orders.place_batch_orders(
                                symbol, qty, portfolio_name, signal_id=_sig_id,
                                strategy_name=sig.get("strategy_name", ""))
                        # 记录订单(避免重复)
                        from src.utils.module_state import module_state
                        module_state.record_order(symbol, direction, portfolio_name)
                        self._mark_bought(symbol)      # #142: 记入 session 去重表
                        continue
                    else:
                        broker = PaperBroker(portfolio)
                        result = broker.place_order(
                            symbol=symbol, direction=direction,
                            quantity=qty, order_type="LIMIT",
                            limit_price=_limit_o,   # ⚠ T10: 与上面断路检查用的是【同一个】值(单一事实源)
                            signal_id=_sig_id,
                            notes=f"{sig['reason']} | 费¥{fees['total']:.1f}({fee_pct:.1%}) | {session}",
                        )

                    if result["success"]:
                        from src.utils.module_state import module_state
                        module_state.record_order(symbol, direction, portfolio_name)
                        if direction == "BUY":
                            self._mark_bought(symbol)   # #142: 记入 session 去重表
                        price_map = {symbol: {
                            "open": price, "close": price, "pre_close": price,
                            "limit_up": limits.get("limit_up_price", price * 1.1),
                            "limit_down": limits.get("limit_down_price", price * 0.9),
                            "is_st": 0,
                        }}
                        proc_result = broker.process_pending_orders(today, price_map, skip_slippage=False)  # A61: 显式传(= 签名默认 False) ⇒ 零行为变化
                        # 成交记忆: 每笔成交都写 trade_decision, 学习系统不再对交易「失明」。
                        # 必须在 process_pending_orders 之后 —— 此时 sim_trades 才有真实
                        # 成交价可回查(旧代码在撮合前调用, 记的是信号价)。
                        #
                        # #84 修(09-18): **先写记忆, 再拍快照** —— 原次序是 take_snapshot 在前,
                        # 而它曾因 INSERT 漏 NOT NULL 列必抛异常(见 portfolio.take_snapshot),
                        # 异常会把**后面的** _record_trade_memory 一起吞掉 ⇒ 成交记忆全丢。
                        # 解耦后即使快照再出问题, 记忆也不会丢。
                        self._record_trade_memory(
                            symbol, direction,
                            sig.get("strategy_name", sig.get("source", "")),
                            sig.get("reason", ""), price, qty,
                            portfolio_name=portfolio_name,
                            order_id=result.get("order_id"))
                        portfolio.take_snapshot(today)
                        if proc_result.get("filled", 0) > 0:
                            self._status["trades_today"] += proc_result["filled"]
                            if hasattr(self, '_freq_engine'):
                                self._freq_engine.record_trade(portfolio_name)
                            logger.info("Daemon trade FILLED", symbol=symbol,
                                       direction=direction, qty=qty, fees=fees["total"])
                        # Allow up to 3 trades per cycle for diversification
                        # (was 1, but 750-stock scan justifies multi-execution)
                        if self._status.get("trades_today", 0) >= 3:
                            break

        except Exception as e:
            logger.error("Trading cycle error", error=str(e))

    def _auto_prune_positions(self):
        """Multi-factor weakness-index pruning with dynamic caps + troop redeployment."""
        # Get dynamic caps from health monitor
        if not hasattr(self, '_health'):
            from src.agent.system_health import SystemHealth
            self._health = SystemHealth()
        caps = self._health.get_position_caps()

        for pf_name, max_pos in [("portfolio_2", caps.get("portfolio_2", 8)),
                                  ("main_paper", caps.get("main_paper", 6))]:
            try:
                from src.simulation.portfolio import PaperPortfolio
                with PaperPortfolio(use_sqlite3=True, name=pf_name) as pf:
                    positions = pf.get_active_positions()
                    if len(positions) <= max_pos:
                        continue

                    # Compute weakness index for each position
                    scored = []
                    for pos in positions:
                        pnl = ((pos.current_price or pos.avg_cost or 1) /
                               max(pos.avg_cost or 1, 0.01) - 1)
                        holding_days = getattr(pos, 'holding_days', 0) or 7  # Default 7
                        # Get 5d return from daily_factor
                        ret_5d = self._get_stock_ret_5d(pos.symbol)

                        # Weakness Index with self-evolving weights
                        w = self._health.get_weakness_weights() if hasattr(self, '_health') else {"holding_days":0.4,"momentum":0.3,"profit":0.3}
                        w_holding = min(1.0, holding_days / 30) * w["holding_days"]
                        w_momentum = max(0, min(1.0, 1 - ret_5d / 0.10)) * w["momentum"]
                        w_profit = max(0, min(1.0, 1 - pnl / 0.05)) * w["profit"]
                        weakness = w_holding + w_momentum + w_profit

                        scored.append((weakness, pnl, pos))

                    # Sort by weakness DESC (weakest first to prune)
                    scored.sort(key=lambda x: -x[0])
                    to_prune = len(positions) - max_pos
                    cash_freed = 0

                    # ── CRITICAL FIX #7: Use PaperBroker for audit trail ──
                    from src.simulation.paper_broker import PaperBroker
                    from src.simulation.fee_calculator import calculate_total_fee
                    broker = PaperBroker(pf)

                    for weakness, pnl, pos in scored[:to_prune]:
                        if pnl > 0.10:  # Protect strong winners (>10%)
                            continue
                        try:
                            # T+1: 只卖可卖份额。available_qty=0(当日买入未解冻)时不得回退 total_qty,
                            # 否则同日买后卖绕过 T+1(08-30 修)。解冻后 available_qty==total_qty 自然全卖。
                            qty = int(pos.available_qty or 0)
                            price = pos.current_price or pos.avg_cost or 0
                            if qty >= 100 and price > 0:
                                result = broker.place_order(
                                    symbol=pos.symbol, direction="SELL",
                                    quantity=qty, limit_price=price,
                                    order_type="MARKET",
                                    notes=f"auto_prune_weakness_{weakness:.2f}",
                                )
                                if result and result.get("success"):
                                    cash_freed += price * qty * 0.997
                                    logger.info(
                                        "Auto-prune %s: %s weakness=%.2f pnl=%.1f%% days=%d → ¥%.0f freed",
                                        pf_name, pos.symbol, weakness, pnl * 100,
                                        getattr(pos, 'holding_days', 0) or 7,
                                        price * qty * 0.997)
                                    # Blacklist: cross-account protection via shared state
                                    from src.utils.module_state import module_state
                                    module_state.blacklist(pos.symbol, "auto-prune", ttl=1800)
                                    self._status["trades_today"] += 1
                                    self._record_trade_memory(pos.symbol, "SELL", "risk_control",
                                        f"Auto-prune: weakness={weakness:.2f}", price, qty,
                                        portfolio_name=pf_name)
                        except Exception:
                            continue

                    # ⭐ 账本 `T4`（B2）：sqlite 路径没有 `_session` ⇒ 走 helper 显式跳过。
                    _commit_portfolio_session(pf)

                    # ── Troop Redeployment ──
                    # ⚠ 账本 `T4`：这一段今天**显式关闭**（`_REDEPLOY_ENABLED`），
                    #   开启条件见该常量上方注释。⛔ 不要顺手把它接活。
                    if _REDEPLOY_ENABLED:
                        total_value = pf.total_value
                        if cash_freed > total_value * 0.02:
                            self._redeploy_cash(pf, pf_name, cash_freed)
            except Exception as e:
                # ⭐ 账本 `T4`（B2）：原来是 `logger.debug` ⇒ 本类的失败在默认日志级别下
                #   **完全不可见**（这正是 T4 藏了两个月的原因）。提到 warning。
                logger.warning("Auto-prune %s failed: %s: %s",
                               pf_name, type(e).__name__, e)

    def _causal_buy_momentum(self, symbol: str, buy_price: float) -> float | None:
        """买点因果动量 pos = (买价-当日至今low)/(当日至今high-当日至今low), 无未来函数。

        用 minute_bars 当日已采分钟线(截止当前, 天然因果)。与 execution_rule_backtester
        的 buy_pos_causal 同口径: hi/lo 取当日至今极值并纳入买价本身, 无区间(一路一字板)
        返回 1.0(强动量)。无分钟线/无区间返回 None(调用方不拦截, 交给观察)。
        """
        try:
            import sqlite3 as _sql
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db", timeout=5)
            rows = _c.execute(
                "SELECT high, low FROM minute_bars WHERE code=? AND substr(timestamp,1,10)=?",
                (symbol, str(date.today()))).fetchall()
            _c.close()
            if not rows:
                return None
            hi = max(float(r[0]) for r in rows)
            lo = min(float(r[1]) for r in rows)
            hi, lo = max(hi, buy_price), min(lo, buy_price)
            if hi <= lo:
                return 1.0
            return (buy_price - lo) / (hi - lo)
        except Exception:
            return None

    def _get_stock_ret_5d(self, symbol: str) -> float:
        """Get 5-day return for a stock from factor table."""
        try:
            import sqlite3
            conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
            cur = conn.execute(
                "SELECT ret_5d FROM daily_factor WHERE symbol=? AND trade_date=?",
                (symbol, str(date.today()))
            )
            row = cur.fetchone()
            conn.close()
            if row and row[0] is not None:
                return float(row[0])
        except Exception:
            pass
        return 0.0

    def _redeploy_cash(self, pf, pf_name: str, cash_freed: float):
        """Reinvest freed cash into top-ranked non-held stock with risk checks (#6)."""
        try:
            from src.agent.radar_engine import RadarEngine
            from src.simulation.paper_broker import PaperBroker
            from src.simulation.constraints import (
                check_price_limit, check_circuit_breaker,
                check_st_stock, check_board_lot, _detect_market_from_symbol,
            )

            radar = RadarEngine()
            top = radar.rank_all_stocks(50)
            held = {p.symbol for p in pf.get_active_positions()}
            candidates = [s for s in top if s["symbol"] not in held]

            for best in candidates[:3]:  # Try top 3, first one that passes checks
                price = self._get_current_price(best["symbol"])
                if not price or price <= 0:
                    continue

                max_invest = min(cash_freed, pf.total_value * 0.12)
                qty = int(max_invest / price / 100) * 100
                if qty < 100:
                    continue

                # ── CRITICAL FIX #6: Risk checks before redeployment ──
                market = _detect_market_from_symbol(best["symbol"])
                # Price limit check — pre_close 必须用昨收(非现价), 否则 is_limit_up 恒 False 涨停不拦截
                _prev_close = price
                try:
                    import sqlite3 as _sql
                    _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                    _r = _c.execute("SELECT pre_close FROM stock_daily WHERE code=? AND pre_close>0 ORDER BY date DESC LIMIT 1", (best["symbol"],)).fetchone()
                    _c.close()
                    _prev_close = float(_r[0]) if _r else price
                except Exception:
                    _prev_close = price
                limits = check_price_limit(best["symbol"], price, _prev_close, market)
                if limits.get("is_limit_up", False):
                    continue
                # Board lot (symbol-aware: 科创板/北交所 1股递增)
                lot_ok, adj_qty = check_board_lot(qty, symbol=best["symbol"])
                if not lot_ok:
                    continue
                qty = adj_qty

                # Use PaperBroker for proper audit trail (#7)
                # #142 修(09-18): session 内同 symbol 重复 BUY 去重 —— 本路径是 08-13 `000063`
                # 的重复源（`_auto_prune_positions` 每 15min 触发两次 → `_redeploy_cash` 两次，
                # 14:30:09 与 14:45:43 各买 1700 股）。`_session_bought` 判定在**落单前**。
                if self._session_bought(best["symbol"]):
                    logger.info("Redeploy %s: 跳过 %s —— 30min 内已买过 (#142)",
                                pf_name, best["symbol"])
                    continue
                broker = PaperBroker(pf)
                result = broker.place_order(
                    symbol=best["symbol"], direction="BUY",
                    quantity=qty, limit_price=price, order_type="MARKET",
                    notes="radar_redeploy",
                )
                if result and result.get("success"):
                    logger.info("Redeploy %s: ¥%.0f → BUY %s %d股 @ ¥%.2f (Z=%.3f)",
                               pf_name, cash_freed, best["symbol"], qty, price, best.get("Z", 0))
                    self._status["trades_today"] += 1
                    self._mark_bought(best["symbol"])   # #142: 记入 session 去重表
                    return  # Success — stop trying more candidates
        except Exception as e:
            logger.debug("Redeploy %s: %s", pf_name, e)

    def _collect_core_minute(self):
        """后台线程入口: 核心股 + Top15 ETF + 涨停热池 的 1 分钟快照采集。

        从主循环 _tick 抽离, 因 get_stock_quotes 同步无超时(08-25 曾卡 21 分钟),
        在主循环会阻塞心跳 last_tick → 触发 health_monitor force_restart 死循环。
        后台跑(daemon 线程), 主循环不卡, 心跳持续推进。单线程节流由 _tick 的
        _core_minute_th/_last_core_minute_ts 守卫, 避免重叠启动。
        """
        try:
            from src.ml.minute_collector import MinuteBarCollector
            from src.data.sources.sina_client import SinaClient
            sc_col = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            # Core stocks + active ETF pool (Top 15) — ETF T+0 pulse capture
            collect_symbols = [
                "000001","600519","000858","300750","601318","600036","000333","002415",
                "601012","603259","688981","300059","000725","000063","600030","601398"
            ][:8]
            # Append active ETF pool (cached, Top 15 by amount)
            if self._cached_etf_pool:
                collect_symbols.extend(self._cached_etf_pool[:15])
            # Append 涨停候选热池(涨幅>=5%, 由全宇宙采集每 5 分钟更新) → 1 分钟细粒度
            _hot = getattr(self, "_hot_pool", None) or []
            if _hot:
                collect_symbols.extend(_hot)
            # ⚠ 2026-09-30（账本 `W7`）：本行原为**裸调** ⇒ 同一不变量的又一例。
            #   ⭐ 同类里 **`_check_all_stop_loss` 早已包了**（`_bounded_fetch(…,"stop-loss-quotes")`）
            #     ⇒ ⚠ 这一处是被漏掉的（准则 17「半个修复」）。
            #   ⭐ 包一层安全：下一行 `if top_stocks is not None and len(top_stocks) > 0:`
            #     **本来就容忍拿不到** ⇒ 不引入新失败模式 ✓
            top_stocks = self._bounded_fetch(
                lambda: sc_col.get_stock_quotes(collect_symbols), "core-minute-quotes")
            if top_stocks is not None and len(top_stocks) > 0:
                MinuteBarCollector().collect_snapshot(top_stocks)
        except Exception:
            pass

    def _collect_full_universe(self):
        """后台线程入口: 全宇宙分钟快照采集 + 涨停候选热池更新(见 _tick 节流)。"""
        try:
            from src.ml.minute_collector import MinuteBarCollector
            q = MinuteBarCollector().collect_full_universe()
            if q is not None and len(q):
                # 涨停候选(涨幅>=5%): 存入热池, 供下一轮 1 分钟采集抓细粒度。
                try:
                    hot = q[q["change_pct"] >= 5.0]["code"].tolist()
                    self._hot_pool = hot
                except Exception:
                    hot = []
                logger.info("全宇宙分钟采集: %d 只, 涨停候选 %d 只", len(q), len(hot))
        except Exception as e:
            # ⚠ 2026-09-21：原来是 `logger.debug` ⇒ **生产级别下整条采集路径失败而无声**
            #   （09-21 那次停摆 91 分钟，各层日志里一条都搜不到，根因就是这一类）。
            logger.warning("全宇宙分钟采集失败: %s", e, exc_info=True)

    def _should_force_liquidate(self, current_time, today) -> bool:
        """14:50–14:55 窗口内、且**当日尚未执行**强制清仓 → True。

        存在理由（修 E1, 2026-09-17）:
          原实现用 `_liquidated_today` 这个**布尔**标志、且**永不比较日期** ——
          进程活过午夜后它永久为 True ⇒ 次日起 14:50 强制清仓被**静默跳过**,
          猎豹每日风控锚点失效、仓位可累积超风险限额。
          `web_server` 是常驻进程(实测 14:57 启动、跨午夜), 所以触发条件是**常态**。

        修法: 对齐相邻 `_overnight_gap_checked`(见 `_tick`) 的模式 —— 存**日期**并比较。
        `getattr(..., None)` 同时兜住「首次运行(无属性)」与「异常值(None)」两种情形,
        两者都视为「当日未做」⇒ **fail-safe 方向是执行清仓**, 而非跳过。
        """
        if not (dt_time(14, 50) <= current_time <= dt_time(14, 55)):
            return False
        return getattr(self, "_liquidated_today", None) != today

    def _force_liquidate_hunter(self):
        """Force-liquidate all hunter (main_paper) stock positions at 14:50.

        Only sells stocks (T+1), NOT ETFs (T+0). Skip limit-down stocks.
        Uses PaperBroker for proper audit trail.
        """
        try:
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            from src.simulation.constraints import check_price_limit, _detect_market_from_symbol
            from src.data.sources.sina_client import SinaClient

            with PaperPortfolio(use_sqlite3=True, name="main_paper") as pf:
                positions = pf.get_active_positions()
                if not positions:
                    return

                # Get current prices
                symbols = [p.symbol for p in positions]
                sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
                # ⚠ 2026-09-30（账本 `W7` 的「循环外」出网普查）：本行原来是**裸调** ⇒
                #   它是本文件「**tick 线程上的同步无界网络调用**」的第 **6** 处
                #   （⭐ 前 5 处同修法；⚠ 普查看不见它，因为它不在循环里）。
                #   ⭐ **包一层安全吗**：下一行 `if quotes is not None and len(quotes) > 0:`
                #     **本来就把「拿不到」当正常态**，而更下游 `price_map.get(sym, …)` 又回退到
                #     「最新记录价 → 成本价 → 0（≤0 则跳过）」⇒ ⭐ **「拿不到」今天就已可达，
                #     ⛔ 不是本次新引入的状态** ✓
                #   ⭐ **为什么不包更坏**：卡住 ⇒ tick 停 ⇒ 心跳停 ⇒ watchdog 杀进程 ⇒
                #     ⚠ **这一轮强平【静默地没发生】**（⚠ 外部复核逐字：「纸面交易先保强平闭环
                #     和进程存活…静默漏平+被杀不可接受」）✓
                #   ⚠ 而**超时后的回退价【不许静默】**（同一条外部复核）：下一段会**显式告警** ✓
                quotes = self._bounded_fetch(
                    lambda: sc.get_stock_quotes(symbols), "force-liquidate-quotes")
                if quotes is None:
                    logger.warning("强平取价【失败/超时】⇒ %d 个持仓将用【回退价】"
                                   "（最新记录价 → 成本价；≤0 则跳过该标的）", len(symbols))
                price_map = {}
                if quotes is not None and len(quotes) > 0:
                    for r in quotes.itertuples():
                        price_map[str(r.code)] = float(r.price)

                broker = PaperBroker(pf)
                liquidated = 0
                skipped = 0
                _fallback_px: list = []   # ⚠ 用回退价成交的标的（结尾汇总告警，⛔ 不静默）

                for pos in positions:
                    # ⚠ 2026-09-30（账本 `W7`）：**「回退价」不许静默** —— 与上面那条告警配对。
                    #   ⭐ 表达式【逐字未动】（⛔ 不改行为）：`.get(key, default)` 的语义是
                    #   「key 不在才用 default」⇒ 用一个 in 判定**只做标记**，⛔ 不改取值 ✓
                    _had_live = pos.symbol in price_map
                    price = price_map.get(pos.symbol, pos.current_price or pos.avg_cost or 0)
                    if price <= 0:
                        continue
                    if not _had_live:
                        _fallback_px.append((pos.symbol, price))

                    # Skip ETFs (T+0, codes starting with 1 or 5)
                    if pos.symbol[0] in ("1", "5"):
                        skipped += 1
                        continue

                    # Skip limit-down stocks (can't sell) — pre_close 用昨收否则 is_limit_down 恒 False
                    market = _detect_market_from_symbol(pos.symbol)
                    _prev_close = price
                    try:
                        import sqlite3 as _sql
                        _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                        _r = _c.execute("SELECT pre_close FROM stock_daily WHERE code=? AND pre_close>0 ORDER BY date DESC LIMIT 1", (pos.symbol,)).fetchone()
                        _c.close()
                        _prev_close = float(_r[0]) if _r else price
                    except Exception:
                        _prev_close = price
                    limits = check_price_limit(pos.symbol, price, _prev_close, market)
                    if limits.get("is_limit_down", False):
                        skipped += 1
                        continue

                    # ⚠ 2026-11-07（账本 `951`）：只取 available_qty，⛔ 不回退 total_qty。
                    #   本函数的 docstring 自己声明 "Only sells stocks (T+1)"，而
                    #   `available_qty or total_qty` 在 T+1 当日买入（可卖 0）时会拿
                    #   total_qty 下一张**必被 T+1 闸拒**的单 ⇒ 声明不实、且往撮合层
                    #   塞废单。可卖为 0 时走下面 qty<100 的早退（不下单，⛔ 不是按 0 股下单）。
                    qty = int(pos.available_qty or 0)
                    if qty < 100:
                        continue

                    try:
                        result = broker.place_order(
                            symbol=pos.symbol, direction="SELL",
                            quantity=qty, limit_price=price,
                            order_type="MARKET",
                            notes=f"force_liquidate_14:50_holding_{pos.holding_days or 0}d",
                        )
                        if result and result.get("success"):
                            liquidated += 1
                            logger.info("Force liquidate: %s %d股 @ %.2f",
                                       pos.symbol, qty, price)
                            # 成交记忆: 14:50 强制清仓是真实成交, 必须进记忆。
                            # (09-04 三笔 force_liquidate 成交但 0 条记忆 = 此处漏记,
                            #  导致学习系统对「T+1 时间止损清仓」失明)
                            self._record_trade_memory(
                                pos.symbol, "SELL", "risk_control",
                                f"force_liquidate_14:50_holding_{pos.holding_days or 0}d",
                                price, qty,
                                portfolio_name="main_paper",
                                order_id=result.get("order_id"))
                        else:
                            logger.debug("Force liquidate skip %s: %s",
                                        pos.symbol, result.get("reason","?"))
                    except Exception as e:
                        logger.warning("Force liquidate %s: %s", pos.symbol, e)

                if liquidated > 0 or skipped > 0:
                    logger.info("Force liquidation: %d sold, %d skipped (ETF/limit-down)",
                               liquidated, skipped)
                # ⚠ 2026-09-30（账本 `W7`）：**「用回退价成交」必须可审计**（外部复核逐字：
                #   「超时回退价必须…**告警**，错价可审计，静默漏平+被杀不可接受」）
                #   ⇒ ⭐ 汇总一条（⛔ 不逐标的刷屏），让事后能分清哪些成交价**不是实时价** ✓
                if _fallback_px:
                    logger.warning("⚠ 强平用了【回退价】的标的 %d 个（非实时价，价格来源="
                                   "最新记录价或成本价）: %s",
                                   len(_fallback_px),
                                   ", ".join("%s@%.2f" % (s, p) for s, p in _fallback_px[:10]))
        except Exception as e:
            logger.warning("Force liquidation error: %s", e)

    # 取价单次硬截止（秒）。15 是**算出来的**，不是拍的：
    #   ① 必须低于看门狗的 FROZEN 线（`watchdog_probe.py:6`：`last_tick` 停滞 >300s）：15 ≪ 300 ✔
    #   ② 调用点是 `for best in candidates[:3]` ⇒ 最坏 3×15 = **45s < SCAN_INTERVAL(60s)** ⇒ 不撑爆一个 tick ✔
    #   ③ 与本文件原先的 `urlopen(timeout=15)` 意图一致 ⇒ 不误杀"合法地慢"的取价
    _QUOTE_DEADLINE_S = 15

    # 被截止丢弃的取价线程**上限**。
    # ⚠ **为什么必须有它**（准则 13「准入 ≠ 清理」）：
    #   Python **杀不掉卡死的线程** ⇒ "等超时就放弃"是唯一手段 ⇒ 那个线程**永久驻留**。
    #   而调用点每 15 分钟最多发起 3 次 ⇒ 源持续不可用时 **每 15 分钟漏 3 个、单调累积**。
    #   ⇒ 截止只管"每次调用不卡 tick"，**不管"已经漏出去的那些谁清"** —— 那半个在这里补上：
    #     在**准入侧**设上限，并**每次调用先回收已结束的**（`_quote_threads` 裁剪）。
    #   6 = 两个 tick 周期(2×3) 的余量：超过它说明源**持续**不可用，此时再发起没有意义。
    _QUOTE_THREADS_MAX = 6

    def _bounded_fetch(self, fn, label: str, deadline: float | None = None):
        """在 daemon 线程里跑 `fn()`，最多等 `deadline` 秒。**超时/异常/触顶都返回 `None`**。

        ## 为什么把它抽出来（而不是第四处再抄一遍）

        这个形状（**tick 线程上的同步无界网络调用**）在本文件已经出现**四次**：
          1. 核心股分钟采集（第一处，已修：搬后台线程）
          2. 批量行情抓取（第二处，已修：30s 超时 + 非阻塞 shutdown）
          3. `_get_current_price`（N13，已修）
          4. `chart_math` 取日线（`_execute_trading_cycle` 里 `signals[:3]` 逐个 `get_stock_daily`）
        **逐处复制同样的一段 = 准则 17 说的「半个修复」**：下一处出来时没人知道要去哪加。
        ⇒ 抽成一个复用件，**新调用点只要包一层**，且**共用同一份在册表与上限**。

        ⚠ **必须是"调用方侧的截止"**：`urlopen(timeout=15)` 在 Windows SSL read 卡死时**不生效**
          （本文件 08-25 事故注释），只有另起线程才真能封顶。
        ⚠ **用 daemon 线程而不是 `ThreadPoolExecutor`**：executor 的 worker **默认非 daemon**，
          Python 的 atexit 会 **join** 它们 ⇒ 卡死的 worker 会拖住解释器退出。
        ⚠ **先回收、再准入**（准则 13）：每次调用先把跑完的从在册表划掉；活着的计入上限
          —— 否则"超时就放弃"就是**只准入不回收**，源持续不可用时线程无界累积。

        ⭐ **2026-10-06（账本 `A115`）：实现在 `src/utils/bounded_call.py`，本方法现在只是
          【一层委托】** —— 理由：`A115` 那个调用点（`src/simulation/dual_portfolio.py`
          取实时价）在**另一个类**里，拿不到 `self`；⚠ 而就地再抄一遍正是上面那句「半个修复」，
          ⛔ 且抄漏了回收/上限就会把「调用线程被占住」换成「卡死线程无界累积」
          （外部顾问 2026-10-06 逐条点过这两种坏法）。
        ⚠ **在册表仍归本实例**（`self._quote_threads`）：两条既有测试把它钉成每实例一个
          （`test_get_current_price_deadline.py` 的 `_live_quote_threads` · `test_tick_net_bounded.py`），
          改归属会让那两条断言**空满足** ⇒ ⛔ 不替调用方决定归属。
        """
        deadline = self._QUOTE_DEADLINE_S if deadline is None else deadline
        reg = getattr(self, "_quote_threads", None)
        if reg is None:
            reg = self._quote_threads = []          # 懒建（`_BareDaemon` 夹具不设它）
        return bounded_call(fn, label, deadline, registry=reg, cap=self._QUOTE_THREADS_MAX)

    def _get_current_price(self, symbol: str) -> float:
        """取最新价（**有硬截止**）。超时/失败都返回 `0.0`，而调用点`:1974` 已有
        `if not price or price <= 0: continue` ⇒ **超时 = 跳过该候选，不下单**。

        ## 为什么要在这里加截止（N13，2026-09-23 普查查出）

        `_tick`（**tick 线程**，每 15 分钟）→ `_auto_prune_positions` → `for candidates[:3]`
        → **本函数** → `sc.get_stock_quotes([symbol])`。
        而本文件 `:531` 自己的注释写着：`get_stock_quotes` **无硬超时，Sina 慢时曾卡 21 分钟**。
        `:540`/`:588` 的两个 `_stuck` 守卫**只护两个采集线程，护不到 `_tick`**
        ⇒ tick 阻塞 ⇒ `last_tick` 变旧 ⇒ **watchdog 判 FROZEN 杀掉**（与 08-25 同款症状）。

        ⚠ **同类缺陷，项目自己已经修过两处**（注释里都标了号）：
          · 第一处：核心股分钟采集 ⇒ **搬后台线程**
          · 第二处：批量行情抓取 ⇒ **30s 超时 + 非阻塞 shutdown**
        **本处是第三处，当时没扫到** —— 同一个不变量（tick 线程不应被无界网络调用卡住）
        只落实了两处。见 `docs/backlog-master-20260917.md` N13。

        ⚠ **为什么必须是"调用方侧的截止"，不能只给 `urlopen` 加 timeout**：
          本文件 08-25 事故注释已写明 —— `urlopen(timeout=15)` 在 **Windows SSL read
          卡死时不生效**。⇒ 只有"另起线程 + 等它"才真能封顶。

        ⚠ **为什么用 daemon 线程而不是 `ThreadPoolExecutor`**：同一文件第二处用 executor 是
          **为了 3 路并发吞吐**，这里只有一次调用；而 executor 的 worker **默认非 daemon**，
          Python 的 atexit 会 **join** 它们 ⇒ **卡死的 worker 会拖住解释器退出**。
          `Thread(daemon=True)` 没这个问题。
        """
        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=True, rate_limit_per_minute=300)
            q = self._bounded_fetch(lambda: sc.get_stock_quotes([symbol]), f"quote-{symbol}")
            if q is not None and len(q) > 0:
                return float(q.iloc[0]["price"])
        except Exception:
            pass
        return 0.0

    # ── #142: session 内同 symbol 重复 BUY 去重 ──────────────────────────────
    def _session_bought(self, symbol: str, cooldown_s: int = 1800) -> bool:
        """本 session 内该 symbol 是否**已买过**（默认 30 分钟冷却）。

        实测两例（都是 bug，不是「分批建仓」）：
          · 08-05 `300290` 信号路径 11:14:24 + 11:22:17，各 5000 股，同 `morning_close` session
          · 08-13 `000063` radar_redeploy 14:30:09 + 14:45:43，各 1700 股

        ⚠ **调用点必须判在「每个 signal」这一层，不能判在「每笔订单」前** ——
           猎豹 BUY 走 `place_batch_orders`（同一次拆 3 笔），逐笔判会拦掉第 2/3 笔。
        ⚠ **不动共享的 `place_order`** —— 底层统一去重会影响合法的分批建仓。
        """
        d = getattr(self, "_recent_buys", None) or {}
        last = d.get(symbol)
        return last is not None and (time.time() - last) < cooldown_s

    def _mark_bought(self, symbol: str) -> None:
        """记录「该 symbol 刚刚买过」，供 `_session_bought` 判重。"""
        d = getattr(self, "_recent_buys", None)
        if d is None:
            d = {}
            self._recent_buys = d
        d[symbol] = time.time()

    def _record_trade_memory(self, symbol, direction, strategy, reason, price, quantity,
                             portfolio_name="", order_id=None):
        """Store trade decision with reasoning for later reflection.

        08-27 修三处(审计: 当日 7 笔成交只有 3 笔进记忆, 且 1 笔价格是错的):
          1. **去重键加账户+order_id**。旧指纹是 ``"{方向}:{代码}"``, 按 (类别,日期,指纹)
             去重 → 同日同股同方向只留一条。分批入场(拆 3 笔)后两笔被吞; 更糟的是猎豹与
             鳄鱼同日反向操作同一只股时**跨账户互相吞记忆**(实测猎豹 14:30 卖 300327
             被鳄鱼 09:30 的卖记忆合并掉)。
          2. **价格取真实成交价**。旧实现在撮合前调用、传的是信号价, 实测记 23.39 而
             实际成交 23.27 —— 把「卖在最低点」这类问题记轻了, 污染反思输入。
          3. **内容带账户标签**, 否则回看无法区分是哪只策略干的。
        """
        try:
            from src.agent.memory import AgentMemory
            fill_price, fill_qty = price, quantity
            # 撮合后按 order_id 回查真实成交(可能多笔部分成交 → 取加权均价)
            if order_id:
                try:
                    import sqlite3
                    from src.utils.config_loader import get_data_dir
                    _c = sqlite3.connect(str(get_data_dir() / "database" / "market_data.db"))
                    row = _c.execute(
                        "SELECT SUM(amount), SUM(quantity) FROM sim_trades WHERE order_id=?",
                        (order_id,)).fetchone()
                    _c.close()
                    # ⚠⚠ 2026-09-27（账本 `A107` 的收紧②）—— 原来是 `if row and row[1]:`，
                    #   而 ⭐ **`row and` 那半个合取【恒真】**：聚合查询的 `fetchone()`
                    #   **总是**返回非空元组（⭐ 实测：零行时是 `(None, None)`，而非空元组恒真）
                    #   ⇒ ⚠ 那半个**从不否决** ⇒ ⭐ 实际上只有 `row[1]` 一道守卫。
                    #   ⚠ 读者很容易以为这里有两道守卫（本仓 `work-style-vacuous-criterion-census` 同族：
                    #     **可被空满足的判据**）。
                    #   ⭐ 处置：`row` 那半**保留**（⚠ 它今天恒真，⛔ 但它只在 `fetchone()` 的
                    #     语义【变了】时才起作用 ⇒ 那是**防御**，⛔ 不是死代码；
                    #     ⚠ 而它**不能**再被当成「第二道守卫」—— 真正在守的是**后两个 `is not None`**）。
                    # ⚠ 而它**同时**盖住了另一个真问题：`SUM(amount)` 为该 order_id 名下【全部行】
                    #   都为 NULL 时 = `None` ⇒ ⚠ 旧写法下 `row[0] / row[1]` 抛 `TypeError`
                    #   ⇒ 被下面那行 `except` 吞掉 ⇒ **静默退回信号价**（正是本函数 docstring
                    #   第 2 点要消灭的那种「把问题记轻了」）。
                    # ⭐ 可达性【实测】：当前库内 `SUM(amount) IS NULL` 的 order_id = **0** 个
                    #   （342 条有 order_id 的成交行）⇒ ⚠ **今天不可达，但 A107 记着
                    #   「换列/换表就会张开」** ⇒ 本行是【把守卫做成它看起来的样子】。
                    # ⛔ 本改动【只收紧守卫、⛔ 不新增出声】—— 下面那行 `except` 自带逐字
                    #   「回查失败退回信号价, 不阻断」= **声明有意**，⛔ 不在本条射程内。
                    #   ⭐ **真正零行为变化**的写法 = **嵌套**（⛔ 不是把 `row[0] is not None`
                    #     塞进同一个 `and`）：
                    #     ⚠ 因为 `fill_qty` 在进块【之前】已被赋成**信号量**（`:2435`
                    #     逐字 `fill_price, fill_qty = price, quantity`），
                    #     而 `:2473` 把 `量:{fill_qty}` **写进记忆正文** ⇒
                    #     ⭐ **「守卫拦下不执行」与「执行完再被 except 吞」写出的记忆内容不同**：
                    #       · `row = (None, 300.0)` 时，旧写法**先赋** `fill_qty = 300.0`
                    #         （真实成交累计量）才在除法上抛 ⇒ 记忆里是 `量:300.0`；
                    #       · 若把守卫收成「两个都不为 None 才进」⇒ ⛔ `fill_qty` **保持信号量** ⇒ `量:{quantity}`。
                    #     ⭐ 而 `:2436` 的存在理由逐字是「**可能多笔部分成交 → 取加权均价**」
                    #       ⇒ 300.0 与 quantity **本来就常常不等** ⇒ ⛔ 那**不是**零行为变化。
                    #   ⚠ ⚠ 也⛔ 不要写成 `row[1] is not None` —— 旧写法的第二项是
                    #     **真值判定**（`row[1]`），而 `0.0` **假**但 `0.0 is not None` **真**
                    #     ⇒ 那会**引入**新的行为变化（`fill_qty` 被赋 0.0 且除法 `ZeroDivisionError`）。
                    #   ⇒ 保留 `row[1]` 的真值语义，把被除数加成**真·第二道守卫**。
                    if row and row[1]:
                        fill_qty = row[1]          # ⭐ 先保住旧行为（旧写法在除法前就赋了它）
                        if row[0] is not None:
                            fill_price = row[0] / row[1]
                except Exception:
                    pass  # 回查失败退回信号价, 不阻断
            is_etf = symbol[0] in ("1","5") and len(symbol)==6
            tag = "[ETF]" if is_etf else ""
            acct = f"[{portfolio_name}]" if portfolio_name else ""
            content = (f"{tag}{acct}{direction} {symbol} {strategy} | "
                       f"价格:{fill_price:.2f} 量:{fill_qty} | {reason}")
            key = (f"trade:{portfolio_name}:{order_id}" if order_id
                   else f"trade:{portfolio_name}:{direction}:{symbol}:"
                        f"{datetime.now().strftime('%H%M%S')}")
            mem = AgentMemory()
            mem.smart_remember(
                category="trade_decision",
                content=content[:300],
                # ⚠⚠ 2026-09-29（账本 `A111` · 常设授权 + 外部复核给的形状）：**成交侧必须带 `context`**。
                #   ⚠ 原先**不带** ⇒ 实测该类别 81 行里 **62 行 `context` 落 `None`** ⇒
                #   `backfill_tn_outcomes` 在**第一道守卫**（`if not isinstance(ctx, dict)`）
                #   就 `continue` ⇒ ⭐ **它们永远回填不了，学习环看不见它们**。
                #   ⭐ 而人已经表过态（2026-09-27 逐字）：「**交易应该给学习，不用想都知道**」。
                #
                #   ## ⛔ 只补 `symbol`/`direction` 不够（⭐ 这一条是本条最贵的教训）
                #   写者手上**没有** `signal_date`/`check_date`（那是**信号侧**才有的）⇒
                #   只补一半，那 62 行只会从【第一道】守卫挪到【第三道】（四键任一为空）
                #   ⇒ ⭐ **仍然被 `continue` ⇒ 零收益**（⚠ 同「加完计数器要确认那个数不是 0」）。
                #   ⇒ 所以这里用 **`signal_date = check_date = 成交日`**：一笔成交的 T+N 锚
                #     本来就该是**入场时刻**，⛔ 不是信号日（两者可以差好几天）。
                #
                #   ## ⛔⛔ `record_origin` 是【必须的】，⛔ 不是可选装饰
                #   `compute_tn_signal_accuracy` 逐字叫「**signal** accuracy」⇒ ⭐ 它只认**信号侧**。
                #   不带这个键，成交侧回填出来的 `profitable/loss` 会被它**一起算进 `n_buy`**
                #   ⇒ ⭐ **同一笔交易被算两次（信号侧 pending + 成交侧 executed）而【没有任何症状】**
                #   （⚠ 准则 17：半个修复比没有修复更误导）⇒ ⭐ 下游已同步加了分区。
                context=json.dumps({
                    "symbol": symbol,
                    "direction": direction,
                    "signal_date": str(date.today()),      # ⭐ 锚 = 成交日（入场时刻）
                    "check_date": str(date.today()),
                    "execution_date": str(date.today()),
                    "record_origin": "execution",
                    "anchor": "fill",
                    "source_order_id": order_id,
                    "source_signal_id": None,
                }, ensure_ascii=False),
                outcome="executed",
                importance=0.55,
                date=str(date.today()),
                dedup_key=key,
            )
        except Exception:
            # ⚠⚠ 2026-09-26（账本 `#169`）：原来是**裸 `pass`** —— ⭐ 吞掉之后**没有任何出声**
            #   （无 logger、无 print、函数返回 None）⇒ ⭐ **学习记录写失败这件事，
            #   与「本来就没这条记录」无法区分**（同族：`A16`「跑了但 0 产出报 ok」）。
            #
            #   ## ⛔⛔ 修法边界（照【同名孪生】与三个兄弟的逐字自述，⛔ 别越界）
            #   `src/simulation/async_orders.py::AsyncOrderManager._record_trade_memory`
            #   的 docstring 逐字：「成交后写 trade_decision 记忆(原因 + 信号源),
            #   **失败静默不阻断撮合**」；同模块三个兄弟
            #   （`_persist_pre_gate_signals` / `_log_gate_rejection` /
            #   `_log_gate_rejections_bulk`）也逐字「失败静默(绝不阻断交易)」。
            #   ⇒ ⭐ **只加「出声」，⛔ 绝不 `raise`、⛔ 不返回错误码、⛔ 不改判定**
            #     —— 改成阻断会**违反一条有意为之的裁决**（这是取证分片钉死的边界）。
            #
            #   ## ⭐ 为什么它现在可以独立落（⛔ 不必等别的）
            #   取证分片原以为要绑 `#116①`（「第二条静默路：`smart_remember` 在
            #   `_validate_content` 不通过时 `return -1` 而不抛异常，`except` 抓不到」）。
            #   ⚠ 而 `#116①` **已经落地** ⇒ 那三个 `return -1` 位点现在都会打 warning
            #   ⇒ ⭐ **两条路不再共享代码，前置件已具备**（分片复核后建议：现在就落、别绑）。
            logger.warning("成交记忆写入失败(不阻断撮合): %s %s %s",
                           symbol, direction, strategy, exc_info=True)

    def _persist_signal(self, sig: dict) -> Optional[int]:
        """将信号落库 strategy_signals, 返回 signal id 供订单追溯。

        幂等: 同 (date, symbol, strategy_name) 已存在则更新并返回已有 id,
        避免唯一约束冲突重复插入。失败返回 None(不阻断交易)。
        """
        try:
            import sqlite3 as _sql
            _sym = str(sig.get("symbol", ""))
            _strat = sig.get("strategy_name") or sig.get("source", "unknown")
            _today = str(date.today())
            _dtype = sig.get("direction", "BUY")
            _conf = float(sig.get("confidence", 0.5) or 0.5)
            _reason = (sig.get("reason", "") or "")[:500]
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            try:
                row = _c.execute(
                    "SELECT id FROM strategy_signals WHERE date=? AND symbol=? AND strategy_name=?",
                    (_today, _sym, _strat)).fetchone()
                if row:
                    _sid = int(row[0])
                    _c.execute(
                        "UPDATE strategy_signals SET signal_type=?, confidence=?, reason=? WHERE id=?",
                        (_dtype, _conf, _reason, _sid))
                    _c.commit()
                    return _sid
                cur = _c.execute(
                    "INSERT INTO strategy_signals(date,symbol,strategy_name,signal_type,strength,confidence,reason,is_executed,created_at) "
                    "VALUES(?,?,?,?,?,?,?,0,datetime('now','localtime'))",
                    (_today, _sym, _strat, _dtype, float(sig.get("score", 0) or 0), _conf, _reason))
                _c.commit()
                return int(cur.lastrowid) if cur.lastrowid else None
            finally:
                _c.close()
        except Exception:
            return None

    def _mirror_signals_to_agent_paper(self, signals, portfolio_name, today, session):
        """Shadow-mirror resolved signals to ``agent_paper`` (flag-gated).

        Flag off ⇒ no-op. Flag on + shadow ⇒ DecisionProposed/OrderSubmitted/
        OrderRejected events, never an OrderFilled. The research account path is
        untouched; this mirrors signals into the agent's own account only.
        """
        try:
            from src.agent import agent_flags as _flags
            if not _flags.AGENT_GATEWAY_ENABLED:
                return
            if portfolio_name != "main_paper":
                return
            import hashlib
            import json
            import sqlite3 as _sql
            from src.agent import agent_lessons as _al
            from src.agent import decision_ledger as _dl
            from src.agent import kill_switch as _ks
            from src.agent import pit_snapshot as _ps
            from src.agent import proposal_builder as _pb
            from src.agent import gateway_adapter as _ga
            from src.agent import risk_state as _risk_state
            from src.agent.signal_time import (
                register_minute_bar_snapshot, signal_data_time)

            conn = _dl.connect()
            _dl.init_schema(conn)
            _ps.init_schema(conn)
            _al.init_schema(conn)
            _risk_state.init_schema(conn)
            if _ks.is_halted(conn, scope="agent_paper",
                             since=f"{today}T00:00:00+00:00"):
                conn.close()
                return
            now = _dl.utc_now()
            # The minute-bar source's own watermark, independent of the quote
            # time. Register it only when a real bar exists: a dead collector
            # leaves a stale bar, which the required-sources gate must see; we
            # never fabricate one (N2).
            _bar_ts = None
            try:
                _mb = _sql.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db", timeout=5)
                try:
                    _mb_row = _mb.execute(
                        "SELECT MAX(timestamp) FROM minute_bars").fetchone()
                    _raw_bar_ts = str(_mb_row[0]) if _mb_row and _mb_row[0] else None
                finally:
                    _mb.close()
                if _raw_bar_ts:
                    _bar_dt = datetime.fromisoformat(_raw_bar_ts)
                    if _bar_dt.tzinfo is None:
                        # minute_bars stores local wall-clock time (datetime.now()).
                        _bar_dt = _bar_dt.astimezone()
                    _bar_ts = _bar_dt.isoformat(timespec="seconds")
            except Exception:
                _bar_ts = None
            register_minute_bar_snapshot(conn, _bar_ts, today, now)

            _quote_times = getattr(self, "_quote_data_time_by_symbol", None) or {}
            # SELL must be backed by a holding in the agent's own account.
            # Otherwise every mirrored anomaly SELL becomes an over_available
            # reject (the 2001-reject noise observed on 2026-12-09).
            _agent_held = None
            try:
                _hq = _sql.connect(
                    r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
                try:
                    _agent_held = {str(row[0]) for row in _hq.execute(
                        "SELECT pos.symbol FROM sim_positions pos"
                        " JOIN sim_portfolios p ON p.id=pos.portfolio_id"
                        " WHERE p.name='agent_paper' AND pos.total_qty>0")}
                finally:
                    _hq.close()
            except Exception:
                logger.exception("agent shadow mirror: holdings read failed")
            for sig in signals[:10]:
                symbol = str(sig.get("symbol", "") or "")
                side = str(sig.get("direction", "BUY") or "BUY")
                if not symbol or side not in ("BUY", "SELL"):
                    continue
                if side == "SELL" and (
                        _agent_held is None or symbol not in _agent_held):
                    logger.info(
                        "agent shadow mirror: skip %s SELL: no agent holding",
                        symbol)
                    continue
                # Per-symbol data time. With no quote time (e.g. a fallback
                # source) the signal is uncertified: skip it, never stamp it
                # with now or with another symbol's bar (C3, fail closed).
                sig_time = signal_data_time(sig, _quote_times.get(symbol), None)
                if not sig_time:
                    logger.warning(
                        "agent shadow mirror: skip %s %s: no quote data_time",
                        symbol, side)
                    continue
                payload = json.dumps(sig, ensure_ascii=False, sort_keys=True, default=str)
                snap_id = _ps.register_data_snapshot(
                    conn, "daemon_signal", sig_time,
                    f"signal:{today}:{symbol}:{side}", now=now,
                    content_hash=hashlib.sha256(payload.encode("utf-8")).hexdigest(),
                )
                base_conf = float(sig.get("confidence", 0.5) or 0.5)
                feature = str(sig.get("feature") or "signal_confidence")
                new_conf, applied = _al.apply_lessons(
                    conn, base_confidence=base_conf, symbol=symbol,
                    feature=feature, applies_to="entry_confidence",
                )
                did = _pb.propose(
                    conn, account="agent_paper", stage=session, symbol=symbol,
                    intent=side, hypothesis=str(sig.get("reason", ""))[:500],
                    confidence=new_conf,
                    confidence_source="rule", snapshot_id=snap_id,
                    applied_lessons=applied,
                    base_confidence=base_conf,
                )
                qty = int(sig.get("quantity") or sig.get("qty") or 100)
                # market_conn is what turns REDUCE_ONLY on: without it the
                # risk_state checker is skipped and the gate is silently bypassed.
                _mkt = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
                _mkt.row_factory = _sql.Row
                try:
                    _ga.submit_signal(
                        conn,
                        intent_kwargs=dict(
                            decision_id=did, account="agent_paper", symbol=symbol,
                            side=side, quantity=max(100, qty), snapshot_id=snap_id,
                            limit_price=(float(sig.get("price") or sig.get("current_price") or 0) or None),
                        ),
                        shadow=_flags.AGENT_SHADOW_MODE,
                        portfolio_loader=lambda account: None,
                        market_conn=_mkt,
                        max_snapshot_age_seconds=900,
                        now_fn=_dl.utc_now,
                        required_sources={"daemon_signal": 900, "minute_bars": 900},
                    )
                finally:
                    _mkt.close()
            conn.close()
        except Exception:
            logger.exception("agent shadow mirror failed")

    def _persist_pre_gate_signals(self, signals: list, portfolio_name: str) -> None:
        """信号生成阶段终态落库(执行闸门前), 作重放对账真实基准。

        与 _persist_signal(post-gate 执行追溯)互补: 此处捕获「前置过滤后、执行闸门前」
        的完整 A 级信号集(规则+ML+异常+图形+新闻+智能卖/死资金), 打账户 tag(portfolio),
        供 reconcile.signal_recall 按账户取猎豹(main_paper)真实基准, 排除鳄鱼信号污染。

        幂等: INSERT OR IGNORE + 唯一约束(date,symbol,strategy_name,signal_type,portfolio),
        同 tick 重复扫描只记录首见。失败静默(绝不阻断交易)。
        """
        if not signals:
            return
        try:
            import sqlite3 as _sql
            _today = str(date.today())
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            try:
                _c.execute(
                    "CREATE TABLE IF NOT EXISTS pre_gate_signals ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    "date TEXT NOT NULL,"
                    "symbol TEXT NOT NULL,"
                    "strategy_name TEXT NOT NULL DEFAULT 'momentum',"
                    "signal_type TEXT NOT NULL,"
                    "confidence REAL,"
                    "strength REAL,"
                    "reason TEXT,"
                    "portfolio TEXT NOT NULL,"
                    "created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),"
                    "UNIQUE(date, symbol, strategy_name, signal_type, portfolio))"
                )
                rows = []
                for sig in signals:
                    rows.append((
                        _today,
                        str(sig.get("symbol", "")),
                        sig.get("strategy_name") or sig.get("source") or "momentum",
                        sig.get("direction", "BUY"),
                        float(sig.get("confidence", 0.5) or 0.5),
                        float(sig.get("score", 0) or 0),
                        (sig.get("reason", "") or "")[:500],
                        portfolio_name,
                    ))
                _c.executemany(
                    "INSERT OR IGNORE INTO pre_gate_signals "
                    "(date,symbol,strategy_name,signal_type,confidence,strength,reason,portfolio) "
                    "VALUES(?,?,?,?,?,?,?,?)", rows)
                _c.commit()
            finally:
                _c.close()
        except Exception:
            pass

    def _log_gate_rejection(self, sig: dict, gate: str, verdict: str, reason: str,
                            portfolio_name: str) -> None:
        """落库执行闸门逐股拒绝(归因用, V2)。失败静默, 绝不阻断交易。

        verdict 语义(区别于 _persist_pre_gate_signals 的"信号生成"):
        - "reject": 系统判定不该买/卖(真拒绝, 归因到「执行/闸门」维度)
        - "skip_already_positioned": 已建够仓位(不是拒绝, 是已经买过 → 归因时不计为「被拦」)
        - "skip_pending": 已有未成交买单(同上)
        - "skip_conflict": 跨账户冲突(同上)
        signal_id 关联 pre_gate_signals 行, 解决「信号与拒绝是否同 tick」的时点对齐。
        """
        try:
            import sqlite3 as _sql
            _symbol = str(sig.get("symbol", ""))
            if not _symbol:
                return
            _today = str(date.today())
            _stype = sig.get("direction", "BUY")
            _strat = sig.get("strategy_name") or sig.get("source") or "momentum"
            _price = float(sig.get("price", 0) or 0)
            _conf = float(sig.get("confidence", 0.5) or 0.5)
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            try:
                _c.execute(
                    "CREATE TABLE IF NOT EXISTS gate_rejections ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    "date TEXT NOT NULL,"
                    "symbol TEXT NOT NULL,"
                    "portfolio TEXT NOT NULL,"
                    "signal_type TEXT NOT NULL,"
                    "strategy_name TEXT NOT NULL DEFAULT 'momentum',"
                    "gate TEXT NOT NULL,"
                    "verdict TEXT NOT NULL,"
                    "reason TEXT,"
                    "price REAL,"
                    "confidence REAL,"
                    "signal_id INTEGER,"
                    "created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),"
                    "UNIQUE(date, symbol, portfolio, signal_type, gate))"
                )
                # 迁移: 旧表(无 strategy_name/price/confidence)补列(幂等, 列已存在则跳过)
                for _col, _typ in (("strategy_name", "TEXT NOT NULL DEFAULT 'momentum'"),
                                   ("price", "REAL"),
                                   ("confidence", "REAL")):
                    try:
                        _c.execute(f"ALTER TABLE gate_rejections ADD COLUMN {_col} {_typ}")
                    except _sql.OperationalError:
                        pass  # 列已存在
                _c.execute("CREATE INDEX IF NOT EXISTS idx_gate_rejections_date ON gate_rejections(date)")
                _sid = _c.execute(
                    "SELECT id FROM pre_gate_signals WHERE date=? AND symbol=? "
                    "AND signal_type=? AND portfolio=? ORDER BY id DESC LIMIT 1",
                    (_today, _symbol, _stype, portfolio_name)).fetchone()
                _c.execute(
                    "INSERT OR IGNORE INTO gate_rejections "
                    "(date,symbol,portfolio,signal_type,strategy_name,gate,verdict,reason,price,confidence,signal_id) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (_today, _symbol, portfolio_name, _stype, _strat, gate, verdict,
                     (reason or "")[:300], _price, _conf, _sid[0] if _sid else None))
                _c.commit()
            finally:
                _c.close()
        except Exception:
            pass

    def _log_gate_rejections_bulk(self, sigs: list, gate: str, verdict: str, reason: str,
                                  portfolio_name: str) -> None:
        """批量版 `_log_gate_rejection` —— **一次连接 + 一次 commit**。

        ## 为什么必须有它（2026-09-19 **实测**，不是推理）

        `_log_gate_rejection` **每次调用都新开一个 sqlite 连接并 commit**。实测单次
        **8.2 ms**（临时库同构测量，见 scripts/ 会话记录）⇒ 我新加的两处里，
        「冲高未涨停尾巴过滤」一天最多移除 **426** 个 BUY ⇒ **逐条 = 3.50 s**，
        而**批量同连接 = 0.01 s（350×）**。

        ⇒ 那 3.5 s 会**阻塞在交易循环里**，且 426 次 commit = 426 次 WAL 写入
        （与 factor_pnl「database is locked」同源）。
        **我加调用时只说了「幂等且有界」，没量单次成本** —— 这条注释就是那个教训。

        ⚠ 语义与逐条版**完全一致**：同一列集、同一 `INSERT OR IGNORE` + 唯一键
        `(date,symbol,portfolio,signal_type,gate)` ⇒ 每天每 symbol 至多一行。
        ⚠ 同样**失败静默**（绝不阻断交易）。
        """
        if not sigs:
            return
        try:
            import sqlite3 as _sql
            _today = str(date.today())
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            try:
                _c.execute(
                    "CREATE TABLE IF NOT EXISTS gate_rejections ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    "date TEXT NOT NULL, symbol TEXT NOT NULL, portfolio TEXT NOT NULL,"
                    "signal_type TEXT NOT NULL, gate TEXT NOT NULL, verdict TEXT NOT NULL,"
                    "reason TEXT, signal_id INTEGER,"
                    "created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),"
                    "strategy_name TEXT NOT NULL DEFAULT 'momentum', price REAL, confidence REAL,"
                    "UNIQUE(date, symbol, portfolio, signal_type, gate))")
                _rows = []
                for sig in sigs:
                    _symbol = str(sig.get("symbol", ""))
                    if not _symbol:
                        continue
                    _stype = sig.get("direction", "BUY")
                    _strat = sig.get("strategy_name") or sig.get("source") or "momentum"
                    _sid = _c.execute(
                        "SELECT id FROM pre_gate_signals WHERE date=? AND symbol=? "
                        "AND signal_type=? AND portfolio=? ORDER BY id DESC LIMIT 1",
                        (_today, _symbol, _stype, portfolio_name)).fetchone()
                    _rows.append((_today, _symbol, portfolio_name, _stype, _strat, gate,
                                  verdict, (reason or "")[:300],
                                  float(sig.get("price", 0) or 0),
                                  float(sig.get("confidence", 0.5) or 0.5),
                                  _sid[0] if _sid else None))
                if _rows:
                    _c.executemany(
                        "INSERT OR IGNORE INTO gate_rejections "
                        "(date,symbol,portfolio,signal_type,strategy_name,gate,verdict,"
                        "reason,price,confidence,signal_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        _rows)
                    _c.commit()
            finally:
                _c.close()
        except Exception:
            pass

    def _in_overnight_gap_window(self, current_time: dt_time) -> bool:
        """隔夜跳空止损只在开盘窗口(9:30-9:40)执行。

        隔夜跳空信号(open vs prev_close)只在开盘瞬间有效。daemon 重启后若延迟到
        盘中(如14:30)才首次执行, 会用开盘跳空这个过期信号误杀盘中已反弹的持仓股,
        故 9:40 之后一律不补做——宁可错过一次止损, 不用过期信号做当下决策。
        """
        return MORNING_OPEN <= current_time <= OVERNIGHT_GAP_WINDOW_END

    @staticmethod
    def _has_pending_buy(symbol: str, portfolio_name: str) -> bool:
        """该账户该股票是否已有**仍然活着**的未成交买单(异步 pending), 防每个 tick 重复挂单。

        异步订单(batch/limit)下单后持仓不变, 若只按 existing_qty 判断, pending 期间
        每个 tick 都会重复下单, 导致同一信号重复建仓、verify 单堆积、仓位失控。

        ⚠ 2026-11-07（账本 `955`）：原 SQL **没有任何年龄谓词** ⇒ 一张既未成交、
        也不会失败的 pending 单会**永久阻塞**该标的重入。这里加一个**阻塞窗口**:
        只有 `created_at` 在最近 `PENDING_BLOCK_DAYS` 天内的 pending 才算「还活着」。

        ⛔ 注意这里**只收窄「阻塞」的窗口，不回收/不删除、也不改订单状态** ——
        `async_orders` 的模块头自己声明「`pending` 是活的（⛔ 不可删）」,
        且把仍可能成交的挂单改成 cancelled 会让它**永远不再成交**（比暂时阻塞更坏）。
        订单本身照旧由撮合器处理; 本函数只回答「现在还要不要因为它而跳过下单」。

        ⚠ 截止时刻用 `datetime.now()`（与写者 `created_at` 同一个钟、同一种 isoformat，
        字典序可比），⛔ **不用 SQL 的 `datetime('now')`** —— 那是 UTC，差 8 小时。
        """
        import sqlite3 as _sql
        from datetime import datetime, timedelta
        try:
            cutoff = (datetime.now() - timedelta(days=PENDING_BLOCK_DAYS)).isoformat()
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            n = c.execute(
                "SELECT COUNT(*) FROM pending_orders WHERE symbol=? AND portfolio=? "
                "AND status='pending' AND direction='BUY' AND created_at >= ?",
                (symbol, portfolio_name, cutoff)).fetchone()[0]
            c.close()
            return n > 0
        except Exception:
            return False

    def _check_overnight_gap(self):
        """隔夜跳空检查(方案二): 开盘低开2%的持仓股立即止损。

        防止黑天鹅低开后的持续下跌(业绩暴雷/利空)。
        此前只写 overnight_gap_stop 状态不执行, 导致止损空转; 现直接卖出。
        """
        try:
            import sqlite3 as _sql
            from datetime import datetime as _dt
            from src.data.sources.sina_client import SinaClient
            from src.simulation.fee_calculator import calculate_total_fee
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            c.execute("PRAGMA busy_timeout=5000")
            # 持仓股(含两账户 + available_qty, 用于 T+1 校验)
            # 此前 p.name 列不存在(sim_positions 无 name), 且 p.id 被误当 portfolio_id, 导致整个函数静默失效
            rows = c.execute(
                "SELECT pos.portfolio_id, p.name, pos.symbol, pos.total_qty, pos.available_qty, pos.avg_cost "
                "FROM sim_positions pos JOIN sim_portfolios p ON pos.portfolio_id=p.id "
                "WHERE pos.total_qty>0 AND pos.available_qty>=100"
            ).fetchall()
            c.close()
            if not rows:
                return
            symbols = [r[2] for r in rows]
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            # ⚠ 2026-09-30（账本 `W7`）：本行原为**裸调** ⇒ `_check_overnight_gap` 由 `_tick` 调
            #   （⭐ 本函数是 tick 路径），而 `SinaClient(cache_enabled=False)` ⇒ **每次都真出网**。
            #   ⭐ 包一层安全：下一行 `if quotes is None or len(quotes) == 0: return`
            #     **本来就容忍拿不到** ⇒ 不引入新失败模式 ✓
            quotes = self._bounded_fetch(
                lambda: sc.get_stock_quotes(symbols), "overnight-gap-quotes")
            if quotes is None or len(quotes) == 0:
                return
            for _, r in quotes.iterrows():
                sym = str(r["code"])
                open_price = float(r.get("open", 0) or 0)
                prev_close = float(r.get("prev_close", 0) or 0)
                if open_price <= 0 or prev_close <= 0:
                    continue
                gap_pct = (open_price - prev_close) / prev_close
                # 低开>3% 全仓机械止损(真暴雷); 低开2~3% 减半仓(补空白区间, 防洗盘也防暴雷)
                if gap_pct <= -0.02:
                    sell_ratio = 1.0 if gap_pct <= -0.03 else 0.5
                    matches = [x for x in rows if x[2] == sym]
                    # 循环处理所有匹配账户(此前 match[0] 只卖第一行, 同股双账户会漏卖)
                    for pf_id, pf_name, _, total_qty, avail, avg_cost in matches:
                        if FAST_TRACK_READ_ONLY and pf_name in FAST_TRACK_ACCOUNTS:
                            continue  # 研究轨只读: 隔夜跳空止损也尊重 READ_ONLY(09-15 补)
                        qty = int(avail * sell_ratio // 100) * 100
                        if qty < 100:
                            continue
                        # 跌停校验: 跌停开盘时卖不出, 纸面不应记 FILLED
                        if self._is_limit_down(sym, open_price, prev_close):
                            logger.info("隔夜跳空止损跳过 %s: 跌停无法成交", sym)
                            continue
                        logger.warning("隔夜跳空止损 %s(%s): 低开%.1f%%",
                                       pf_name, sym, gap_pct*100)
                        gross = round(open_price * qty, 2)
                        fees = calculate_total_fee(gross, sym, "SELL")
                        net = round(gross - fees["total"], 2)
                        realized = round(net - qty * avg_cost, 2)
                        now = _dt.now().isoformat()
                        c2 = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
                        c2.execute("PRAGMA busy_timeout=5000")
                        c2.execute("UPDATE sim_portfolios SET cash=cash+? WHERE id=?", (net, pf_id))
                        new_qty = total_qty - qty
                        if new_qty > 0:
                            c2.execute("UPDATE sim_positions SET total_qty=?,available_qty=available_qty-?,realized_pnl=COALESCE(realized_pnl,0)+?,current_price=?,market_value=?,unrealized_pnl=? WHERE portfolio_id=? AND symbol=?",
                                (new_qty, qty, realized, open_price, round(new_qty*open_price, 2), round((open_price - avg_cost) * new_qty, 2), pf_id, sym))
                        else:
                            c2.execute("DELETE FROM sim_positions WHERE portfolio_id=? AND symbol=?", (pf_id, sym))
                        cur = c2.execute("INSERT INTO sim_orders(portfolio_id,symbol,direction,order_type,quantity,limit_price,status,notes,placed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                            (pf_id, sym, "SELL", "STOP_LOSS", qty, open_price, "FILLED", f"{pf_name} 隔夜跳空止损", now))
                        oid = cur.lastrowid
                        c2.execute("INSERT INTO sim_trades(order_id,portfolio_id,symbol,direction,quantity,price,amount,commission,stamp_tax,transfer_fee,total_cost,executed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            (oid, pf_id, sym, "SELL", qty, open_price, gross, fees["commission"], fees["stamp_tax"], fees["transfer_fee"], net, now))
                        c2.commit(); c2.close()
                        self._status["trades_today"] += 1
                        self._record_trade_memory(sym, "SELL", "risk_control",
                            f"隔夜跳空止损: 低开{gap_pct*100:.1f}%", open_price, qty,
                            portfolio_name=pf_name)
        except Exception as e:
            logger.debug("隔夜跳空检查: %s", e)

    def _reduce_unlock_risk(self, symbol: str):
        """解禁联动减仓(方案五): 持仓股近期大额解禁 → 减仓50%。"""
        try:
            import sqlite3 as _sql
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            # 找该股票的持仓(哪个账户)
            rows = c.execute(
                "SELECT p.name, pos.available_qty, pos.current_price FROM sim_positions pos "
                "JOIN sim_portfolios p ON pos.portfolio_id=p.id "
                "WHERE pos.symbol=? AND pos.total_qty>0 AND pos.available_qty>=200",
                (symbol,)).fetchall()
            c.close()
            for pf_name, avail, price in rows:
                reduce_qty = int(avail * 0.5 / 100) * 100  # 减仓50%
                if reduce_qty < 100:
                    continue
                with PaperPortfolio(use_sqlite3=True, name=pf_name) as pf:
                    broker = PaperBroker(pf)
                    result = broker.place_order(
                        symbol=symbol, direction="SELL", quantity=reduce_qty,
                        limit_price=price or 0, order_type="MARKET",
                        notes=f"解禁联动减仓50%")
                    if result and result.get("success"):
                        self._record_trade_memory(symbol, "SELL", "risk_control",
                            "解禁联动减仓50%", price or 0, reduce_qty,
                            portfolio_name=pf_name)
                        logger.warning("解禁减仓 %s: %s %d股", pf_name, symbol, reduce_qty)
        except Exception as e:
            logger.debug("解禁减仓 %s: %s", symbol, e)

    def _clear_reduction_risk(self, symbol: str):
        """减持公告联动清仓(方案五): 持仓股近期股东减持预披露 → 强制清仓100%。"""
        try:
            import sqlite3 as _sql
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            # 找该股票的持仓(哪个账户)
            rows = c.execute(
                "SELECT p.name, pos.available_qty, pos.current_price FROM sim_positions pos "
                "JOIN sim_portfolios p ON pos.portfolio_id=p.id "
                "WHERE pos.symbol=? AND pos.total_qty>0 AND pos.available_qty>=100",
                (symbol,)).fetchall()
            c.close()
            for pf_name, avail, price in rows:
                clear_qty = int(avail / 100) * 100  # 清仓100%(按手取整)
                if clear_qty < 100:
                    continue
                with PaperPortfolio(use_sqlite3=True, name=pf_name) as pf:
                    broker = PaperBroker(pf)
                    result = broker.place_order(
                        symbol=symbol, direction="SELL", quantity=clear_qty,
                        limit_price=price or 0, order_type="MARKET",
                        notes="减持公告联动清仓100%")
                    if result and result.get("success"):
                        self._record_trade_memory(symbol, "SELL", "risk_control",
                            "减持公告联动清仓100%", price or 0, clear_qty,
                            portfolio_name=pf_name)
                        logger.warning("减持清仓 %s: %s %d股", pf_name, symbol, clear_qty)
        except Exception as e:
            logger.debug("减持清仓 %s: %s", symbol, e)

    def _check_t3_exit(self):
        """T+3波段固定卖出: 持有>=3天的T+3持仓到点卖出(纪律, 不管盈亏)。"""
        try:
            import sqlite3 as _sql
            from src.simulation.fee_calculator import calculate_total_fee
            conn = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            # 查 T+3 持仓(最近 BUY 订单 notes 含 T+3)且持有>=3天
            rows = conn.execute("""
                SELECT p.symbol, p.total_qty, p.available_qty, p.avg_cost, p.portfolio_id, pf.name
                FROM sim_positions p
                JOIN sim_portfolios pf ON pf.id = p.portfolio_id
                WHERE p.total_qty>0 AND p.available_qty>=100 AND p.holding_days>=3
                AND EXISTS (
                    SELECT 1 FROM sim_orders o WHERE o.symbol=p.symbol
                    AND o.direction='BUY' AND o.notes LIKE '%T+3%'
                )
            """).fetchall()
            conn.close()
            if not rows:
                return

            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            # ⚠ 2026-09-30（账本 `W7`）：本行原为**裸调** ⇒ `_check_t3_exit` 由
            #   `_check_all_stop_loss` 调（⭐ 那条链在 tick 上）。⭐ 包一层安全：下一行
            #   `if quotes is None or len(quotes) == 0: return` **本来就容忍拿不到** ✓
            quotes = self._bounded_fetch(
                lambda: sc.get_stock_quotes([r[0] for r in rows]), "t3-exit-quotes")
            if quotes is None or len(quotes) == 0:
                return
            price_map = {str(r["code"]): (float(r["price"]), float(r.get("prev_close", 0) or 0)) for _, r in quotes.iterrows()}

            from datetime import datetime as _dt
            now = _dt.now().isoformat()
            for sym, total_qty, avail, avg_cost, pf_id, pf_name in rows:
                if FAST_TRACK_READ_ONLY and pf_name in FAST_TRACK_ACCOUNTS:
                    continue  # 研究轨只读: T+3到期卖出也尊重 READ_ONLY(09-15 补)
                _price_info = price_map.get(sym)
                if not _price_info: continue
                current, prev_close = _price_info
                if not current or not avg_cost or avg_cost <= 0:
                    continue
                qty = int(avail // 100) * 100
                if qty < 100:
                    continue
                # 跌停校验: 跌停时卖不出
                if self._is_limit_down(sym, current, prev_close):
                    logger.info("T+3卖出跳过 %s: 跌停无法成交", sym)
                    continue
                gross = round(current * qty, 2)
                fees = calculate_total_fee(gross, sym, "SELL")
                net = round(gross - fees["total"], 2)
                realized = round(net - qty * avg_cost, 2)
                pnl_pct = (current - avg_cost) / avg_cost
                c2 = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                c2.execute("UPDATE sim_portfolios SET cash=cash+? WHERE id=?", (net, pf_id))
                new_qty = total_qty - qty
                if new_qty > 0:
                    c2.execute("UPDATE sim_positions SET total_qty=?,available_qty=available_qty-?,realized_pnl=COALESCE(realized_pnl,0)+?,current_price=?,market_value=?,unrealized_pnl=? WHERE portfolio_id=? AND symbol=?",
                        (new_qty, qty, realized, current, round(new_qty * current, 2),
                         round((current - avg_cost) * new_qty, 2), pf_id, sym))
                else:
                    c2.execute("DELETE FROM sim_positions WHERE portfolio_id=? AND symbol=?", (pf_id, sym))
                cur = c2.execute("INSERT INTO sim_orders(portfolio_id,symbol,direction,order_type,quantity,limit_price,status,notes,placed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (pf_id, sym, "SELL", "MARKET", qty, current, "FILLED",
                     f"T+3波段到期卖出(持有3天 盈亏{pnl_pct:+.1%})", now))
                oid = cur.lastrowid
                c2.execute("INSERT INTO sim_trades(order_id,portfolio_id,symbol,direction,quantity,price,amount,commission,stamp_tax,transfer_fee,total_cost,executed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (oid, pf_id, sym, "SELL", qty, current, gross, fees["commission"], fees["stamp_tax"], fees["transfer_fee"], net, now))
                c2.commit(); c2.close()
                self._status["trades_today"] += 1
                self._record_trade_memory(sym, "SELL", "T+3波段",
                    f"T+3到期卖出 盈亏{pnl_pct:+.1%}", current, qty,
                    portfolio_name=pf_name)
                logger.warning("T+3卖出: %s 持有3天 盈亏%+.1f%%", sym, pnl_pct * 100)
        except Exception as e:
            logger.error("T+3 exit error: %s", e)

    @staticmethod
    def _is_limit_down(symbol: str, price: float, prev_close: float) -> bool:
        """判断是否跌停(跌停时卖不出, 纸面交易不应记 FILLED)。"""
        if not prev_close or prev_close <= 0 or not price or price <= 0:
            return False
        try:
            import sqlite3 as _sql
            from src.simulation.constraints import _detect_market_from_symbol, check_price_limit
            market = _detect_market_from_symbol(symbol)
            # 传 ST 标记, 否则 ST 股(±5%)跌停误判为未跌停（⭐ 名字前缀口径, 总账 #201）
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            _st = _c.execute("SELECT name FROM stocks WHERE code=?", (symbol,)).fetchone()
            _c.close()
            is_st_val = 1 if _st and is_st_name(_st[0]) else 0
            limits = check_price_limit(symbol, price, prev_close, market, is_st_val)
            return bool(limits.get("is_limit_down", False))
        except Exception:
            return False

    @staticmethod
    def _get_is_st(symbol: str) -> int:
        """从 stocks 表查 ST 标记(0=正常, 1=ST, 2=*ST)。

        2026-08-29 修: stocks.is_st 列从不填充(全表只有 0/None, 无 1), 旧实现恒返回 0
        → ST 闸门失效, 13 只 ST 进信号 + 3 只 ST 实际成交(*ST航图/ST荣科/ST任子行)。
        ⭐ 2026-10-08（总账 #201 同批）: **彻底不再读那一列** —— 纯名字前缀(*ST→2, ST→1)。
        """
        try:
            import sqlite3 as _sql
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            r = c.execute("SELECT name FROM stocks WHERE code=?", (symbol,)).fetchone()
            c.close()
            if not r:
                return 0
            name = r[0] or ""
            if name.startswith("*ST") or name.startswith("S*ST"):
                return 2
            if name.startswith("ST") or name.startswith("SST"):
                return 1
            return 0
        except Exception:
            return 0

    @staticmethod
    def _get_sector(symbol: str) -> str:
        """从 stocks 表查申万一级行业(板块集中度闸门用)。查不到返回空串。"""
        try:
            import sqlite3 as _sql
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db", timeout=5)
            r = c.execute("SELECT industry_sw_l1 FROM stocks WHERE code=?", (symbol,)).fetchone()
            c.close()
            return (r[0] or "") if r else ""
        except Exception:
            return ""

    def _check_all_stop_loss(self):
        """Check stop-loss on both portfolios — raw sqlite3, no SQLAlchemy."""
        try:
            import sqlite3 as _sql
            from src.data.sources.sina_client import SinaClient
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            rows = c.execute("SELECT DISTINCT symbol FROM sim_positions WHERE total_qty>0").fetchall()
            c.close()
            if not rows: return
            symbols = [r[0] for r in rows]
            sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
            # ⚠ W8（2026-09-25）：本行原来是一条**无调用方侧截止**的同步网络调用，而它就在
            #   tick 线程上（`_tick:812` 是唯一调用者）⇒ 源卡住会把整个 tick 挂住
            #   ⇒ `last_tick` 停滞 >300s ⇒ liveness 判 frozen ⇒ watchdog 杀进程（停摆）。
            #   改为 `_bounded_fetch`：超时返回 None ⇒ **落进下一行本来就有的空报价早退**
            #   （与今天「Sina 返回空表」**同一条路径、零新失败模式**）。
            #   ⚠ 诚实边界：这一轮的止损/止盈 + `_check_t3_exit` 全跳过 = 「本 tick 不设防」。
            #     可接受的理由是**替代方案严格更差**（不加界 ⇒ 挂到被杀 ⇒ 更长窗口里全缺止损），
            #     详见 docs/handoff-20260925/DIGEST/PLAN-TICK-NET-FIX.md §2-c。
            #   ⛔ 此处**不做**「用旧价降级」：那会同时改掉今天就在跑的 `len(quotes)==0` 路径 = 改口径。
            #   ⚠ `symbols` 是本函数局部、且只取价一次 ⇒ 无循环变量晚绑定问题。
            quotes = self._bounded_fetch(lambda: sc.get_stock_quotes(symbols), "stop-loss-quotes")
            if quotes is None or len(quotes) == 0:
                # ⚠ D2（可观测性，2026-09-25 —— PLAN §2-c 建议项，原计划未实现）：
                #   拿到不报价 ⇒ 本轮的止损/止盈 + `_check_t3_exit` **全跳过**。
                #   ⚠ 这条早退【原来就是静默的】⇒ 「风控整轮被跳过」在外部完全看不见。
                #   ⇒ 留一条时间戳 + 成因，让「本 tick 不设防」可被看见。
                #   ⚠ 两种成因分开记（`None` = 超时/被额度闸门拒绝；空表 = 源正常但没数据）。
                self._status["stop_loss_skipped_ts"] = datetime.now().isoformat(timespec="seconds")
                self._status["stop_loss_skipped_cause"] = (
                    "timeout_or_refused" if quotes is None else "empty_quotes")
                return
            price_map = {}
            for _, r in quotes.iterrows():
                # 存 (现价, 前收盘) 用于跌停校验
                price_map[str(r["code"])] = (float(r["price"]), float(r.get("prev_close", 0) or 0))
            for portfolio_name in ["main_paper", "portfolio_2"]:
                self._check_stop_loss_portfolio_sqlite(portfolio_name, price_map)
            # T+3波段固定卖出(持有3天到点就卖)
            self._check_t3_exit()
        except Exception as e:
            logger.error("Stop-loss batch check error", error=str(e))

    def _check_stop_loss_portfolio_sqlite(self, portfolio_name: str, price_map: dict):
        """Execute stop-loss/take-profit with raw sqlite3."""
        try:
            import sqlite3 as _sql
            from src.simulation.fee_calculator import calculate_total_fee
            from datetime import datetime as dt
            if FAST_TRACK_READ_ONLY and portfolio_name in FAST_TRACK_ACCOUNTS:
                return  # 研究轨只读: 死资金止损/止盈也尊重 READ_ONLY(09-15 补)
            c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            pf = c.execute("SELECT id, cash FROM sim_portfolios WHERE name=?",(portfolio_name,)).fetchone()
            if not pf: c.close(); return
            pf_id, pf_cash = pf
            positions = c.execute(
                "SELECT symbol, total_qty, available_qty, avg_cost, peak_price, holding_days FROM sim_positions WHERE portfolio_id=? AND total_qty>0 AND available_qty>=100",
                (pf_id,)).fetchall()
            # 硬隔离断言: 死资金止损只清投机仓(sim_positions)。防御底仓(红利低波/债券)走
            # ExecutionLedger→exec_positions, 以其登记簿为权威防御清单——即使未来某标的同名
            # 出现在 sim_positions, 也以 exec_positions 为准跳过, 防止稳定底仓被误砍(稳定本就
            # 是底仓设计目标)。当前 exec_positions 空表, 本查询零成本。若将来把防御底仓并入
            # sim_positions 而拆掉 exec_positions, 必须先给 sim_positions 加 is_defensive 列。
            _defensive = {r[0] for r in c.execute(
                "SELECT DISTINCT symbol FROM exec_positions")}
            c.close()

            for pos in positions:
                sym = pos[0]; total_qty = pos[1]; avail = pos[2]; avg_cost = pos[3]
                if sym in _defensive:
                    continue  # 防御底仓登记簿命中, 永不进死资金止损/止盈/移动止盈
                peak = pos[4] or 0.0
                holding_days = pos[5] or 0
                _price_info = price_map.get(sym)
                if not _price_info: continue
                current, prev_close = _price_info
                if not current or not avg_cost or avg_cost <= 0: continue
                pnl_pct = (current - avg_cost) / avg_cost
                if avail < 100: continue

                # 更新峰值(移动止盈用), 且持久化
                if current > peak:
                    peak = current
                    try:
                        _pc = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                        _pc.execute("UPDATE sim_positions SET peak_price=? WHERE portfolio_id=? AND symbol=?",
                                    (peak, pf_id, sym))
                        _pc.commit(); _pc.close()
                    except Exception:
                        pass

                acct = "hunter" if portfolio_name == "main_paper" else "validator"
                sl_pct = _get_stop_loss_pct("momentum", acct, sym)
                tp_pct = _get_take_profit_pct("momentum", acct, sym)
                # ── 账户差异化(震荡市: 亏更少 > 赚更多) ──
                # 移动止盈回撤: 猎豹分钟级3%快速锁利, 鳄鱼日线级5%容忍波动
                trail_pct = 0.03 if acct == "hunter" else 0.05
                # 止盈仓位: 猎豹50%(快周转), 鳄鱼30%(保守锁利, 剩余70%走移动止盈)
                tp_ratio = 0.5 if acct == "hunter" else 0.3

                if holding_days > 10 and abs(pnl_pct) < 0.03:
                    # ── 死资金时间止损(指控③根因修复): 持有>10日且 |盈亏|<3% → 换仓 ──
                    # 09-11 实锤: 鳄鱼死拿 513310 ETF 12日(区间-2%~+4%震荡)卖在底部。
                    # 根因=止损(-5%)/止盈(+15%)/峰值回撤(5%)三阈值留出「死区」: 震荡仓永不触发。
                    # 走不动的仓不是赢家, 是机会成本; 10日后清掉, 不等 +15% 止盈的幻觉。
                    # ⚠ 作用域: 本规则只扫 sim_positions(纸面投机仓), 不碰 exec_positions
                    # (红利低波/债券底仓走 ExecutionLedger→exec_positions, 结构性隔离)。
                    # sim_positions 里的 ETF 都是投机入场(如 513310 中韩半导体ETF 08-25
                    # closing_rush 追涨), 死资金止损对它们适用。若将来把防御底仓并进
                    # sim_positions, 必须先加「底仓/投机」标签, 否则稳定底仓会被误砍(稳定
                    # 本就是底仓设计目标)。
                    qty = avail; reason = f"死资金时间止损(持{holding_days}d盈亏{pnl_pct:+.1%})"
                elif pnl_pct <= -sl_pct:
                    qty = avail; reason = f"止损{pnl_pct:.1%}"
                elif pnl_pct >= tp_pct:
                    qty = int(avail * tp_ratio / 100) * 100
                    if qty < 100: continue
                    reason = f"止盈+{pnl_pct:.1%}({tp_ratio:.0%}仓)"
                elif peak > avg_cost and (current - peak) / peak <= -trail_pct and pnl_pct > 0:
                    # 峰值回撤止盈: 猎豹3%/鳄鱼5%回撤且曾盈利 → 清仓锁利
                    qty = avail; reason = f"峰值回撤止盈(峰{peak:.2f}→现{current:.2f},回撤{trail_pct:.0%})"
                else: continue

                # 跌停校验: 跌停时卖不出, 纸面不应记 FILLED
                if self._is_limit_down(sym, current, prev_close):
                    logger.info("止损/止盈跳过 %s: 跌停无法成交", sym)
                    continue

                gross = round(current * qty, 2)
                fees = calculate_total_fee(gross, sym, "SELL")
                net = round(gross - fees["total"], 2)
                from src.simulation.matching import compute_realized_pnl
                realized = compute_realized_pnl(gross, fees["total"], qty, avg_cost)
                now = dt.now().isoformat()
                c2 = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                # ⚠ C5（2026-09-24 用户点名授权）：本块原先**裸写**——任一条 execute 抛
                #   （盘满 = `database or disk is full` 是最现实的那种）⇒ 异常冒到本函数外层
                #   `except` ⇒ **`c2` 永不关闭、写事务一直开着** ⇒ 每 tick 泄漏一连接 + 一个
                #   未提交写事务 ⇒ 自加剧锁竞争。修法照
                #   `work-style-long-txn-across-io-starves-writers:36`「异常退避前先 rollback()」。
                # ⚠ `close()` 移进 `finally`：原来只在成功路径 `:3015` 调，失败路径没有。
                try:
                    c2.execute("UPDATE sim_portfolios SET cash=cash+? WHERE id=?",(net,pf_id))
                    new_qty = total_qty - qty
                    if new_qty > 0:
                        c2.execute("UPDATE sim_positions SET total_qty=?,available_qty=available_qty-?,realized_pnl=COALESCE(realized_pnl,0)+?,current_price=?,market_value=?,peak_price=?,unrealized_pnl=? WHERE portfolio_id=? AND symbol=?",
                            (new_qty,qty,realized,current,round(new_qty*current,2),peak,round((current - avg_cost) * new_qty, 2),pf_id,sym))
                    else:
                        c2.execute("DELETE FROM sim_positions WHERE portfolio_id=? AND symbol=?",(pf_id,sym))
                    # 止损打 STOP_LOSS 标记, 止盈/回撤止盈保持 MARKET(notes 已含原因)
                    _otype = "STOP_LOSS" if pnl_pct < 0 else "MARKET"
                    cur = c2.execute("INSERT INTO sim_orders(portfolio_id,symbol,direction,order_type,quantity,limit_price,status,notes,placed_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (pf_id,sym,"SELL",_otype,qty,current,"FILLED",f"{portfolio_name} {reason}",now))
                    oid = cur.lastrowid
                    c2.execute("INSERT INTO sim_trades(order_id,portfolio_id,symbol,direction,quantity,price,amount,commission,stamp_tax,transfer_fee,total_cost,executed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (oid,pf_id,sym,"SELL",qty,current,gross,fees["commission"],fees["stamp_tax"],fees["transfer_fee"],net,now))
                    c2.commit()
                except BaseException:
                    try:
                        c2.rollback()
                    except Exception:
                        pass
                    raise
                finally:
                    try:
                        c2.close()
                    except Exception:
                        pass
                self._status["trades_today"] += 1
                self._record_trade_memory(sym, "SELL", "risk_control", reason, current, qty,
                    portfolio_name=portfolio_name)
                logger.warning("STOP LOSS: %s %s %.1f%% qty=%d net=%.2f", portfolio_name, sym, pnl_pct*100, qty, net)
                # 推送告警(飞书/钉钉, per-symbol 10分钟冷却防部分止盈连续 tick 刷屏)
                try:
                    import time as _time
                    _notified = getattr(self, '_stop_notified', {})
                    if _time.time() - _notified.get(sym, 0) > 600:
                        _notified[sym] = _time.time()
                        self._stop_notified = _notified
                        from src.utils.notify import get_notifier
                        get_notifier().send(
                            f"{'止损' if pnl_pct < 0 else '止盈'}告警",
                            f"**{portfolio_name}** {sym} {reason}\n\n"
                            f"盈亏 {pnl_pct:+.1%} | 数量 {qty}股 | 现价 {current:.2f} | 净额 {net:.2f}",
                        )
                except Exception:
                    pass
        except Exception as e:
            logger.error("Stop-loss %s: %s", portfolio_name, e)

    def _check_stop_loss(self, portfolio_name: str = "main_paper"):
        """Check and EXECUTE stop-loss / take-profit on a specific portfolio.
        (Legacy method — kept for backward compat, prefer _check_all_stop_loss)"""
        try:
            from src.simulation.portfolio import PaperPortfolio
            from src.simulation.paper_broker import PaperBroker
            from src.simulation.fee_calculator import calculate_total_fee
            from src.data.sources.sina_client import SinaClient
            with PaperPortfolio(use_sqlite3=True, name=portfolio_name) as portfolio:
                positions = portfolio.get_active_positions()
                if not positions:
                    return
                symbols = [p.symbol for p in positions]
                sc = SinaClient(cache_enabled=False, rate_limit_per_minute=300)
                # ⚠ 2026-09-30（账本 `W7`）：本行原为**裸调**（⚠ 本方法标注为 legacy，
                #   但**仍可被调用** ⇒ 仍是 tick 上的一次无界出网）。⭐ 包一层安全：
                #   下一行 `if quotes is None or len(quotes) == 0: return` 本来就容忍拿不到 ✓
                quotes = self._bounded_fetch(
                    lambda: sc.get_stock_quotes(symbols), "stop-loss-legacy-quotes")
                if quotes is None or len(quotes) == 0:
                    return
                price_map = {}
                for _, r in quotes.iterrows():
                    price_map[str(r["code"])] = float(r["price"])

                for pos in positions:
                    current = price_map.get(pos.symbol)
                    if not current or not pos.avg_cost or pos.avg_cost <= 0:
                        continue
                    pnl_pct = (current - pos.avg_cost) / pos.avg_cost
                    qty = int(pos.available_qty or 0)
                    if qty < 100:
                        continue

                    strategy = getattr(pos, 'strategy_name', None) or "momentum"
                    acct = "hunter" if portfolio_name == "main_paper" else "validator"
                    sl_pct = _get_stop_loss_pct(strategy, acct, pos.symbol)
                    if pnl_pct <= -sl_pct:
                        # Execute stop-loss SELL
                        broker = PaperBroker(portfolio)
                        result = broker.place_order(
                            symbol=pos.symbol, direction="SELL",
                            quantity=qty, order_type="MARKET",
                            notes=f"止损 -{abs(pnl_pct):.1%} (成本{pos.avg_cost:.2f}→现价{current:.2f})",
                        )
                        if result["success"]:
                            today = date.today()
                            proc = broker.process_pending_orders(today, {pos.symbol: {
                                "open": current, "close": current,
                                "pre_close": current, "is_st": 0,
                            }}, skip_slippage=False)  # A61: 显式传(= 签名默认 False) ⇒ 零行为变化
                            if proc.get("filled", 0) > 0:
                                self._status["trades_today"] += proc["filled"]
                                logger.warning("STOP LOSS FILLED: %s %.1f%%",
                                             pos.symbol, pnl_pct * 100)

                    elif pnl_pct >= TAKE_PROFIT_PCT:
                        # Sell HALF position to lock in profit
                        sell_qty = int(qty / 2 / 100) * 100
                        if sell_qty < 100:
                            continue
                        broker = PaperBroker(portfolio)
                        result = broker.place_order(
                            symbol=pos.symbol, direction="SELL",
                            quantity=sell_qty, order_type="MARKET",
                            notes=f"止盈 +{pnl_pct:.1%} (卖半仓锁利)",
                        )
                        if result["success"]:
                            today = date.today()
                            proc = broker.process_pending_orders(today, {pos.symbol: {
                                "open": current, "close": current,
                                "pre_close": current, "is_st": 0,
                            }}, skip_slippage=False)  # A61: 显式传(= 签名默认 False) ⇒ 零行为变化
                            if proc.get("filled", 0) > 0:
                                self._status["trades_today"] += proc["filled"]
                                logger.info("TAKE PROFIT FILLED: %s +%.1f%%",
                                          pos.symbol, pnl_pct * 100)
        except Exception as e:
            logger.error("Stop-loss check error", error=str(e))

    def _ai_analyze(self, quotes) -> tuple:
        """Market regime detection using major indices (more accurate)."""
        try:
            from src.data.sources.sina_client import SinaClient
            sc = SinaClient(cache_enabled=True)  # Cached OK — index changes slowly
            # ⚠ 2026-09-30（账本 `W7` 的「循环外」出网普查）：本行原来是**裸调** ⇒
            #   同一不变量的第 **7** 处。⚠ 上面那句「Cached OK」只答了**负载**（缓存省流量），
            #   ⛔ **没答「卡住」** —— ⭐ **缓存命中率不是超时上界**（外部复核逐字同判）。
            #   ⭐ 下游 `if idx is not None and len(idx) > 0:` **本来就容忍拿不到** ⇒ 包一层安全 ✓
            #   ⚠ 且**不会静默**：`_bounded_fetch` 超时时自己 `logger.warning`（见本文件它那段）✓
            idx = self._bounded_fetch(
                lambda: sc.get_index_quotes(["000001", "399001", "399006"]), "regime-index")
            if idx is not None and len(idx) > 0:
                avg_idx_chg = idx["change_pct"].mean()
                # Regime based on index movement, not random stock average
                if avg_idx_chg > 0.5:
                    regime = "WEAK_BULL"
                elif avg_idx_chg < -0.5:
                    regime = "WEAK_BEAR"
                else:
                    regime = "RANGING"
                insight = f"指数均涨{avg_idx_chg:+.2f}% | {regime}"
                return regime, insight
        except Exception:
            pass

        # Fallback: use stock average
        up_pct = (quotes["change_pct"] > 0).sum() / len(quotes) * 100
        avg_chg = quotes["change_pct"].mean()
        if avg_chg > 0.8:
            regime = "WEAK_BULL"
        elif avg_chg < -0.8:
            regime = "WEAK_BEAR"
        else:
            regime = "RANGING"
        gainers = quotes.nlargest(5, "change_pct")
        top_name = gainers.iloc[0]["name"] if len(gainers) > 0 else "N/A"
        insight = f"{up_pct:.0f}%上涨 avg{avg_chg:+.2f}% | 领涨:{top_name} | {regime}"
        return regime, insight

    @staticmethod
    def _calc_confidence(regime: str, chg: float, is_etf: bool, has_volume: bool,
                         high: float = None, low: float = None, price: float = None) -> float:
        """Dynamic confidence: base 0.5 + change magnitude + direction bias + trend bonus.

        反追高调整(2026-08-13):
          - 涨幅加成减半: 避免"涨越多越买"
          - 追高惩罚: 涨幅>5% 降置信度
          - 位置惩罚: 价格接近当日高点降置信度(区分"低开高走"与"高位震荡")
        """
        abs_c = abs(chg)
        # 涨幅加成减半
        if abs_c < 1.0: change_factor = 0.0
        elif abs_c < 3.0: change_factor = 0.05 + (abs_c - 1.0) * 0.025
        else: change_factor = 0.10 + min((abs_c - 3.0) * 0.01, 0.05)

        # 追高惩罚: 涨超5% 降置信度(追涨停风险)
        chase_penalty = 0.0
        if chg > 8.0: chase_penalty = -0.15
        elif chg > 5.0: chase_penalty = -0.10

        # 位置惩罚: 价格在当日区间的位置, 越接近高点惩罚越大
        position_penalty = 0.0
        if high is not None and low is not None and price is not None and high > low:
            position = (price - low) / (high - low)  # 0=日低, 1=日高
            if position > 0.8:
                position_penalty = -0.15  # 追高(接近日高)
            elif position > 0.6:
                position_penalty = -0.08  # 中等高位

        if regime in ("STRONG_BULL", "WEAK_BULL"): dir_bonus = 0.10 if chg > 0 else -0.15
        elif regime in ("STRONG_BEAR", "WEAK_BEAR"): dir_bonus = -0.05 if chg > 0 else 0.10
        else: dir_bonus = 0.0
        trend = 0.15 if (regime == "STRONG_BULL" and chg > 0) or (regime == "STRONG_BEAR" and chg < 0) else 0.0
        bonus = (0.10 if is_etf else 0) + (0.05 if has_volume else 0)
        return max(0.05, min(0.95, 0.5 + change_factor + dir_bonus + trend + bonus + chase_penalty + position_penalty))

    def _scan_signals(self, quotes, regime: str, session: str = "normal_trading",
                      adaptive=None, rng_seed=None,
                      portfolio_name: str = "main_paper") -> list[dict]:
        """Scan quotes with dynamic confidence + all regime branches.

        rng_seed: 确定性随机种子。为 None 时沿用全局 random(向后兼容, 行为不变);
        传入 int 时使用局部 ``random.Random(seed)``, 使打分抖动/排序 shuffle 可复现。
        重放引擎用 state_hash 做种子, 真实盘可传 time_hash —— 二者「同构」而非两套逻辑。
        """
        import random as _random
        _rng = _random.Random(rng_seed) if rng_seed is not None else _random
        signals = []
        session_mult = {"opening_volatile": 0.85, "closing_rush": 1.1, "normal_trading": 1.0}.get(session, 1.0)
        if adaptive: buy_thresh = adaptive.buy_threshold()
        else: buy_thresh = {"WEAK_BULL":0.8,"WEAK_BEAR":2.5,"STRONG_BULL":0.5,"STRONG_BEAR":3.0,"RANGING":1.2}.get(regime,1.0)
        for r in quotes.itertuples():
            code=str(r.code);name=str(r.name)
            # 停牌股 change_pct 可能为 None → 跳过
            try:
                chg=float(r.change_pct);price=float(r.price)
            except (TypeError, ValueError):
                continue
            if price>400 or price<2: continue
            # 位置惩罚需要 high/low
            try:
                high=float(getattr(r,'high',price) or price);low=float(getattr(r,'low',price) or price)
            except (TypeError, ValueError):
                high=price;low=price
            volume=float(getattr(r,'volume',0) or 0);amount=float(getattr(r,'amount',0) or 0)
            has_vol=volume>0 and amount>10000000;is_etf=code[0] in ("1","5")
            if session=="normal_trading" and not has_vol and not is_etf: continue
            # ── 量价背离检测: 涨>2% 但缩量(成交额<3000万) → 诱多陷阱, 丢弃 ──
            if chg > 2.0 and amount < 30000000 and not is_etf:
                continue
            conf=self._calc_confidence(regime,chg,is_etf,has_vol,high,low,price)*session_mult
            if regime in ("STRONG_BULL","WEAK_BULL"):
                if chg>buy_thresh:
                    signals.append({"symbol":code,"name":name,"code":code,"chg":chg,"direction":"BUY","source":"momentum","signal_variant":"bull_chase","price":price,"confidence":conf,"reason":f"{'ETF' if is_etf else ''}涨{chg:+.1f}%{'放量' if has_vol else ''}","score":abs(chg)*0.5+(0.3 if has_vol else 0)+(0.3 if is_etf else 0)+_rng.uniform(-0.1,0.1)})
                elif chg<-3: signals.append({"symbol":code,"name":name,"code":code,"chg":chg,"direction":"SELL","price":price,"confidence":conf,"reason":f"牛跌{chg:+.1f}%减仓","score":abs(chg)*0.3+_rng.uniform(-0.1,0.1)})
            elif regime in ("STRONG_BEAR","WEAK_BEAR"):
                if chg>buy_thresh: signals.append({"symbol":code,"name":name,"code":code,"chg":chg,"direction":"SELL","price":price,"confidence":conf,"reason":f"熊反{chg:+.1f}%减仓","score":chg*0.3+_rng.uniform(-0.1,0.1)})
                elif chg<-5 and has_vol: signals.append({"symbol":code,"name":name,"code":code,"chg":chg,"direction":"BUY","source":"momentum","signal_variant":"bear_dip","price":price,"confidence":conf,"oversold":True,"reason":f"超跌{chg:+.1f}%抄底","score":abs(chg)*0.4+(0.3 if is_etf else 0)+_rng.uniform(-0.1,0.1)})
            else:
                if abs(chg)>buy_thresh:
                    d="BUY" if chg>0 else "SELL"
                    signals.append({"symbol":code,"name":name,"code":code,"chg":chg,"direction":d,"source":"momentum","signal_variant":"range","price":price,"confidence":conf,"reason":f"{'ETF' if is_etf else ''}震荡{'突' if chg>0 else '落'}{chg:+.1f}%","score":abs(chg)*0.3+(0.2 if has_vol else 0)+(0.3 if is_etf else 0)+_rng.uniform(-0.15,0.15)})
        # ── 资金流确认: 只对「已产生信号」的股票取数。原来在逐股扫描循环内对全宇宙每只
        #    都调 _apply_money_flow_filter(get_flow 串行 HTTP), O(宇宙)≈百只 × 单只 ~3s(限流
        #    退避) = 阻塞 daemon tick 30+ 分钟(08-26 早盘冻结根因)。信号已过 chg 阈值, 数量
        #    降到 ~十只。语义不变: 同样的信号得到同样的资金流调整后 confidence(仍在分级前)。──
        for s in signals:
            s["confidence"] = self._apply_money_flow_filter(
                s["symbol"], s.get("confidence", 0.5), s.get("chg", 0.0))
            # 超跌抄底(熊市 chg<-5% 放量)原顺序是 max(0.2, money_flow(conf)-0.15), 这里 defer
            # 资金流后补齐 -0.15/下限 0.2, 保证与原内联顺序零漂移(oversold 标记随即弹出, 不污染下游)。
            if s.pop("oversold", False):
                s["confidence"] = max(0.2, s["confidence"] - 0.15)

        # ── 决策可追溯: 为每个信号初始化 trace ──
        for s in signals:
            s["trace"] = [f"生成 conf={s.get('confidence', 0):.2f} | {s.get('reason', '')[:30]}"]

        # ── 冲高未涨停尾巴过滤: 日内涨幅 ≥ 涨停幅60% 却未封板的追涨 BUY = 负期望 ──
        # 回测(25.6万样本按当日涨幅分桶): 主板 6-9% 次日 -0.10~-0.12%(胜率42.8%),
        # 而 9-10% 封板 +0.25%(由下游 check_price_limit 拦截)。「冲到涨停前最后一档
        # 被反杀」是确定性陷阱(市场在涨停价拒绝成交), 与 _calc_confidence 的追高惩罚
        # 不重叠——后者只降分不删信号。此处按板块掐尾段: 主板6% / 创科12% / 北交18%。
        # 全部 regime 生效(无超级牛市豁免): 回测含历史牛熊日仍整体为负, 结构性负期望。
        try:
            from src.analysis.limit_up import limit_pct
            _kept = []
            _removed = 0
            _removed_sigs = []
            for s in signals:
                if s.get("direction") == "BUY":
                    _c = s.get("chg")
                    _lim = limit_pct(str(s.get("code", "")), 0)
                    if _c is not None and _lim > 0 and _c >= _lim * 0.6:
                        _removed += 1
                        _removed_sigs.append(s)
                        continue
                _kept.append(s)
            if _removed:
                logger.info("冲高未涨停尾巴过滤: 移除 %d 个追涨 BUY(日内涨幅≥涨停幅60%% 未封板)", _removed)
            # ⚠ 2026-09-19: **被丢掉的 BUY 必须落 `gate_rejections` 才看得见**。
            #   实测此前的形态：这里**只 log 计数、不落库** ⇒ 对归因**完全不可见** ⇒
            #   这些单落进「无信号」桶（量级实测：09-15 37 / 09-16 **426** / 09-17 96 / 09-18 215）。
            #   而本处运行在 `_scan_signals` 内、**早于** `_execute_trading_cycle` 的
            #   `_persist_pre_gate_signals` ⇒ 它们**从未进入** `pre_gate_signals`。
            #   ⇒ 归因的 `signal` 桶(实测 09-16 main_paper = 1003)里混着「被丢弃」的，
            #   而「被闸门拦」桶只看得见生死簿那一批。
            #   ⚠ **本改动只增加可见性，不改任何阈值/顺序**。`_log_gate_rejection` 内部
            #   是 `INSERT OR IGNORE` + 唯一键 `(date,symbol,portfolio,signal_type,gate)`
            #   ⇒ 每天每 symbol 至多一行，量有界且幂等；且它自带 try/except 静默，
            #   绝不阻断交易（沿用既有风格）。
            # ⚠ 必须走**批量**版：实测逐条 8.2ms/次 × 最多 426 个 = **3.5s 阻塞交易循环**，
            #   而批量同连接 0.01s（350×）。见 `_log_gate_rejections_bulk` 的 docstring。
            self._log_gate_rejections_bulk(
                _removed_sigs, "chase_tail_filter", "reject",
                "冲高未涨停尾巴过滤: 日内涨幅≥涨停幅60%未封板(结构性负期望)",
                portfolio_name)
            signals = _kept
        except Exception:
            pass

        # ── 短线情绪周期调整(借鉴 Vibe-Astock): 高潮谨慎追高, 退潮/冰点保守 ──
        cycle_info = _get_sentiment_cycle_cached()
        cycle = cycle_info.get("情绪周期", "启动期") if cycle_info else "启动期"
        # 冰点期硬过滤: 无赚钱效应, 日内追涨必亏(归因分析: 猎豹负alpha主因之一), 禁止 BUY
        reversal_confirmed = False
        if cycle == "冰点期":
            # 反转确认豁免: 今日盘中普涨(上涨家数>60% 且均涨>0.5%), 视为情绪反转, 允许试探买入
            if quotes is not None and len(quotes) > 0 and "change_pct" in quotes.columns:
                _up_ratio = (quotes["change_pct"] > 0).sum() / len(quotes)
                _avg_chg = quotes["change_pct"].mean()
                if _up_ratio > 0.60 and _avg_chg > 0.5:
                    reversal_confirmed = True
            if not reversal_confirmed:
                # 只过滤追涨 BUY, 保留超跌抄底(冰点期超跌反弹是常见反转起点)
                filtered = []
                n_removed = 0
                for s in signals:
                    if s.get("direction") == "BUY" and "抄底" not in str(s.get("reason", "")):
                        n_removed += 1
                    else:
                        filtered.append(s)
                signals = filtered
                if n_removed:
                    logger.info("冰点期硬过滤: 移除 %d 个追涨 BUY(保留超跌抄底)", n_removed)
            else:
                logger.info("冰点期反转确认: 今日普涨(上涨%.0f%% 均涨%+.1f%%), 豁免禁买",
                            _up_ratio * 100, _avg_chg)
        cycle_mult = {"高潮期": 0.7, "退潮期": 0.6, "冰点期": 0.5, "启动期": 1.0}.get(cycle, 1.0)
        # 反转确认时用温和乘数(而非冰点期0.5), 让试探买入能通过分级(0.95×0.8=0.76≥0.5)
        if cycle == "冰点期" and reversal_confirmed:
            cycle_mult = 0.8
        if cycle_mult < 1.0:
            for s in signals:
                if s.get("direction") == "BUY":
                    old_conf = s.get("confidence", 0.5)
                    s["confidence"] = round(old_conf * cycle_mult, 3)
                    s.setdefault("trace", []).append(
                        f"情绪周期[{cycle}]×{cycle_mult}: conf {old_conf:.2f}→{s['confidence']:.2f}")

        _rng.shuffle(signals);signals.sort(key=lambda x:-x["score"])
        return self._grade_signals(signals, portfolio_name)

    def _is_trading_day(self, d: date) -> bool:
        """Check trading day — uses module-level daily cache."""
        return _is_trading_day_cached(d)

    def _apply_money_flow_filter(self, symbol: str, confidence: float, price_change: float) -> float:
        """P0: Money flow confirmation — adjust confidence based on institutional flow.

        Rules:
          - Momentum BUY + 主力净流入>0 → +0.08 (confirmed)
          - Momentum BUY + 主力净流出>3% → -0.08 (likely fake breakout)
          - Price down + 主力净流入>5% → +0.05 (accumulation, don't reduce)
          - Price down + 主力净流出>5% → -0.05 (distribution confirmed)
        """
        try:
            from src.data.money_flow import get_money_flow_fetcher
            mf = get_money_flow_fetcher()
            # ⚠⚠ **只读缓存，绝不发网络**（2026-09-23 修 —— **N10 漏掉的这一处**）
            #
            # `get_flow` 未命中时会 `urlopen` + **3 次重试 + 1s/2s 阻塞 sleep**
            # （单只最坏 ~18s；见 `money_flow.get_cached` 的 docstring 与 `:90-91` 注释）。
            # 而本函数在 `_scan_signals` 的 `for s in signals:` 里被**逐个**调用
            # ⇒ 单 tick **200~260 次** ⇒ 源不可用时最坏 **~60 分钟** ⇒ tick 冻结
            #   （与 08-26 / 09-22 同一根因）。
            # N10 已把 `_grade_signals` 的**三处**改成 `get_cached`（`:3412/:3434/:3464`），
            # **唯独漏了这一处** —— 本行是 tick 路径上最后一个 `get_flow` 调用者。
            # ⇒ 换成 N10 建好的 `get_cached`（只读缓存；未命中 ⇒ None ⇒ 本函数原样返回 confidence）。
            #
            # ⚠⚠ **2026-10-02 订正**：原文写「资金流源当前**是死的**（`RemoteDisconnected`）」—— ⛔ 那是 **09-23 的时点观测**，
            #   ⭐ 本日实测 `EASTMONEY_URL`（`money_flow.py`）那条**真实**端点 ⇒ **`200`·body 含 `f169`** ⇒ **源今天活着**
            #   ⇒ 两路**不等价**（源活时 `get_flow` 当场 `urlopen`，单只最坏 ~18s）⚠ 复验日 **2026-11-02**：单发一次看 body 有无 `f169`（⛔ 不看 HTTP 码）；
            #   ⚠ 未命中仍交后台预热池（非阻塞；recent TTL 去重）⇒ 下一轮起缓存生效 —— 正是 N10 的设计（`money_flow.py:477`）。
            flow = mf.get_cached(symbol)
            if not flow:
                try:
                    from src.data.money_flow import request_prefetch as _pf
                    _pf([symbol])
                except Exception:
                    pass
                return confidence
            main = flow.get("main_net", 0)  # 主力净流入占比%
            if price_change > 0.005 and main > 0:
                confidence += 0.08
            elif price_change > 0.005 and main < -3:
                confidence -= 0.08
            elif price_change < -0.005 and main > 5:
                confidence += 0.05
            elif price_change < -0.005 and main < -5:
                confidence -= 0.05
            return max(0.05, min(0.95, confidence))
        except Exception:
            return confidence  # API failure → pass through unchanged

    def _grade_signals(self, signals: list[dict],
                       portfolio_name: str = "main_paper") -> list[dict]:
        """P0: A/B/C signal grading — quality over quantity.

        portfolio_name: 调用方账户。必须传对, 有两处依赖它:
          1. ``has_conflicting_order`` 的「我是谁」—— 传错会把跨账户对冲检查反转
             (鳄鱼自称 main_paper → 猎豹的反向挂单被当成自己的, 检查失效)。
          2. ``_pending_b_signals`` 的队列键 —— 不分账户会让猎豹(5万,投机)
             攒的 B 级信号被鳄鱼(50万,稳健)在下一 tick 升级买入。

        A-grade (confidence >= 0.7 +主力流入 + not chasing high):
          → Execute immediately if position room
        B-grade (confidence 0.5-0.7):
          → Queue for next-tick re-evaluation (can upgrade to A)
        C-grade (confidence < 0.5):
          → Discard

        Also checks: blacklist, price position, max positions.
        Returns: A-grade signals only.
        """
        from src.utils.module_state import module_state

        a_grade = []
        b_grade = []
        # ⚠ 2026-09-22（总账 N10）: 本轮**缓存未命中**的代码，循环结束后一次性交给后台预热池。
        #   为什么要分开收集而不是当场取：get_control/get_flow 都是同步 urlopen，
        #   每信号一次 ⇒ 累加爆掉 watchdog 的 300s 阈值 ⇒ Daemon FROZEN（py-spy 栈实证）。
        _ctrl_miss: list[str] = []
        _flow_miss: list[str] = []

        for sig in signals:
            sym = sig.get("symbol", "")
            conf = sig.get("confidence", 0.5)
            direction = sig.get("direction", "BUY")

            # ── Blacklist check ──
            if module_state.is_blacklisted(sym):
                continue

            # ── Cross-account conflict check ──
            if module_state.has_conflicting_order(sym, direction, portfolio_name):
                continue

            # ── 主力控盘 filter: 先修正置信度 ──
            # ⚠ 2026-09-22（总账 N10）: 这里**绝不能**调 get_control() —— 它是同步 urlopen，
            #   每信号一次 ⇒ 累加爆掉 watchdog 的 300s 阈值 ⇒ Daemon FROZEN。
            #   改为**只读缓存**；未命中 ⇒ 本轮不调整 conf，并把代码交给后台预热池。
            try:
                from src.data.control import get_control_fetcher
                control = get_control_fetcher().get_cached(sym)
                if control is None:
                    _ctrl_miss.append(sym)
                else:
                    cscore = control.get("control_score", 0.5)
                    if cscore < 0.4:
                        conf -= 0.10  # 散户主导，主力在派发
                    elif cscore > 0.7:
                        conf += 0.05  # 主力控盘，跟随
            except Exception:
                pass

            # ⚠ 2026-11-07（账本 `954`）：上面那段的注释自己声明「先修正置信度」，
            #   而它此前只改了局部 `conf` ⇒ 分级用调整后的值、排序(:41xx a_grade.sort)
            #   与下游仓位缩放读的却是 `sig["confidence"]` 原值 ⇒ 分级与仓位不一致。
            #   ⛔ 写回只在缓存命中且真的改过值时发生（未命中时 conf 未变，等价无操作）。
            sig["confidence"] = conf

            # ── C-grade: discard (控盘降权后重新判断) ──
            if conf < 0.50:
                continue

            # ── B-grade: queue for next-tick re-evaluation ──
            if 0.50 <= conf < 0.70:
                # ⚠ N10: 同上去掉同步取数。未命中 ⇒ **保留待升级**（进 b_grade），
                #   与「取到了且 main_net>0」同路；下一轮缓存已预热，由真实值裁决。
                #   直接丢弃会永久丢掉这次升级机会 —— 那比「本轮不判」更坏。
                from src.data.money_flow import get_money_flow_fetcher
                flow = get_money_flow_fetcher().get_cached(sym)
                if flow is None:
                    _flow_miss.append(sym)
                    sig["grade"] = "B_pending_upgrade"
                    b_grade.append(sig)
                elif flow.get("main_net", 0) > 0:
                    sig["grade"] = "B_pending_upgrade"
                    b_grade.append(sig)
                continue

            # ── A-grade: ready to execute ──
            sig["grade"] = "A"
            a_grade.append(sig)

        # ── 先处理历史 pending 的升级(上一 tick 的 B 级) ──
        upgraded = []
        _pend = getattr(self, '_pending_b_signals', None)
        if not isinstance(_pend, dict):        # 兼容旧的裸 list 状态(热重载/老快照)
            _pend = {}
            self._pending_b_signals = _pend
        prev_pending = _pend.get(portfolio_name, [])
        _kept: list[dict] = []          # 缓存未命中的旧 pending ⇒ 保留一轮（有上限，见下）
        if prev_pending:
            from src.data.money_flow import get_money_flow_fetcher
            mf = get_money_flow_fetcher()
            for sig in list(prev_pending):
                # ⚠ N10: 只读缓存。未命中 ⇒ 保留该 pending，**但设每轮上限**防单调累积 ——
                #   原实现是 `_pend[pn] = b_grade` 每轮**整体替换**（天然有界）；
                #   保留未命中的会引入累积，所以必须显式封顶，否则永远取不到的代码会
                #   永久驻留而「每一轮都看起来在工作」（准入≠清理）。
                flow = mf.get_cached(sig["symbol"])
                if flow is None:
                    _n = sig.get("_pend_ticks", 0) + 1
                    if _n <= _PEND_KEEP_MAX_TICKS:
                        sig["_pend_ticks"] = _n
                        _flow_miss.append(sig["symbol"])
                        _kept.append(sig)
                    continue
                if flow.get("main_net", 0) > 0:
                    sig.pop("_pend_ticks", None)
                    sig["grade"] = "A_upgraded_from_B"
                    sig["confidence"] = min(0.85, sig["confidence"] + 0.05)
                    upgraded.append(sig)

        # ── 把本轮未命中的代码交给后台预热池（**非阻塞**；下一轮起缓存生效）──
        #   放在这里而不是循环内：这样 _ctrl_miss / _flow_miss 已收齐（含 prev_pending 那轮）。
        try:
            if _ctrl_miss:
                from src.data.control import request_prefetch as _pf_ctrl
                _pf_ctrl(_ctrl_miss)
            if _flow_miss:
                from src.data.money_flow import request_prefetch as _pf_flow
                _pf_flow(_flow_miss)
        except Exception:
            pass

        # ── 存新的 B 级到 pending(供下一 tick, 按账户隔离) ──
        #   `+ _kept`: 本轮因缓存未命中而保留的旧 pending（有 _PEND_KEEP_MAX_TICKS 封顶）。
        #   ⚠ 必须**按 symbol 去重**：同一 symbol 可能同时出现在 b_grade（本轮新信号）
        #     和 _kept（上轮保留）里 —— 那是**两份不同的 dict**。若都进 pending，
        #     下一轮 prev_pending 循环会**双双升级成 A** ⇒ a_grade 出现同 symbol 两条
        #     ⇒ 下游 `for sig in signals` **没有 per-symbol 去重**（实测）⇒ 可能重复下单。
        #     去重取 b_grade 那份（本轮的新鲜信号优先），并保留其原有顺序。
        _pend[portfolio_name] = _merge_pending(b_grade, _kept)

        a_grade.extend(upgraded)
        a_grade.sort(key=lambda x: -x["confidence"])
        return a_grade

    def set_risk_level(self, level: str):
        """Set risk level from pre-market briefing: 'low', 'normal', 'high'."""
        self._risk_level = level
        logger.info("Risk level set to: %s", level)
