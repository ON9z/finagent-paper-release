# -*- coding: utf-8 -*-
"""校准: `query_symbol_ranking` 的**代价模型** + 用**有效窗口**重测交易所覆盖。

## 为什么必须校准（而不是拿一次测量当模型）
上一轮测得（rb2410, start=2023-06-01）:
    days=200 →  11.83s
    days=250 →  39.18s
    days=300 → 104.78s
    days=400 → 176.54s
**比值不自洽**（+50 天: ×3.31 与 ×2.67; +100 天: ×1.68）
⇒ 单次测量混了服务端排队/抖动 ⇒ 必须**重复测量**取中位数。

⚠ 这个数直接决定**抢拉可不可行**：若单次 ~180s，则 `5,450 合约 × 3 榜`
= 816 小时 ≫ 8 天窗口 ⇒ **方案作废**。所以这是最高优先级的一测。

## 同时纠正上一轮我自己的误判
上轮 Q5 用 `start=2024-01-01, days=5` 测 CFFEX/INE/GFEX 得 0 行，我差点写成
「这些交易所无数据」——**错的**：那个窗口对 `IF2409` 是**远月**，按 Q2 规律必然 0 行。
**⇒ 本轮改用「到期前 2 个月」这个对该合约**有效**的窗口重测。**

## 三部分
- **A 代价模型**: rb2410（已知活跃期 2024-01-05~2024-10-15 = 184 交易日），
  变 `days` ∈ {5,20,50,100,200}，各测 **3 次** 取中位数 ⇒ 拟合 `t(days)`。
- **B 分块 vs 单次**: 同样覆盖 184 天，用 N 个小窗口拼（days=20 × 步进 28 日历日）
  vs 1 个大窗口 ⇒ 比总耗时。**若分块更便宜，抢拉就用分块。**
- **C 交易所覆盖（有效窗口）**: CFFEX / INE / GFEX，start = 到期前 2 个月。
"""
from __future__ import annotations

import os
import statistics
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _auth():
    u = p = None
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for ln in open(os.path.join(here, ".env"), encoding="utf-8", errors="replace"):
        if ln.startswith("TQ"):
            k, _, v = ln.partition("=")
            k = k.strip(); v = v.strip().strip('"').strip("'")
            if k.endswith("USER"):
                u = v
            if k.endswith("PASS") or k.endswith("PASSWORD"):
                p = v
    return u, p


def _ndays(df):
    if df is None or len(df) == 0:
        return 0
    return len(set(str(x)[:10] for x in df["datetime"]))


