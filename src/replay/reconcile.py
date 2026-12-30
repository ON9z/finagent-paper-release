"""三层对账探针（阶段①，缺陷 6 落地）。

三个可测量指标，定义按用户反馈细化——**只比「信号生成阶段」，不比「成交阶段」**：

1. **信号级 recall**（主指标）：重放 A 级 BUY 信号 vs 真实盘当日已执行 BUY 信号的符号重叠率。
   recall = |重放BUY ∩ 真实BUY| / |真实BUY|。余量 = 时点盲区(stub 掉实时资金流/控盘/黑名单/新闻)。
2. **订单级一致率**（结构指标）：重放订单 vs 真实订单在 (symbol, direction) 上的一致比例 +
   价格偏离度(<0.5%)。MVP 阶段仓位/宇宙未对齐，此指标仅作「结构可对」验证，非 bit-exact。
3. **状态级终值误差**（结构指标）：重放账户总权益 vs 真实盘当日收盘总权益的相对误差。
   MVP 阶段不会收敛(仓位模型/宇宙轮换未复刻)，如实报告，不作「假绿」。

所有指标都**如实标注哪些是「可对」哪些是「待对齐」**，避免把结构验证冒充等价验证。
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from typing import Optional

from src.replay.replay_db import MARKET_DATA_DB, DEFAULT_REPLAY_DB
from src.utils.constants import LLM_CALL_LOG_ACCOUNT


def _load_signals(db: str, day: date, strategy_name: Optional[str] = None) -> set:
    """返回 {(symbol, direction)} 集合（BUY 与 SELL 都算，分方向对账）。"""
    conn = sqlite3.connect(db, timeout=5)
    try:
        q = "SELECT symbol, signal_type FROM strategy_signals WHERE date=?"
        args = [day.isoformat()]
        if strategy_name is not None:
            q += " AND strategy_name=?"
            args.append(strategy_name)
        return {(r[0], r[1]) for r in conn.execute(q, args)}
    finally:
        conn.close()


def _load_pre_gate_signals(db: str, day: date, portfolio: str = "main_paper") -> set:
    """真实盘信号生成阶段基准(pre-gate_signals), 按账户过滤。

    返回 {(symbol, signal_type)}。表不存在(旧库, 尚未有 pre-gate 落库)时返回空集 →
    recall=None(无基准, 如实标注不假绿)。
    """
    try:
        conn = sqlite3.connect(db, timeout=5)
        try:
            rows = conn.execute(
                "SELECT symbol, signal_type FROM pre_gate_signals WHERE date=? AND portfolio=?",
                (day.isoformat(), portfolio)).fetchall()
            return {(r[0], r[1]) for r in rows}
        finally:
            conn.close()
    except sqlite3.OperationalError:
        return set()


def _load_crocodile_recommendations(db: str, day: date,
                                    account: str = LLM_CALL_LOG_ACCOUNT) -> set:
    """真实盘鳄鱼(portfolio_2)当日 LLM 决策基准, 读 llm_call_log.recommendations_json。

    返回 {(symbol, direction)}。表不存在(旧库)/当日无记录/JSON 解析失败 → 空集 →
    recall=None(无基准, 如实标注不假绿)。
    """
    try:
        conn = sqlite3.connect(db, timeout=5)
        try:
            row = conn.execute(
                "SELECT recommendations_json FROM llm_call_log WHERE date=? AND account=?",
                (day.isoformat(), account)).fetchone()
        finally:
            conn.close()
        if not row or not row[0]:
            return set()
        recs = json.loads(row[0])
        return {(r.get("symbol", ""), r.get("direction", ""))
                for r in recs if isinstance(r, dict)}
    except (sqlite3.OperationalError, ValueError, TypeError):
        return set()


def data_integrity_check(portfolio: str = "portfolio_2",
                         db: str = MARKET_DATA_DB) -> dict:
    """成交↔现金↔持仓三表对账(数据完整性探针, 缺陷 6 扩展)。

    「结构健康 ≠ 内容正确」的落地: 成交日志(sim_trades)本身可能藏幽灵行, 必须与
    sim_positions(当前持仓) + sim_portfolios(当前现金) 对账才能发现:

      1. 幽灵卖(卖>买): 卖出从未买入的股票 → 注入假现金(08-30 实测 3 只 +156,814)。
      2. 幽灵买(买-卖>持有): 买入后消失(从未真正持有/被无卖单清理, 08-30 实测 23 只 ~94 万)。
      3. 现金脱节: initial + Σ卖 - Σ买 ≠ 当前现金(成交与现金各自维护, 08-30 实测 776K 缺口)。

    total_cost 口径: BUY 现金流出为正, SELL 现金流入为正(见 portfolio.execute_buy/sell)。
    现金对账阈值 <1 元(非 0): 数百笔成交每笔 ±0.005 舍入可累积到 ~1.7 元, 且实测 main_paper
    存在一次性 0.08 历史漂移(08-10 无成交日, 无现行代码路径产生, 疑历史清理残留)。真实 bug
    (幽灵单/费用口径错误)会产生数百~百万级 gap, 远在此阈值之外, 不会漏报。

    返回:
      phantom_sells: [{"symbol","buy_qty","sell_qty","gap"}]          gap>0 = 超卖
      phantom_buys:  [{"symbol","buy_qty","sell_qty","held_qty","gap"}] gap>0 = 买后消失
      cash_recon:    {"initial","sum_buy","sum_sell","expected_cash","actual_cash","gap"}
      clean: bool(三者全零才 True); 账户不存在时 clean=None
    """
    conn = sqlite3.connect(db, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        pf = conn.execute(
            "SELECT id, initial_capital, cash FROM sim_portfolios WHERE name=?",
            (portfolio,)).fetchone()
        if not pf:
            return {"clean": None, "reason": f"账户 {portfolio} 不存在"}

        trades = conn.execute(
            "SELECT symbol, "
            "SUM(CASE WHEN direction='BUY' THEN quantity ELSE 0 END) buy_qty, "
            "SUM(CASE WHEN direction='SELL' THEN quantity ELSE 0 END) sell_qty "
            "FROM sim_trades WHERE portfolio_id=? GROUP BY symbol", (pf["id"],)).fetchall()
        held = {r["symbol"]: (r["qty"] or 0) for r in conn.execute(
            "SELECT symbol, SUM(total_qty) qty FROM sim_positions "
            "WHERE portfolio_id=? AND total_qty>0 GROUP BY symbol", (pf["id"],))}

        phantom_sells, phantom_buys = [], []
        for r in trades:
            sym, bq, sq = r["symbol"], r["buy_qty"], r["sell_qty"]
            h = held.get(sym, 0)
            if sq > bq:
                phantom_sells.append({"symbol": sym, "buy_qty": bq,
                                      "sell_qty": sq, "gap": sq - bq})
            if bq - sq > h:
                phantom_buys.append({"symbol": sym, "buy_qty": bq, "sell_qty": sq,
                                     "held_qty": h, "gap": bq - sq - h})

        agg = {r["direction"]: (r["tc"] or 0.0) for r in conn.execute(
            "SELECT direction, SUM(total_cost) tc FROM sim_trades "
            "WHERE portfolio_id=? GROUP BY direction", (pf["id"],)).fetchall()}
        sum_buy = agg.get("BUY", 0.0)
        sum_sell = agg.get("SELL", 0.0)
        expected_cash = round(float(pf["initial_capital"]) + sum_sell - sum_buy, 2)
        actual_cash = round(float(pf["cash"]), 2)
        cash_recon = {"initial": float(pf["initial_capital"]),
                      "sum_buy": round(sum_buy, 2), "sum_sell": round(sum_sell, 2),
                      "expected_cash": expected_cash, "actual_cash": actual_cash,
                      "gap": round(actual_cash - expected_cash, 2)}

        clean = (not phantom_sells and not phantom_buys
                 and abs(cash_recon["gap"]) < 1.0)
        return {"phantom_sells": phantom_sells, "phantom_buys": phantom_buys,
                "cash_recon": cash_recon, "clean": clean}
    finally:
        conn.close()


def reconcile_crocodile(day: date, replay_result: dict,
                        db: str = MARKET_DATA_DB) -> dict:
    """鳄鱼重放对账: 重放 recommendations vs llm_call_log 真实决策(portfolio_2)。

    ``replay_result`` 来自 ``AgentOrchestrator.replay_daily_cycle`` 返回值。
    只比「信号生成阶段」(BUY/SELL 符号重叠), 与猎豹 `run_reconciliation` 同口径。
    """
    replayed = {(r.get("symbol", ""), r.get("direction", ""))
                for r in replay_result.get("recommendations", [])}
    real = _load_crocodile_recommendations(db, day)
    return {
        "day": day.isoformat(),
        "regime": replay_result.get("regime"),
        "degraded": replay_result.get("degraded", False),
        "signal_recall": signal_recall(replayed, real),
        "data_integrity": data_integrity_check("portfolio_2", db),
    }


def _load_real_orders(day: date) -> list[dict]:
    """真实盘猎豹(main_paper)当日成交订单 (symbol, direction, price)。"""
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        rows = conn.execute(
            "SELECT t.symbol, t.direction, t.price FROM sim_trades t "
            "JOIN sim_portfolios p ON t.portfolio_id=p.id "
            "WHERE p.name='main_paper' AND t.executed_at LIKE ?",
            (day.isoformat() + "%",)).fetchall()
        return [{"symbol": r[0], "direction": r[1], "price": float(r[2])} for r in rows]
    finally:
        conn.close()


def _dir_recall(replayed: set, real: set) -> dict:
    """单方向 recall：replayed/real 均为 {symbol} 集合。"""
    inter = replayed & real
    return {
        "replayed": len(replayed),
        "real": len(real),
        "overlap": len(inter),
        "recall": round(len(inter) / len(real), 4) if real else None,
        "missed": sorted(real - replayed),
        "extra": sorted(replayed - real),
    }


def signal_recall(replayed: set, real: set) -> dict:
    """信号级 recall：按方向(BUY/SELL)分别比符号重叠率。

    replayed/real 均为 {(symbol, direction)} 集合。真实盘信号史(策略信号表)从 08-25
    起才落库, 之前为空 → 早期交易日 recall=None(无基准, 如实标注, 不作假绿)。
    """
    replayed_buy = {s for s, d in replayed if d == "BUY"}
    real_buy = {s for s, d in real if d == "BUY"}
    replayed_sell = {s for s, d in replayed if d == "SELL"}
    real_sell = {s for s, d in real if d == "SELL"}
    return {
        "buy": _dir_recall(replayed_buy, real_buy),
        "sell": _dir_recall(replayed_sell, real_sell),
    }


def order_consistency(replayed_orders: list[dict], real_orders: list[dict],
                      price_tol: float = 0.005) -> dict:
    """(symbol,direction) 一致率 + 价格偏离度(<price_tol)。"""
    real_key = {(o["symbol"], o["direction"]) for o in real_orders}
    real_price = {(o["symbol"], o["direction"]): o["price"] for o in real_orders}
    if not replayed_orders:
        return {"match": 0, "total": 0, "rate": None, "price_dev_ok": 0}
    # ⚠ 真实盘当日零成交时**没有基准可比**, 必须返回 None 而不是算出 0.0。
    #   原来漏了这个守卫: real_orders=[] 且重放产生了订单 → match 恒 0 → rate=0.0,
    #   会被读成「重放全错」这种刺眼的红色, 实际含义是「今天没东西可对」。
    #   main_paper 近 10 个交易日里就有 3 天零成交(08-25/08-24/08-18), 分支可达。
    #   同族教训: 无基准必须 None, 不能假绿也不能假红。
    if not real_orders:
        return {"match": 0, "total": len(replayed_orders), "rate": None,
                "price_dev_ok": 0, "price_dev_rate": None,
                "note": "真实盘当日零成交, 无基准可比"}

    match = 0
    price_ok = 0
    for o in replayed_orders:
        k = (o["symbol"], o["direction"])
        if k in real_key:
            match += 1
            rp = real_price[k]
            if rp and abs(o["price"] - rp) / rp < price_tol:
                price_ok += 1
    n = len(replayed_orders)
    return {
        "match": match, "total": n,
        "rate": round(match / n, 4),
        "price_dev_ok": price_ok,
        "price_dev_rate": round(price_ok / match, 4) if match else None,
    }


def state_terminal_error(replay_total: float, real_total: float) -> dict:
    """重放账户 vs 真实盘收盘总权益相对误差。"""
    if not real_total:
        return {"replay_total": replay_total, "real_total": real_total, "error": None}
    return {
        "replay_total": round(replay_total, 2),
        "real_total": round(real_total, 2),
        "error": round(abs(replay_total - real_total) / real_total, 6),
    }


def run_reconciliation(day: date, replay_result: dict,
                       replay_db: str = DEFAULT_REPLAY_DB) -> dict:
    """汇总三层对账。``replay_result`` 来自 driver.replay_single_day 返回值。"""
    replayed = _load_signals(replay_db, day, strategy_name="replay")
    real = _load_pre_gate_signals(MARKET_DATA_DB, day, portfolio="main_paper")
    real_orders = _load_real_orders(day)

    recall = signal_recall(replayed, real)
    orders = order_consistency(replay_result.get("orders", []), real_orders)

    # 真实盘**当日**收盘总权益 —— 必须按 day 取历史快照。
    # ⚠ 原实现读 sim_portfolios.cash + sim_positions.market_value, 这两张表存的是
    #   **当前**状态、没有 date 维度, 等于拿「今天的权益」去和「重放某个历史日的权益」比。
    #   实测: 重放 08-18 时分母应为 48326.83, 原实现给 46004.38 → 静默少算 4.81%,
    #   而重放最新交易日恰好相等 → 「碰巧正确」, 平时看不出来。
    #   正解是 sim_daily_snapshots(portfolio_id, date) 的当日 total_value。
    real_total = 0.0
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        pf = conn.execute("SELECT id FROM sim_portfolios WHERE name='main_paper'").fetchone()
        if pf:
            snap = conn.execute(
                "SELECT total_value FROM sim_daily_snapshots "
                "WHERE portfolio_id=? AND date=?", (pf[0], day.isoformat())).fetchone()
            if snap and snap[0]:
                real_total = float(snap[0])
            # 无当日快照 → real_total 保持 0.0, state_terminal_error 会返回 error=None
            # (无基准), 这是对的: 宁可显示「无法判定」也不能拿当前权益冒充历史权益。
    finally:
        conn.close()

    state = state_terminal_error(replay_result.get("equity", {}).get("total_value", 0.0), real_total)

    return {
        "day": day.isoformat(),
        "signal_recall": recall,
        "order_consistency": orders,
        "state_terminal_error": state,
        "real_orders_count": len(real_orders),
    }
