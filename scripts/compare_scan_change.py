"""对比「猎豹开全市场扫描」前后的行为变化 — 08-28 上线的行为变更验证。

背景: 08-28 前 `_tick_counter` 是两账户共享且在 `_execute_trading_cycle` 内自增,
导致 `%FULL_SCAN_EVERY_N==0` 只有一个账户能命中(且哪个账户是每天开盘随机决定的)。
08-27 实测猎豹 pre-gate 信号 7 条 / 鳄鱼 406 条。08-28 改为每账户独立计数器 +
相位错开, 两账户都能全扫。

这是一个**未回测的行为变更**: 猎豹 top-3 候选的来源从 ~65 只核心池扩大到 750 只
全市场轮转, 排序结果会变。本脚本量化「变了多少、往哪变」。

⚠ 本脚本只读, 不写任何表。

用法::

    python scripts/compare_scan_change.py                    # 默认对比 08-27(改前) vs 今天
    python scripts/compare_scan_change.py 2026-08-27 2026-08-28
"""

from __future__ import annotations

import os
import sqlite3
import sys
from collections import Counter

MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ACCOUNTS = [("main_paper", 1, "猎豹"), ("portfolio_2", 2, "鳄鱼")]


def _q(conn, sql, args=()):
    return conn.execute(sql, args).fetchall()


def pre_gate(conn, day):
    """pre-gate 信号: 扫描宇宙宽度的直接证据。"""
    out = {}
    for pf, _pid, label in ACCOUNTS:
        rows = _q(conn,
                  "SELECT COUNT(*), COUNT(DISTINCT symbol) FROM pre_gate_signals "
                  "WHERE date=? AND portfolio=?", (day, pf))
        by_strat = _q(conn,
                      "SELECT strategy_name, signal_type, COUNT(*) FROM pre_gate_signals "
                      "WHERE date=? AND portfolio=? GROUP BY 1,2 ORDER BY 3 DESC", (day, pf))
        out[label] = {"n": rows[0][0], "symbols": rows[0][1], "by_strat": by_strat}
    return out


def trades(conn, day):
    """成交笔数/换手额/费用: 行为变更的成本侧。"""
    out = {}
    for pf, pid, label in ACCOUNTS:
        r = _q(conn,
               "SELECT COUNT(*), COALESCE(SUM(amount),0), COALESCE(SUM(commission),0), "
               "       COUNT(DISTINCT symbol) "
               "FROM sim_trades WHERE portfolio_id=? AND executed_at LIKE ?",
               (pid, day + "%"))[0]
        out[label] = {"n": r[0], "amount": r[1], "fee": r[2], "symbols": r[3]}
    return out


def traded_universe(conn, day):
    """成交标的画像: 判断候选来源是否从「核心池」变成「涨幅榜」。

    核心池 = 前一交易日成交额 top50 的大盘股 + top15 ETF。若开全扫后成交标的
    大量落在核心池之外, 说明候选来源确实变宽了 —— 这正是要观察的变化。
    """
    prev = _q(conn, "SELECT date FROM stock_daily WHERE close>0 AND date<? "
                    "GROUP BY date HAVING COUNT(*)>1000 ORDER BY date DESC LIMIT 1", (day,))
    if not prev:
        return None
    prev = prev[0][0]
    core = {r[0] for r in _q(conn,
        "SELECT code FROM stock_daily WHERE date=? AND close>0 AND amount>10000000 "
        "AND code NOT LIKE '1%' AND code NOT LIKE '5%' AND code NOT LIKE '8%' "
        "AND code NOT LIKE '92%' "
        "ORDER BY amount DESC LIMIT 50", (prev,))}
    core |= {r[0] for r in _q(conn,
        "SELECT code FROM stock_daily WHERE date=? AND close>0 AND amount>5000000 "
        "AND (code LIKE '51%' OR code LIKE '15%' OR code LIKE '58%') AND code NOT LIKE '511%' "
        "ORDER BY amount DESC LIMIT 15", (prev,))}

    out = {}
    for pf, pid, label in ACCOUNTS:
        syms = [r[0] for r in _q(conn,
            "SELECT DISTINCT symbol FROM sim_trades WHERE portfolio_id=? AND executed_at LIKE ?",
            (pid, day + "%"))]
        if not syms:
            out[label] = None
            continue
        outside = [s for s in syms if s not in core]
        # 当日涨跌幅分位: 若成交标的集中在涨幅榜头部, 说明在追当日强势股
        ranks = []
        for s in syms:
            r = _q(conn, "SELECT change_pct FROM stock_daily WHERE date=? AND code=?", (day, s))
            if r and r[0][0] is not None:
                pct = _q(conn, "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0 "
                               "AND change_pct IS NOT NULL AND change_pct < ?", (day, r[0][0]))[0][0]
                tot = _q(conn, "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0 "
                               "AND change_pct IS NOT NULL", (day,))[0][0]
                if tot:
                    ranks.append(pct / tot)
        out[label] = {"n": len(syms), "outside_core": len(outside),
                      "outside_list": outside[:8],
                      "avg_pctile": sum(ranks) / len(ranks) if ranks else None}
    return out


