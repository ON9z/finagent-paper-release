# -*- coding: utf-8 -*-
"""F1 验证探针(只读, 写重定向到临时库): 归因的 gate/execution/signal 三分支是否都是活代码。

背景(brief F1 / 总账 A1):
  旧码在 `if code in signaled:` **内部**才查 rejected; 而 signaled 取自 pre_gate_signals,
  被生死簿拦掉的 BUY 不在该表 ⇒ 落进 else → dim="signal"/"无信号"。
  09-18 已改为**先判** `if code in rejected:`(attribution.py:310)。

本探针回答三件事:
  1. 现行码在实测日上 by_dimension 的 gate/execution/signal 各是多少(分支是否为活代码)。
  2. 反事实: 把判定顺序还原成**旧的**(先 signaled 再 rejected), 同一批日子的计数 ——
     证明守卫「拿已知坏版本喂一遍会 FAIL」(work-style-guard-must-fail-on-known-bad)。
  3. 纯 SQL 独立复算, 不经过归因函数, 交叉验证 gate 计数。

⛔ 只读生产库(uri mode=ro); 写一律进临时库。
用法: python -X utf8 scripts/_probe_f1_attribution.py
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, ".")

from src.agent import attribution as A  # noqa: E402
from src.utils.config_loader import get_data_dir  # noqa: E402

DAYS = ["2026-09-07", "2026-09-08", "2026-09-09", "2026-09-10", "2026-09-11",
        "2026-09-12", "2026-09-15", "2026-09-16", "2026-09-17", "2026-09-18"]
PORTFOLIOS = ["main_paper", "portfolio_2"]

TMP_DB = os.path.join(tempfile.gettempdir(), "f1_probe_persist.db")


def _ro_conn():
    db = str(get_data_dir() / "database" / "market_data.db")
    import sqlite3
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def old_order_by_dimension(day: str, portfolio: str) -> dict:
    """反事实:**已知坏版本**(旧嵌套判定)下的 by_dimension。

    ⚠ 必须复刻**真实的旧形态**(来自 `docs/fix-batch-0830.md` ①的 diff):
        if code in signaled:
            ... 查 gate_rejections → gate
            else → execution
        else:
            signal / 无信号
    `rejected` 查在 `signaled` **内部** ⇒ 在 rejected 但不在 signaled 的单落入 else。
    ⚠ 不能写成扁平 elif(那等价于新码, 反事实会恒等于现状 —— 我第一版就踩了这个坑,
    实测 OLD 列与 NEW 列完全相同, 差点据此误判「F1 缺陷不成立」)。
    只依赖与生产同一套取数函数, 差异只来自**判定顺序**这一个变量。
    """
    from datetime import date as _d
    conn = A._connect()
    try:
        if not A._has_complete_daily_data(conn, day):
            return {}
        pid = A._portfolio_id(conn, portfolio)
        bought = A._bought_symbols(conn, day, pid)
        signaled = A._signaled_symbols(conn, day, portfolio)
        rejected, covered, conflicted = A._gated_symbols(conn, day, portfolio)
        rows = conn.execute(
            "SELECT sd.code, s.name, sd.change_pct, sd.open, sd.low, sd.close, "
            "       sd.pre_close, s.is_st, s.delist_date, s.industry_sw_l1 "
            "FROM stock_daily sd JOIN stocks s ON s.code=sd.code "
            "WHERE sd.date=? AND sd.close>0 AND sd.pre_close>0 "
            "  AND sd.change_pct>=? AND sd.amount>=? ORDER BY sd.change_pct DESC",
            (day, A.MED_GAIN_PCT, A.MIN_AMOUNT)).fetchall()
    finally:
        conn.close()

    by_dim: dict[str, int] = {}
    for code, name, chg, open_, low, close, pre_close, is_st, delist, ind in rows:
        code = str(code); name = name or ""
        if A._is_st_name(name) or delist or A._is_beijing_exchange(code):
            continue
        if code in bought or code in covered:
            continue
        # ↓↓↓ 旧嵌套顺序(已知坏版本) ↓↓↓
        if code in signaled:
            dim = "gate" if code in rejected else "execution"
        else:
            dim = "signal"
        by_dim[dim] = by_dim.get(dim, 0) + 1
    return by_dim


def sql_gate_count(day: str, portfolio: str) -> int:
    """纯 SQL: 当日被判 reject 的 BUY 股数(与归因函数无关的独立复算)。"""
    conn = _ro_conn()
    try:
        return conn.execute(
            "SELECT COUNT(DISTINCT symbol) FROM gate_rejections "
            "WHERE date=? AND signal_type='BUY' AND portfolio=? AND verdict='reject'",
            (day, portfolio)).fetchone()[0]
    finally:
        conn.close()


def sql_pre_gate_count(day: str, portfolio: str) -> int:
    conn = _ro_conn()
    try:
        return conn.execute(
            "SELECT COUNT(DISTINCT symbol) FROM pre_gate_signals "
            "WHERE date=? AND signal_type='BUY' AND portfolio=?",
            (day, portfolio)).fetchone()[0]
    finally:
        conn.close()


def main():
    from datetime import date as _d
    print(f"== F1 探针 | 生产库只读 | 写 → {TMP_DB} ==", flush=True)
    print(f"{'day':11s} {'pf':12s} {'n_missed':>8s} | {'NEW gate':>8s} {'NEW exec':>8s} "
          f"{'NEW sig':>7s} | {'OLD gate':>8s} {'OLD exec':>8s} {'OLD sig':>7s} | "
          f"{'SQL rej':>7s} {'SQL pre':>7s}", flush=True)
    print("-" * 118, flush=True)
    tot = {"ng": 0, "ne": 0, "ns": 0, "og": 0, "oe": 0, "os": 0}
    for day in DAYS:
        for pf in PORTFOLIOS:
            r = A.analyze_missed_winners(_d.fromisoformat(day), pf, persist_db=TMP_DB)
            if not r.get("guarded"):
                print(f"{day:11s} {pf:12s}   (guarded=False, 当日日线未入库)", flush=True)
                continue
            bd = r["by_dimension"]
            od = old_order_by_dimension(day, pf)
            ng, ne, ns = bd.get("gate", 0), bd.get("execution", 0), bd.get("signal", 0)
            og, oe, os_ = od.get("gate", 0), od.get("execution", 0), od.get("signal", 0)
            tot["ng"] += ng; tot["ne"] += ne; tot["ns"] += ns
            tot["og"] += og; tot["oe"] += oe; tot["os"] += os_
            print(f"{day:11s} {pf:12s} {r['n_missed']:>8d} | {ng:>8d} {ne:>8d} {ns:>7d} | "
                  f"{og:>8d} {oe:>8d} {os_:>7d} | {sql_gate_count(day, pf):>7d} "
                  f"{sql_pre_gate_count(day, pf):>7d}", flush=True)
    print("-" * 118, flush=True)
    print(f"{'TOTAL':11s} {'':12s} {'':>8s} | {tot['ng']:>8d} {tot['ne']:>8d} {tot['ns']:>7d} | "
          f"{tot['og']:>8d} {tot['oe']:>8d} {tot['os']:>7d} |", flush=True)
    print()
    print("判读: NEW gate>0 ⇒ 现行码 gate 分支是**活代码**(F1 已修且生效);", flush=True)
    print("      OLD gate==0 且 OLD sig 远大于 NEW sig ⇒ 旧序把「被闸门拦」塌进「无信号」(F1 缺陷成立)。", flush=True)


if __name__ == "__main__":
    main()
