"""恐慌极值逆向 — 执行轨的可触发动作 (C2)。

把 panic_extreme(市场级择时)从 orchestrator 的「提醒级」提升为执行轨的「可触发动作」。
这是 docs/factor-to-decision-gap.md 路线 C 的第 2 步(第 1 步 C1 回测确认已落盘
docs/effective-factor-wiring.json: 唯一正向期望时机信号 = panic_extreme)。

回测结论 (sentiment_extreme_backtester.py, 上证 2604 天, **2026-09-18 重跑**): 恐慌
(跌停家数 z>2, n=67)后 20 日指数 +1.31%(无条件基线 +0.31%, 4.2x), 反转命中率 57%;
亢奋顶反向证伪(不空)。⚠ 数值随数据窗口漂移(09-04 首跑 +1.33%)—— 引用必带窗口。

规则 (用户 09-06 定稿):
  - 账户: execution_track(只写 exec_* 表, 与 main_paper/portfolio_2 的 sim_* 表完全隔离)。
  - 篮子: 宽基指数 ETF(默认 510300 沪深300ETF, 最忠实「指数反弹」口径、流动性最好)。
  - 仓位: 可用现金 20% 上限(模块自述「提醒级非重仓梭哈」)。
  - 退出: 买入后第 20 个交易日无条件卖出。不设止盈/止损(回测口径=拿满 20 日;
    项目三次证伪「卖太早」: GARCH 止损全负 PnL、鳄鱼中位 2 日卖飞)。
  - 触发: 盘后 run_daily(15:05)。is_panic 且无持仓 → 买; 持有满 20 交易日 → 无条件卖。

隔离铁律: 只读 get_panic_extreme(stock_daily) + 只写 exec_* 表; 不碰 sim_* / global_state
/ daemon / orchestrator 任何状态。恐慌 ETF 用独立 symbol(510300), 永不出现在红利低波
篮子, 故 symbol 本身即唯一标识(exec_orders 里 BUY 510300 即恐慌买入, 无需额外 tag)。

纸面说明: execution_track 是纸面账本, 本模块动作产出的是「可人工复制的真金指令」,
用户可选择跟单或不跟。无真实资金风险。

用法:
  from src.agent.panic_rebalance import run_panic
  result = run_panic(date(2026, 9, 6))
"""
from __future__ import annotations

import sqlite3
from datetime import date

from src.simulation.execution_ledger import (
    LedgerValidationError, ExecutionLedger, DB, board_lot_qty,
)
from src.analysis.panic_extreme import get_panic_extreme
from src.utils.calendar import get_calendar
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

PANIC_ETF = "510300"      # 沪深300ETF(宽基指数反弹口径; 可改 510050 上证50 / 510210 上证综指)
PANIC_HOLD_DAYS = 20      # 持有交易日数, 到期无条件卖
PANIC_PCT = 0.20          # 可用现金 20% 上限(提醒级, 非重仓)
PANIC_STALE_DAYS = 3      # 恐慌信号距今 >3 交易日视为过期, 不追(防多日停机后追过期信号)


def _etf_close(asof: date) -> float | None:
    """PANIC_ETF 最新收盘价(date<=asof, close>0)。缺数据返回 None。"""
    conn = sqlite3.connect(DB)
    try:
        r = conn.execute(
            "SELECT close FROM stock_daily WHERE code=? AND close>0 AND date<=? "
            "ORDER BY date DESC LIMIT 1", (PANIC_ETF, asof.isoformat())).fetchone()
        return float(r[0]) if r and r[0] else None
    finally:
        conn.close()


def _held_qty(led: ExecutionLedger) -> float:
    """当前 PANIC_ETF 持仓股数(无持仓返回 0)。"""
    for p in led.snapshot()["positions"]:
        if p["symbol"] == PANIC_ETF:
            return float(p["qty"])
    return 0.0


def _entry_date(led: ExecutionLedger) -> date | None:
    """最近一笔 PANIC_ETF FILLED BUY 的交易日 = 当前持仓建仓日。无记录返回 None。"""
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    try:
        acct = conn.execute("SELECT id FROM exec_account WHERE name=?",
                            (led.name,)).fetchone()
        if not acct:
            return None
        r = conn.execute(
            "SELECT MAX(ts) FROM exec_orders WHERE account_id=? AND symbol=? "
            "AND action='BUY' AND status='FILLED'", (acct["id"], PANIC_ETF)).fetchone()
        if not r or not r[0]:
            return None
        return date.fromisoformat(r[0])
    finally:
        conn.close()


