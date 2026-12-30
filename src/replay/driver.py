"""重放驱动器（阶段①，最小闭环：只跑猎豹盘中路径，独立隔离库）。

流程：预加载当日分钟快照 → 重建 quotes → ``_scan_signals``(确定性 rng_seed) →
``_grade_signals`` → 执行 A 级信号进隔离账户 → 信号落 replay 库 → 返回对账所需快照。

关键决策（依用户反馈 + 实测）：
- **只跑猎豹**(account="hunter")，鳄鱼盘后 LLM 逻辑等 llm_call_log 补齐后接入(阶段④)。
- **隔离**：写侧全走 ``PaperPortfolio(db_path=replay.db)`` + ``PaperBroker``，物理隔离真实库。
- **确定性**：rng_seed 已下沉进 ``_scan_signals``(见 trading_daemon)，driver 只传 state_hash。
- **时点防作弊**：`_scan_signals`/`_grade_signals` 内嵌的「实时 HTTP 资金流/控盘」取数器在重放时
  被 stub 为 None(否则会打东财实时接口拿到「今天」的数据，造成跨时间污染)；情绪周期缓存注入
  为「重放日前一交易日」的正确值，避免 `_get_sentiment_cycle_cached` 用全局 MAX(date) 的未来函数。
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import date, datetime
from typing import Optional

from src.replay.historical_quotes import HistoricalQuotes
from src.utils.st_filter import (  # ⭐ 总账 #201：ST 判定单一事实源
    LIMITED_PIT, LIMITED_PIT_NOTE, is_st_name,
)
from src.replay.replay_db import (
    MARKET_DATA_DB, create_replay_db, replay_account_name, DEFAULT_REPLAY_DB,
)

# 写隔离库的表名（与 replay_db.REPLAY_WRITE_TABLES 对应）
_SIGNAL_TABLE = "strategy_signals"

# ⭐ 总账 #201：本引擎的 ST 索引一律来自**当前**名字前缀 ⇒ 每份报告都带 `limited_pit`。
#   ⚠ 两个 `return`（空日 / 正常运行）**共用这一处**，⛔ 防两条路径分叉（准则 17）。
_PIT_MARK = {LIMITED_PIT: LIMITED_PIT_NOTE}


def state_hash(*parts: str) -> int:
    """跨进程稳定的确定性种子（hashlib 而非内建 hash，后者受 PYTHONHASHSEED 影响）。"""
    h = hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()
    return int(h[:8], 16)


# ---------------------------------------------------------------------------
# 实时取数器 stub（防跨时间污染）
# ---------------------------------------------------------------------------

class _NullFlowFetcher:
    def get_flow(self, code: str, force: bool = False):
        return None

    def get_cached(self, code: str):
        """N10（2026-09-22）: `_grade_signals` 改走只读缓存后新增的接口。

        ⚠ **必须存在** —— 少了它，重放会在 `_grade_signals` 里 `AttributeError`。
        返回 None 语义与 `get_flow` 一致：重放时永远「缓存未命中」⇒ 不做资金流调整，
        与改造前（stub 返回 None）行为等价。
        """
        return None


class _NullControlFetcher:
    def get_control(self, code: str, force: bool = False):
        return None

    def get_cached(self, code: str):
        """同上：N10 新增接口。返回 None ⇒ 重放不做控盘调整，与改造前等价。"""
        return None


def _stub_live_fetchers():
    """把 _scan_signals/_grade_signals 内嵌的实时取数器替换为返回 None 的 stub。

    返回一个还原函数。原始取数器会打东财实时接口(资金流 push2 / F10 股东数)，
    重放时拿到的是「现在」的数据而非「重放日」的，必须禁用。
    """
    import src.data.money_flow as _mf
    import src.data.control as _ctrl
    _orig_mf = _mf.get_money_flow_fetcher
    _orig_ctrl = _ctrl.get_control_fetcher
    _mf.get_money_flow_fetcher = lambda: _NullFlowFetcher()
    _ctrl.get_control_fetcher = lambda: _NullControlFetcher()

    def restore():
        _mf.get_money_flow_fetcher = _orig_mf
        _ctrl.get_control_fetcher = _orig_ctrl

    return restore


def _inject_sentiment_cycle(day: date) -> None:
    """把情绪周期缓存注入为「重放日前一交易日」的周期，避免全局 MAX(date) 未来函数。"""
    import src.agent.trading_daemon as _td
    try:
        from src.analysis.short_term_sentiment import get_sentiment_cycle
        conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
        try:
            prev = conn.execute(
                "SELECT MAX(date) FROM stock_daily WHERE date<? AND close>0",
                (day.isoformat(),)).fetchone()[0]
        finally:
            conn.close()
        if prev:
            cycle = get_sentiment_cycle(prev)
            # date 设为「真实今天」→ _get_sentiment_cycle_cached 命中缓存直接返回
            _td._SENTIMENT_CYCLE_CACHE = {"date": str(date.today()), "cycle": cycle}
    except Exception:
        pass


def _lookup_regime(day: date) -> str:
    """时点 regime(猎豹盘中口径): 对齐真实盘 ``get_current_regime`` 的 index 口径
    (IndexRepo 读上证指数日线 → detect_regime), 而非 ``market_regimes`` 表(该表仅有 ORM
    模型、无写入路径, 恒空 → 恒回退 RANGING)。

    **时点截止 = day-1**: 猎豹盘中在 day 当天只能用 day-1 收盘指数算 regime(day 的
    index_daily 是盘后 EOD 才落库, 盘中看不到)。若用 day 截止会引入未来函数——例如
    08-26 上证 +0.59% 把 regime 从 WEAK_BULL 顶成 STRONG_BULL(08-27 审计发现)。
    (鳄鱼盘后用 day 截止算 regime 是对的, 但那是 `_stage_analyze` 的口径, 非此处。)

    失败/数据不足(<20 根)回退 RANGING(安全侧, 同 get_current_regime)。
    """
    try:
        from datetime import timedelta
        import pandas as pd
        from src.data.storage.repositories import IndexRepo
        from src.analysis.regime import detect_regime
        with IndexRepo() as repo:
            daily = repo.get_daily("000001", day - timedelta(days=120), day - timedelta(days=1))
        if daily:
            df = pd.DataFrame([{
                "date": d.date, "close": d.close,
                "volume": d.volume or 0, "change_pct": d.change_pct or 0,
            } for d in daily])
            if len(df) >= 20:
                return detect_regime(df)["regime"]
    except Exception:
        pass
    return "RANGING"


# ---------------------------------------------------------------------------
# 执行尾（最小版：与真实盘一致地过涨停/跌停闸门，简单确定性仓位）
# ---------------------------------------------------------------------------

def _simple_buy_quantity(cash: float, price: float, fraction: float = 0.1) -> int:
    """简单确定性仓位：现金的 fraction 用于单只，整百股，最低 1 手。"""
    if price <= 0:
        return 0
    qty = int((cash * fraction) / price // 100) * 100
    return qty if qty >= 100 else 0


def _circuit_ok(symbol: str, price: float, direction: str, prev_close: float,
                is_st: int) -> bool:
    from src.simulation.constraints import (
        _detect_market_from_symbol, check_price_limit, check_circuit_breaker)
    if prev_close <= 0:
        return True
    market = _detect_market_from_symbol(symbol)
    limits = check_price_limit(symbol, price, prev_close, market, is_st)
    ok, _ = check_circuit_breaker(
        limits.get("is_limit_up", False), limits.get("is_limit_down", False), direction)
    return ok


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def replay_single_day(
    day: date,
    account: str = "hunter",
    regime: Optional[str] = None,
    replay_db: Optional[str] = None,
    rng_seed: Optional[int] = None,
    execute: bool = True,
    universe: str = "pool",
) -> dict:
    """重放一个交易日（猎豹盘中路径，收盘快照单次决策）。

    universe: "pool"(默认) 对齐真实盘核心扫描的流动性池(Top50股+Top15ETF)；
              "full" 保留全宇宙(供 A/B 对照观察 extra 差异)。

    返回 dict：{day, account, regime, n_quotes, signals, orders, equity, replay_db,
               account_name, signal_snapshot}
    """
    if account != "hunter":
        raise NotImplementedError("阶段① 只支持猎豹(account='hunter')，鳄鱼待 llm_call_log 后接入")

    replay_db = replay_db or DEFAULT_REPLAY_DB
    create_replay_db(replay_db)
    account_name = replay_account_name(account, day)

    # 1) 预加载 + 收盘快照
    hq = HistoricalQuotes(day)
    quotes = hq.close_snapshot()

    # 1.5) 宇宙对齐：真实盘核心扫描喂「流动性池」，非全宇宙(否则多出 ETF/边缘股 extra)
    if universe == "pool":
        from src.replay.universe import hunter_scan_pool
        _pool = hunter_scan_pool(day)
        if _pool:
            quotes = quotes[quotes["code"].isin(_pool)]

    # 2) 确定性种子（若未显式传）
    if rng_seed is None:
        rng_seed = state_hash(day.isoformat(), account)

    # 3) 时点防作弊：stub 实时取数器 + 注入情绪周期
    restore = _stub_live_fetchers()
    _inject_sentiment_cycle(day)
    regime = regime or _lookup_regime(day)

    # 4) 决策（_scan_signals 内部已调 _grade_signals，返回值即 A 级信号，勿二次分级）
    from src.agent.trading_daemon import TradingDaemon
    daemon = TradingDaemon()
    signals = daemon._scan_signals(quotes, regime, "normal_trading", rng_seed=rng_seed)
    restore()  # 还原实时取数器，避免污染同进程其它调用

    # 5) 执行 A 级信号进隔离账户（先重置该日状态，保证幂等）
    orders = []
    equity = {"cash": None, "total_value": None}
    _reset_day_state(day, account_name, replay_db)
    if execute:
        orders, equity = _execute(signals, quotes, day, account_name, replay_db)

    # 6) 信号落 replay 库（供三层对账比对信号阶段）
    _persist_signals(signals, day, replay_db)

    return {
        "day": day.isoformat(),
        "account": account,
        "account_name": account_name,
        "regime": regime,
        "rng_seed": rng_seed,
        "universe": universe,
        "n_quotes": int(len(quotes)),
        "n_signals": len(signals),
        "signals": signals,
        "orders": orders,
        "equity": equity,
        "replay_db": replay_db,
    }


def _execute(graded, quotes, day, account_name, replay_db):
    """把 A 级信号执行进隔离账户（最小确定性仓位 + 涨跌停闸门）。"""
    from src.simulation.portfolio import PaperPortfolio
    from src.simulation.paper_broker import PaperBroker

    # 报价/昨收/ST 索引
    q = quotes.set_index("code")
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        prev_close = {str(r[0]).zfill(6): (float(r[1]) if r[1] else 0.0)
                      for r in conn.execute("SELECT code, pre_close FROM stock_daily WHERE date=?", (day.isoformat(),))}
        is_st = {str(r[0]).zfill(6): (1 if is_st_name(r[1]) else 0)
                 for r in conn.execute("SELECT code, name FROM stocks")}
    finally:
        conn.close()

    pf = PaperPortfolio(use_sqlite3=True, name=account_name,
                        initial_capital=50_000, db_path=replay_db)
    broker = PaperBroker(pf)

    orders = []
    for sig in graded:
        sym = str(sig.get("symbol", ""))
        direction = sig.get("direction", "BUY")
        price = float(sig.get("price", 0) or 0)
        if price <= 0:
            continue
        pc = prev_close.get(sym, 0.0)
        st = is_st.get(sym, 0)
        if not _circuit_ok(sym, price, direction, pc, st):
            continue

        if direction == "BUY":
            qty = _simple_buy_quantity(pf.cash, price)
            if qty <= 0:
                continue
            res = broker.place_order(symbol=sym, direction="BUY", quantity=qty,
                                     limit_price=price, order_type="MARKET",
                                     notes=f"replay_{day.isoformat()}",
                                     signal_id=sig.get("signal_id"))
        else:
            pos = pf.get_position(sym)
            avail = float(getattr(pos, "available_qty", 0) or 0) if pos else 0
            qty = int(avail // 100) * 100
            if qty <= 0:
                continue
            res = broker.place_order(symbol=sym, direction="SELL", quantity=qty,
                                     limit_price=price, order_type="MARKET",
                                     notes=f"replay_{day.isoformat()}",
                                     signal_id=sig.get("signal_id"))
        orders.append({"symbol": sym, "direction": direction, "quantity": qty,
                       "price": price, "success": bool(res and res.get("success"))})

    cash = pf.cash
    total = pf.total_value
    pf.close()
    return orders, {"cash": round(float(cash), 2), "total_value": total}


def _reset_day_state(day: date, account_name: str, replay_db: str) -> None:
    """幂等重放：清除该账户+该日上次重放的残留(账户/持仓/订单/信号)。

    否则同一日重跑会：① 账户被 PaperPortfolio 按名字复用 → 仓位叠加(现金越买越少)；
    ② strategy_signals 里上次(如全宇宙跑)的 stale 信号残留 → 对账读出错误的 replayed 数。
    """
    conn = sqlite3.connect(replay_db, timeout=5)
    try:
        pf = conn.execute("SELECT id FROM sim_portfolios WHERE name=?", (account_name,)).fetchone()
        if pf:
            pid = pf[0]
            # 先删子表(可能无 FK 级联), 再删账户行
            for tbl in ("sim_positions", "sim_orders", "sim_trades",
                        "sim_daily_snapshots", "pending_orders"):
                try:
                    conn.execute(f"DELETE FROM {tbl} WHERE portfolio_id=?", (pid,))
                except Exception:
                    pass
            conn.execute("DELETE FROM sim_portfolios WHERE id=?", (pid,))
        conn.execute("DELETE FROM strategy_signals WHERE date=? AND strategy_name='replay'",
                     (day.isoformat(),))
        conn.commit()
    finally:
        conn.close()


def _persist_signals(graded, day, replay_db):
    """把重放产生的 A 级信号写 replay 库 strategy_signals（strategy_name 标 replay 区分真实盘）。"""
    conn = sqlite3.connect(replay_db, timeout=5)
    try:
        for sig in graded:
            sym = str(sig.get("symbol", ""))
            conf = float(sig.get("confidence", 0.5) or 0.5)
            reason = (sig.get("reason", "") or "")[:500]
            conn.execute(
                "INSERT OR REPLACE INTO strategy_signals"
                "(date,symbol,strategy_name,signal_type,strength,confidence,reason,is_executed,created_at) "
                "VALUES(?,?,?,?,?,?,?,0,?)",
                (day.isoformat(), sym, "replay", sig.get("direction", "BUY"),
                 float(sig.get("score", 0) or 0), conf, reason,
                 datetime.now().isoformat()))
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 盘中逐帧重放（阶段② #63）：逐 tick 复刻猎豹核心扫描宇宙，非全市场
# ---------------------------------------------------------------------------

# 真实盘猎豹(main_paper)只在这些 session 跑 _execute_trading_cycle
# （trading_daemon.py:582 的守卫），opening_volatile/afternoon_open 由鳄鱼独跑。
_HUNTER_TRADE_SESSIONS = {"normal_trading", "closing_rush", "morning_close"}

# 降级日数据质量标记(第三层): 稀疏日经验权重降至 0.3(参考样本, 不主导规则固化)，
# 且不参与 as_of(t) 防作弊验证(无法保证时点保真)。正常日 weight=1.0。
DEGRADED_WEIGHT = 0.3


def _frame_session(ts: str) -> str:
    """帧时间戳 → 交易 session（复用真实盘 _detect_session 的时段映射）。"""
    from src.agent.trading_daemon import _detect_session
    try:
        return _detect_session(datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").time())
    except Exception:
        return "normal_trading"


def _core_universe(day: date) -> list[str]:
    """猎豹核心扫描宇宙的「固定部分」（盘中恒定，都基于前一日收盘），按确定性优先序去重。

    顺序：活跃池(按 activity score 降序) → 流动性股票池(按 amount 降序) → 流动性 ETF 池。
    持仓不在其中——持仓由重放账户逐帧累积后前置插入（真实盘 `portfolio_symbols` 含持仓）。
    """
    from src.replay.universe import hunter_activity_pool, hunter_stock_pool, hunter_etf_pool
    seen: set[str] = set()
    out: list[str] = []
    for c in hunter_activity_pool(day) + hunter_stock_pool(day) + hunter_etf_pool(day):
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def _load_ref_data(day: date):
    """昨收/ST 索引（供涨跌停/停牌闸门），复用 _execute 的同款口径。"""
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        prev_close = {str(r[0]).zfill(6): (float(r[1]) if r[1] else 0.0)
                      for r in conn.execute("SELECT code, pre_close FROM stock_daily WHERE date=?",
                                            (day.isoformat(),))}
        is_st = {str(r[0]).zfill(6): (1 if is_st_name(r[1]) else 0)
                 for r in conn.execute("SELECT code, name FROM stocks")}
    finally:
        conn.close()
    return prev_close, is_st


def _hunter_target_qty(sig: dict, pf, hunter) -> int:
    """猎豹 risk-based 目标仓位（复刻 trading_daemon.py:1278-1287，risk_mult=macro_mult=1.0）。

    = calculate_position_size(total_value, price) × _confidence_size_factor(conf, min_conf)。
    单仓上限 single_position_pct(防守 5%)、置信度越高仓位越大(0.5~1.0)。
    """
    from src.agent.trading_daemon import _confidence_size_factor
    price = float(sig.get("price", 0) or 0)
    if price <= 0:
        return 0
    conf = float(sig.get("confidence", 0.5) or 0.5)
    min_conf = hunter.params.get("min_confidence", 0.6)
    prob = _confidence_size_factor(conf, min_conf)
    base = hunter.calculate_position_size(float(pf.total_value), price)
    return max(100, int(base * prob / 100) * 100)


def _exec_one(sig: dict, pf, broker, prev_close, is_st, day: date,
              positions: set, orders: list, hunter) -> bool:
    """执行单个 A 级信号进「持久账户」。返回是否成交（用于仓位累积 + 频率闸门计数）。

    T+1 由 PaperPortfolio 的 available_qty 天然约束：当日买入的持仓 available_qty=0，
    同日 SELL 信号拿不到可卖数量 → 自然跳过；收盘后由调用方 settle_t1 解冻(跨日可卖)。
    """
    sym = str(sig.get("symbol", ""))
    direction = sig.get("direction", "BUY")
    price = float(sig.get("price", 0) or 0)
    if price <= 0:
        return False
    if not _circuit_ok(sym, price, direction, prev_close.get(sym, 0.0), is_st.get(sym, 0)):
        return False

    if direction == "BUY":
        if sym in positions:
            return False  # 真实盘「当日累计持仓检查」(line 1288-1293): 已持有不再加仓
        qty = _hunter_target_qty(sig, pf, hunter)
        if qty <= 0:
            return False
        from src.agent.trading_daemon import MIN_TRADE_VALUE
        if price * qty < MIN_TRADE_VALUE:  # 费用阈值复查(line 1298): 微单不值得交易
            return False
        # 现金闸门(对齐真实盘 line 1310-1312): 现金不足跳过, 否则 execute_buy 抛 ValueError
        # (STRONG_BULL 下 BUY 信号多、目标仓位按 total_value 定, 连买会耗尽现金)。
        from src.simulation.fee_calculator import calculate_total_fee
        _fees = calculate_total_fee(price * qty, sym, "BUY")
        if price * qty + _fees["total"] > pf.cash:
            return False
        res = broker.place_order(symbol=sym, direction="BUY", quantity=qty,
                                 limit_price=price, order_type="MARKET",
                                 notes=f"replay_intraday_{day.isoformat()}",
                                 signal_id=sig.get("signal_id"))
        ok = bool(res and res.get("success"))
        if ok:
            positions.add(sym)
    else:
        pos = pf.get_position(sym)
        avail = float(getattr(pos, "available_qty", 0) or 0) if pos else 0
        qty = int(avail // 100) * 100
        if qty <= 0:
            return False
        res = broker.place_order(symbol=sym, direction="SELL", quantity=qty,
                                 limit_price=price, order_type="MARKET",
                                 notes=f"replay_intraday_{day.isoformat()}",
                                 signal_id=sig.get("signal_id"))
        ok = bool(res and res.get("success"))
        if ok:
            pos2 = pf.get_position(sym)
            rem = float(getattr(pos2, "total_qty", 0) or 0) if pos2 else 0
            if rem <= 0:
                positions.discard(sym)

    if ok:
        orders.append({"symbol": sym, "direction": direction, "quantity": qty,
                       "price": price, "success": True})
    return ok


def _frame_universe(day: date, decision_time, positions: set, base: list,
                    pool_size: int, batches: list, phase: int,
                    rotation: bool) -> list:
    """每帧可见宇宙 —— ⭐ **唯一一份**（准则 17：同一段逻辑出现在两处调用点，只改一处 =
    把看得见的噪声换成看不见的污染）。

    rotation=False ⇒ **与改造前逐字相同**：`排序持仓 + 核心池`，截断 `pool_size`。
    rotation=True  ⇒ 排序持仓 + 核心池 + **该决策时刻已扫过的 750-轮转批**（账本 `57`）。

    ⚠⚠ 轮转开启了就**不截断**：`持仓 + 核心池` 本身已 ≥ pool_size(60)，
      若仍 `[:pool_size]`，轮转部分会被整段切掉 ⇒ 开关"接上了"却**一个标的都没多**
      ⇒ 一次「看起来在工作、实际什么都没做」的 A/B（准则 9：接线 ≠ 生效）。
    ⚠ 调度（哪几个 tick 扫哪一批）**只准调 `src/replay/universe.py` 的纯函数**，
      ⛔ 不在这里重写 `% FULL_SCAN_EVERY_N` / `// … % num_batches`（那两处必然分叉）。
    """
    out = sorted(positions) + [c for c in base if c not in positions]
    if not rotation:
        return out[:pool_size]
    from src.replay.universe import scanned_batch_indices, hunter_tick_at
    have = set(out)
    for i in sorted(scanned_batch_indices(hunter_tick_at(decision_time),
                                          len(batches), phase)):
        for c in batches[i]:
            if c not in have:
                have.add(c)
                out.append(c)
    return out


def _run_intraday_day(
    day: date,
    daemon, pf, broker,
    positions: set,
    pool_size: int,
    execute: bool,
    replay_db: str,
    hunter,
    regime: Optional[str] = None,
    rotation: bool = False,
    rotation_phase: Optional[int] = None,
) -> dict:
    """重放单个交易日的逐帧扫描（持久 pf/broker + positions 集合跨帧/跨日复用）。

    每帧宇宙 = `持仓(确定性排序) ∪ 活跃池 ∪ 流动性股票池 ∪ 流动性ETF池` 截断 pool_size。
    `rotation=True`（账本 `57`）⇒ 再并上「该帧决策时刻已扫过的 750-轮转批」且不截断，
    见 `_frame_universe`。⛔ 默认关 ⇒ 老调用方行为逐字不变。
    频率闸门(explorer)：日买 5 笔 / 持仓≥20 只饱和 → 停止后续 cycle(真实盘 should_trade 拒绝)。
    """
    _inject_sentiment_cycle(day)
    regime = regime or _lookup_regime(day)
    prev_close, is_st = _load_ref_data(day)
    hq = HistoricalQuotes(day)
    base = _core_universe(day)

    # 轮转批**每日子只算一次**（`hunter_rotation_batches` 要查 stocks 全表；
    # 放进帧循环 = 237 次 × 7868 行）。相位缺省取猎豹相位，与 live `_full_phase` 同源。
    _batches: list = []
    _phase = 0
    if rotation:
        from src.replay.universe import hunter_rotation_batches, HUNTER_FULL_PHASE
        _batches = hunter_rotation_batches(day)
        _phase = HUNTER_FULL_PHASE if rotation_phase is None else int(rotation_phase)
    _rot_seen_max = 0        # 实测「轮转到底进了宇宙没有」（准则 9：接线 ≠ 生效）

    seen: dict = {}          # (symbol, direction) → 首个出现的 A 级信号（信号去重）
    orders: list = []
    n_frames = 0
    daily_buys = 0

    # #65 稀疏降级: minute_bars 08-21 前稀疏(每码平均 <3 帧 ≈ 收盘级快照), 盘中逐帧重放无意义。
    # 降级为「收盘快照单帧扫描」(同 replay_single_day 的 normal_trading 口径), 诚实标注 degraded。
    if hq.is_sparse:
        snapshot = hq.close_snapshot()
        # 稀疏日降级成「收盘单帧」⇒ 决策时刻就是收盘（轮转全 11 批此时可见）
        univ = _frame_universe(day, "15:00", positions, base, pool_size,
                               _batches, _phase, rotation)
        _rot_seen_max = len(set(univ) - set(base) - set(positions))
        q = snapshot[snapshot["code"].isin(univ)]
        if not q.empty:
            seed = state_hash(day.isoformat(), "close")
            for sig in daemon._scan_signals(q, regime, "normal_trading", rng_seed=seed):
                key = (str(sig.get("symbol")), str(sig.get("direction", "BUY")))
                seen.setdefault(key, sig)
                if execute:
                    ok = _exec_one(sig, pf, broker, prev_close, is_st, day,
                                   positions, orders, hunter)
                    if ok and sig.get("direction") == "BUY":
                        daily_buys += 1
            n_frames = 1
        _persist_signals(list(seen.values()), day, replay_db)
        return {
            "day": day.isoformat(),
            "regime": regime,
            "n_frames": n_frames,
            "n_signals": len(seen),
            "signals": list(seen.values()),
            "orders": orders,
            "n_buys": daily_buys,
            "degraded": True,
            "reason": "sparse_minute_bars",
            "rotation": rotation,
            "rotation_codes_max": _rot_seen_max,
            "rows_per_code": round(hq.rows_per_code, 2),
            "weight": DEGRADED_WEIGHT,         # 降级日经验权重降低(第三层)
            "exclude_from_validation": True,   # 无法保证 as_of(t) 保真, 不参与防作弊验证
            "equity": {"cash": round(float(pf.cash), 2), "total_value": pf.total_value},
        }

    for ts in hq.frames:
        # 频率闸门(explorer daily_max=5 / 持仓≥20 饱和) → 停止扫描(should_trade 拒绝后续 cycle)
        if len(positions) >= 20 or daily_buys >= 5:
            break
        session = _frame_session(ts)
        if session not in _HUNTER_TRADE_SESSIONS:
            continue  # 真实盘猎豹不扫 opening_volatile / afternoon_open / lunch_break
        frame = hq.frame_quotes(ts)
        if frame.empty:
            continue
        univ = _frame_universe(day, ts, positions, base, pool_size,
                               _batches, _phase, rotation)
        if rotation:
            _rot_seen_max = max(_rot_seen_max,
                                len(set(univ) - set(base) - set(positions)))
        q = frame[frame["code"].isin(univ)]
        if q.empty:
            continue

        seed = state_hash(day.isoformat(), ts)
        sigs = daemon._scan_signals(q, regime, session, rng_seed=seed)
        n_frames += 1
        for sig in sigs:
            key = (str(sig.get("symbol")), str(sig.get("direction", "BUY")))
            seen.setdefault(key, sig)
            if execute:
                ok = _exec_one(sig, pf, broker, prev_close, is_st, day, positions, orders, hunter)
                if ok and sig.get("direction") == "BUY":
                    daily_buys += 1

    # 信号落库（唯一 symbol+direction，与 close_snapshot 语义一致：持久化所有 A 级信号）
    _persist_signals(list(seen.values()), day, replay_db)

    return {
        "day": day.isoformat(),
        "regime": regime,
        "n_frames": n_frames,
        "n_signals": len(seen),
        "signals": list(seen.values()),
        "orders": orders,
        "n_buys": daily_buys,
        "rotation": rotation,
        "rotation_codes_max": _rot_seen_max,
        "weight": 1.0,
        "exclude_from_validation": False,
        "equity": {"cash": round(float(pf.cash), 2), "total_value": pf.total_value},
    }


def _new_daemon_and_hunter():
    from src.agent.trading_daemon import TradingDaemon
    from src.agent.hunter_strategy import HunterStrategy
    return TradingDaemon(), HunterStrategy()


def replay_day_intraday(
    day: date,
    account: str = "hunter",
    regime: Optional[str] = None,
    replay_db: Optional[str] = None,
    execute: bool = True,
    pool_size: int = 60,
    rotation: bool = False,
) -> dict:
    """盘中逐帧重放（#63）：逐 tick 复刻猎豹核心扫描宇宙，**不喂全市场**。

    逐帧宇宙 = `持仓(确定性排序) ∪ 活跃池 ∪ 流动性股票池 ∪ 流动性ETF池`，截断到
    pool_size(=60，同真实盘 `list(set)[:pool_size]` 的有界扫描)。真实盘截断是
    `list(set())` 的无序切片(不可复现的任意子集)，这里用确定性优先序(持仓→活跃→流动性)
    截断，作为「有界上界」近似——把候选池从全市场 ~6846 只压到 ~60 只，消除偷看额外信息。

    `rotation=True`（账本 `57`）⇒ 逐帧再并上「该帧决策时刻已扫过的 750-轮转批」且不截断。
    ⚠ 这与 live 的**逐 tick 互斥**分支（全扫 tick 只喂那一批 750，核心 tick 只喂核心池）
      不是同一形状：本条量的是「**可见性并集**」（裁定 §2 的口径，也是本模块 D12 预注册的形状），
      ⛔ 不覆盖「全扫 tick 上持仓被挤出宇宙」那个 live 行为。

    单日空仓起点（无跨日 carry）；跨日 carry 用 replay_sequence。
    """
    if account != "hunter":
        raise NotImplementedError("阶段② 盘中重放只支持猎豹(account='hunter')")

    replay_db = replay_db or DEFAULT_REPLAY_DB
    create_replay_db(replay_db)
    account_name = replay_account_name(account, day)

    restore = _stub_live_fetchers()
    daemon, hunter = _new_daemon_and_hunter()

    _reset_day_state(day, account_name, replay_db)

    from src.simulation.portfolio import PaperPortfolio
    from src.simulation.paper_broker import PaperBroker
    pf = PaperPortfolio(use_sqlite3=True, name=account_name,
                        initial_capital=50_000, db_path=replay_db)
    broker = PaperBroker(pf)

    result = _run_intraday_day(day, daemon, pf, broker, set(), pool_size, execute,
                               replay_db, hunter, regime, rotation=rotation)

    restore()  # 还原实时取数器
    cash, total = pf.cash, pf.total_value
    pf.close()

    result.update({
        "account": account,
        "account_name": account_name,
        "universe": "core_pool_intraday+rotation" if rotation else "core_pool_intraday",
        "pool_size": pool_size,
        "equity": {"cash": round(float(cash), 2), "total_value": total},
        "replay_db": replay_db,
    })
    return result


def _reset_seq_state(days: list, account_name: str, replay_db: str) -> None:
    """幂等重放（序列版）：清账户(按名) + 清序列内每日的 replay 信号，一次性。"""
    conn = sqlite3.connect(replay_db, timeout=5)
    try:
        pf = conn.execute("SELECT id FROM sim_portfolios WHERE name=?", (account_name,)).fetchone()
        if pf:
            pid = pf[0]
            for tbl in ("sim_positions", "sim_orders", "sim_trades",
                        "sim_daily_snapshots", "pending_orders"):
                try:
                    conn.execute(f"DELETE FROM {tbl} WHERE portfolio_id=?", (pid,))
                except Exception:
                    pass
            conn.execute("DELETE FROM sim_portfolios WHERE id=?", (pid,))
        for d in days:
            conn.execute("DELETE FROM strategy_signals WHERE date=? AND strategy_name='replay'",
                         (d.isoformat(),))
        conn.commit()
    finally:
        conn.close()


def _load_held_symbols(pf) -> set:
    """从持久账户读当前持仓符号集（跨日 carry 时作宇宙前置）。"""
    out = set()
    try:
        for p in pf.get_active_positions():
            sym = p["symbol"] if isinstance(p, dict) else getattr(p, "symbol", None)
            if sym:
                out.add(str(sym))
    except Exception:
        pass
    return out


def replay_sequence(
    days: list,
    account: str = "hunter",
    replay_db: Optional[str] = None,
    execute: bool = True,
    pool_size: int = 60,
    rotation: bool = False,
) -> dict:
    """跨日顺序重放：单一持久账户逐日 carry 持仓，收盘后 settle_t1 解冻(次日 T+1 可卖)。

    与 replay_day_intraday 的区别：positions 跨日累积 + 每交易日末 T+1 解冻 →
    SELL 信号在次日真正可成交(而非单日空仓起点下同日 T+1 全 no-op)。
    """
    if account != "hunter":
        raise NotImplementedError("跨日重放只支持猎豹(account='hunter')")
    days = sorted(set(days))
    if not days:
        return {"days": [], "per_day": [], "equity": None, **_PIT_MARK}

    replay_db = replay_db or DEFAULT_REPLAY_DB
    create_replay_db(replay_db)
    account_name = f"replay_{account}_{days[0].isoformat()}_{days[-1].isoformat()}"

    restore = _stub_live_fetchers()
    daemon, hunter = _new_daemon_and_hunter()

    _reset_seq_state(days, account_name, replay_db)

    from src.simulation.portfolio import PaperPortfolio
    from src.simulation.paper_broker import PaperBroker
    pf = PaperPortfolio(use_sqlite3=True, name=account_name,
                        initial_capital=50_000, db_path=replay_db)
    broker = PaperBroker(pf)

    positions: set = set()   # 跨日累积持仓集（与 pf 持仓保持同步）
    per_day = []
    for day in days:
        positions = _load_held_symbols(pf) | positions  # 与 pf 对齐(防漂移)
        result = _run_intraday_day(day, daemon, pf, broker, positions, pool_size, execute,
                                   replay_db, hunter, rotation=rotation)
        per_day.append(result)
        # 收盘后 T+1 解冻(真实盘调度器 settle_t1 每日一次)，次日可卖
        pf.settle_t1(day)

    restore()
    cash, total = pf.cash, pf.total_value
    pf.close()

    return {
        "account": account,
        "account_name": account_name,
        "rotation": rotation,
        "days": [d.isoformat() for d in days],
        "per_day": per_day,
        # ⭐ 总账 #201（2026-10-09 用户逐字裁「as_of+limited_pit 做」）：本引擎的 ST 索引用的是
        #   **当前**名字前缀（`_load_prev_close_and_st` / `_run_intraday_day` 的 `is_st_name`）
        #   ⇒ 判的是「今天的 ST」，⛔ 不是重放日的 ST ⇒ 有前视/幸存者偏差
        #   ⇒ ⭐ 本报告只能标 `limited_pit`，⛔ 不得声称「历史 ST 准确」（真值源见 #112）✓
        **_PIT_MARK,
        "equity": {"cash": round(float(cash), 2), "total_value": total},
        "replay_db": replay_db,
    }


def replay_health_check(days: list) -> dict:
    """数据健康检查(第二层预防): 重放前预扫日期范围, 提前标记稀疏日, 分组处理。

    对每个交易日构建 HistoricalQuotes(只读 minute_bars.db, 廉价), 报告每码平均帧数 +
    是否稀疏降级。调用方可据此把「降级日」单独分组: 用较低权重/仅作参考样本(第三层),
    且不打断主重放流程(降级日走 close_snapshot 单帧扫描, 已在 _run_intraday_day 内联处理)。

    返回 {"days": [{day, n_codes, rows_per_code, is_sparse, quality}], "n_degraded", "n_total"}。
    """
    out = []
    n_degraded = 0
    for day in sorted(set(days)):
        hq = HistoricalQuotes(day)
        sparse = hq.is_sparse
        if sparse:
            n_degraded += 1
        out.append({
            "day": day.isoformat(),
            "n_codes": hq.n_codes,
            "rows_per_code": round(hq.rows_per_code, 2),
            "is_sparse": sparse,
            "quality": "degraded" if sparse else "ok",
        })
    return {"days": out, "n_degraded": n_degraded, "n_total": len(out)}