def report(day, conn):
    print(f"\n{'='*62}\n  {day}\n{'='*62}")
    pg, tr, tu = pre_gate(conn, day), trades(conn, day), traded_universe(conn, day)

    print("\n[1] pre-gate 信号(扫描宽度的直接证据)")
    for label in ("猎豹", "鳄鱼"):
        d = pg[label]
        print(f"  {label}: {d['n']:>4} 条 / {d['symbols']:>4} 只标的")
        for s, t, n in d["by_strat"][:5]:
            print(f"        {s:<18} {t:<5} {n}")
    if pg["猎豹"]["n"] and pg["鳄鱼"]["n"]:
        print(f"  → 鳄鱼/猎豹 倍数: {pg['鳄鱼']['n'] / pg['猎豹']['n']:.1f}x "
              f"(08-27 改前是 58.0x; 接近 1 说明两账户都全扫了)")

    print("\n[2] 成交与成本")
    for label in ("猎豹", "鳄鱼"):
        d = tr[label]
        rate = f"{d['fee'] / d['amount']:.3%}" if d["amount"] else "-"
        print(f"  {label}: {d['n']:>3} 笔 / {d['symbols']:>3} 只 / 额 {d['amount']:>12,.0f} / "
              f"费 {d['fee']:>8,.2f} ({rate})")

    print("\n[3] 成交标的画像(候选来源是否变宽)")
    if tu is None:
        print("  当日行情未入库, 无法判定")
    else:
        for label in ("猎豹", "鳄鱼"):
            d = tu[label]
            if not d:
                print(f"  {label}: 无成交")
                continue
            pct = f"{d['avg_pctile']:.0%}" if d["avg_pctile"] is not None else "?"
            print(f"  {label}: {d['outside_core']}/{d['n']} 只在核心池之外 "
                  f"| 平均涨跌幅分位 {pct}")
            if d["outside_list"]:
                print(f"        池外标的: {d['outside_list']}")
    return {"pre_gate": pg, "trades": tr, "universe": tu}


def main():
    import datetime
    args = sys.argv[1:]
    if len(args) >= 2:
        days = args[:2]
    else:
        days = ["2026-08-27", datetime.date.today().isoformat()]

    if not os.path.exists(MARKET_DB):
        print(f"数据库不存在: {MARKET_DB}")
        return 2
    conn = sqlite3.connect(MARKET_DB)
    try:
        res = {d: report(d, conn) for d in days}
    finally:
        conn.close()

    a, b = days
    pa, pb = res[a]["pre_gate"]["猎豹"]["n"], res[b]["pre_gate"]["猎豹"]["n"]
    ta, tb = res[a]["trades"]["猎豹"]["n"], res[b]["trades"]["猎豹"]["n"]
    fa, fb = res[a]["trades"]["猎豹"]["fee"], res[b]["trades"]["猎豹"]["fee"]
    print(f"\n{'='*62}\n  判定 ({a} → {b})\n{'='*62}")
    print(f"  猎豹 pre-gate 信号: {pa} → {pb}",
          "✅ 全扫已生效" if pb >= pa * 5 else "⚠ 未见明显放大 —— 确认 daemon 是否已重启加载新代码")
    print(f"  猎豹 成交笔数: {ta} → {tb}   费用: {fa:.2f} → {fb:.2f}")
    if pb == 0:
        print("  ⚠ 猎豹当日无 pre-gate 信号 —— 非交易日, 或 daemon 未运行")
    print("\n  要盯的三件事:")
    print("   1. 猎豹信号数是否从个位数跳到数百(全扫生效)")
    print("   2. 成交笔数/费用是否明显上升(换手成本)")
    print("   3. 成交标的是否从核心池转向涨幅榜(候选来源变化 = 要回测的那个变量)")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