def run_panic_exit(asof: date) -> dict:
    """持有满 PANIC_HOLD_DAYS 交易日 → 无条件卖。无持仓/未到期 → 跳过。"""
    led = ExecutionLedger()
    qty = _held_qty(led)
    if qty <= 0:
        return {"stage": "panic_exit", "ok": True, "action": None,
                "reason": "无恐慌 ETF 持仓"}
    entry = _entry_date(led)
    if entry is None:
        return {"stage": "panic_exit", "ok": False, "action": None,
                "reason": "持仓无建仓日(账本异常)"}
    cal = get_calendar()
    exit_date = cal.add_trading_days(entry, PANIC_HOLD_DAYS)
    held_days = cal.trading_days_count(entry, asof) - 1  # 不含建仓日的持有交易日数
    if asof < exit_date:
        return {"stage": "panic_exit", "ok": True, "action": None,
                "reason": f"持有 {held_days} 交易日, 未满 {PANIC_HOLD_DAYS}, "
                          f"到期 {exit_date.isoformat()}"}
    price = _etf_close(asof)
    if not price:
        return {"stage": "panic_exit", "ok": False, "action": None,
                "reason": "无 ETF 价格, 无法卖"}
    r = led.sell(PANIC_ETF, qty, price, asof.isoformat())
    if r["ok"]:
        logger.info("恐慌逆向卖出 %s %s 股 @%.3f(持有 %d 交易日到期)",
                    PANIC_ETF, r["qty"], r["price"], held_days)
    return {"stage": "panic_exit", "ok": r["ok"], "action": "SELL",
            "held_days": held_days, "result": r}


def run_panic_buy(asof: date) -> dict:
    """is_panic 且无持仓 → 买 20% 可用现金的宽基 ETF。非恐慌/已持仓/信号过期 → 跳过。"""
    led = ExecutionLedger()
    if _held_qty(led) > 0:
        return {"stage": "panic_buy", "ok": True, "action": None,
                "reason": "已持有恐慌 ETF, 不加仓(单一信号、单一仓位)"}
    sig = get_panic_extreme(asof)
    if sig is None:
        return {"stage": "panic_buy", "ok": True, "action": None,
                "reason": "恐慌信号数据不足(滚动 250 交易日未满/无数据)"}
    if not sig.get("is_panic"):
        return {"stage": "panic_buy", "ok": True, "action": None,
                "reason": f"非恐慌(signal={sig.get('signal')})"}
    # 过期守卫: 信号日期距今 >3 交易日不追(防停机后追过期信号; 正常每日跑最多差 1 日)
    cal = get_calendar()
    sig_date = date.fromisoformat(sig["date"])
    if cal.trading_days_count(sig_date, asof) > PANIC_STALE_DAYS:
        return {"stage": "panic_buy", "ok": True, "action": None,
                "reason": f"恐慌信号已过期({sig['date']} 距今>3 交易日), 不追"}
    price = _etf_close(asof)
    if not price:
        return {"stage": "panic_buy", "ok": False, "action": None,
                "reason": "无 ETF 价格, 无法买"}
    cash = float(led.snapshot()["cash"])
    budget = cash * PANIC_PCT
    # 510300 走主板 100 整数倍 ⇒ 与旧 `_lot_size` 结果**逐值相同**（账本 `957` 复核）
    qty = board_lot_qty(PANIC_ETF, budget, price)
    if qty <= 0:
        return {"stage": "panic_buy", "ok": False, "action": None,
                "reason": f"20% 现金(¥{budget:,.0f})不足以买 1 手(价 {price})"}
    try:
        r = led.buy(PANIC_ETF, float(qty), price, asof.isoformat())
    except LedgerValidationError as _ex:
        # ⚠ 裁决 #1：边界 catch 转失败（该文件原来【零 except】）
        return {"stage": "panic_buy", "ok": False, "action": None,
                "reason": f"参数非法: {_ex}"}
    if r["ok"]:
        logger.info("恐慌逆向买入 %s %s 股 @%.3f(信号 %s 跌停 z=%s)",
                    PANIC_ETF, r["qty"], r["price"], sig["date"], sig["z_limit_down"])
    return {"stage": "panic_buy", "ok": r["ok"], "action": "BUY",
            "signal": sig, "result": r}


def run_panic(asof: date) -> dict:
    """C2 全流程: 先卖(到期)后买(恐慌)。返回 {exit, buy, acted}。"""
    exit_r = run_panic_exit(asof)
    buy_r = run_panic_buy(asof)
    acted = bool(exit_r.get("action") or buy_r.get("action"))
    return {"stage": "panic", "exit": exit_r, "buy": buy_r, "acted": acted}