def main() -> int:
    u, p = _auth()
    if not (u and p):
        print("[calib] ⚠ 无凭据 ⇒ 退出"); return 2
    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(u, p))
    try:
        SYM = "SHFE.rb2410"
        START = date(2024, 1, 2)          # rb2410 数据首日 2024-01-05 之前一点

        print("=" * 78)
        print("【A】代价模型 —— 同一合约同一 start, 变 days, 各 3 次取中位数")
        print("=" * 78)
        print(f"  合约 {SYM}  start={START}（其活跃期 2024-01-05~2024-10-15, 共 184 交易日）")
        print(f"  {'days':>5} {'中位耗时':>9} {'最小':>8} {'最大':>8} {'天(数据)':>9} {'行数':>7}  每次耗时")
        model = {}
        for days in (5, 20, 50, 100, 200):
            ts, rows, nd = [], None, None
            for _ in range(3):
                t0 = time.time()
                df = api.query_symbol_ranking(SYM, "VOLUME", days, START)
                ts.append(time.time() - t0)
                rows, nd = len(df), _ndays(df)
            med = statistics.median(ts)
            model[days] = (med, nd)
            print(f"  {days:>5} {med:>8.2f}s {min(ts):>7.2f}s {max(ts):>7.2f}s {nd:>9} {rows:>7}  "
                  + " ".join(f"{x:.2f}" for x in ts))

        print("\n  --- 每交易日边际成本（相邻档差分） ---")
        ks = sorted(model)
        for a, b in zip(ks, ks[1:]):
            dd = b - a
            dt = model[b][0] - model[a][0]
            print(f"    +{dd:>3} 天 ⇒ +{dt:>6.2f}s ⇒ {dt/dd:>6.3f} s/交易日")

        print("\n" + "=" * 78)
        print("【B】分块 vs 单次 —— 同样覆盖 rb2410 全活跃期(184 交易日)")
        print("=" * 78)
        # B1: 单次 days=200
        t0 = time.time(); df = api.query_symbol_ranking(SYM, "VOLUME", 200, START)
        t_single, r_single, n_single = time.time() - t0, len(df), _ndays(df)
        print(f"  单次 days=200                : {t_single:7.2f}s  {r_single:>6} 行  {n_single:>4} 天")

        # B2: 分块 days=20, 步进 28 日历日, 从 START 走到 2024-12-01
        t0 = time.time(); tot_rows, seen, ncalls = 0, set(), 0
        cur = START
        while cur <= date(2024, 12, 1):
            df = api.query_symbol_ranking(SYM, "VOLUME", 20, cur)
            tot_rows += len(df)
            for x in df["datetime"]:
                seen.add(str(x)[:10])
            ncalls += 1
            cur += timedelta(days=28)
        t_chunk20 = time.time() - t0
        print(f"  分块 days=20 × {ncalls:>2} 次(步进28日): {t_chunk20:7.2f}s  {tot_rows:>6} 行  {len(seen):>4} 天(去重)")

        # B3: 分块 days=5, 步进 7 日历日
        t0 = time.time(); tot_rows, seen, ncalls = 0, set(), 0
        cur = START
        while cur <= date(2024, 12, 1):
            df = api.query_symbol_ranking(SYM, "VOLUME", 5, cur)
            tot_rows += len(df)
            for x in df["datetime"]:
                seen.add(str(x)[:10])
            ncalls += 1
            cur += timedelta(days=7)
        t_chunk5 = time.time() - t0
        print(f"  分块 days= 5 × {ncalls:>2} 次(步进 7日): {t_chunk5:7.2f}s  {tot_rows:>6} 行  {len(seen):>4} 天(去重)")
        print(f"\n  ⇒ 分块(days=20) / 单次 = {t_chunk20/t_single:.2f}x ｜ 分块(days=5) / 单次 = {t_chunk5/t_single:.2f}x")
        print(f"  ⇒ 覆盖率: 单次 {n_single} 天 vs 分块 {len(seen)} 天（应为 184 附近才算没漏）")

        print("\n" + "=" * 78)
        print("【C】交易所覆盖（**有效窗口**: start = 到期前 2 个月 —— 纠正上轮的无效窗口）")
        print("=" * 78)
        cases = [
            ("CFFEX.IF2409", date(2024, 7, 1)), ("CFFEX.IC2409", date(2024, 7, 1)),
            ("CFFEX.IM2409", date(2024, 7, 1)), ("CFFEX.IH2409", date(2024, 7, 1)),
            ("CFFEX.IF2506", date(2025, 4, 1)), ("CFFEX.IM2506", date(2025, 4, 1)),
            ("INE.sc2409", date(2024, 7, 1)), ("INE.sc2501", date(2024, 11, 1)),
            ("GFEX.si2409", date(2024, 7, 1)), ("GFEX.lc2409", date(2024, 7, 1)),
            ("GFEX.si2505", date(2025, 3, 1)),
            ("DCE.i2409", date(2024, 7, 1)), ("CZCE.SR409", date(2024, 7, 1)),
        ]
        for sym, st in cases:
            try:
                t0 = time.time()
                df = api.query_symbol_ranking(sym, "VOLUME", 45, st)
                nd = _ndays(df)
                print(f"  {sym:<16} start={st} days=45 -> {len(df):>5} 行 / {nd:>3} 天 / {time.time()-t0:5.2f}s")
            except Exception as ex:
                print(f"  {sym:<16} ERR {type(ex).__name__}: {str(ex)[:55]}")
    finally:
        api.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
