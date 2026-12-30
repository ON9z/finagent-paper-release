# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 用【1 分钟线】回答层 3 的生死问题：⭐ 09:00 进还能吃到多少？

## 为什么（⚠️ 这是决定性的）
| 事实 | 值 |
|---|---|
| 层 3 回测（⚠️ 假设 21:00 进）| **+0.2526% · t=+31.39** |
| ⚠️ 但 21:00 时 CL 当日未收盘 | ⛔ **不可执行** |
| ⭐ 实盘最早可执行 = **D 09:00** | ⚠️ **能吃到多少？** |
⇒ ⭐⭐ **FinAgent 的 `minute_bars.db`（35 品种 · 2016→2026）能【精确回答】** ✓

## ⚠ 本器测什么（⚠ 用真实分钟价）
| 版本 | 进场 | 出场 | ⚠️ 可执行性 |
|---|---|---|---|
| **A** | D−1 **21:00** | D **15:00** | ⛔ **不可执行**（⚠️ 基准）|
| **B** | D **09:00** | D **15:00** | ⭐ **可执行**（⚠️ 需 09:00 开盘价成交）|
| **C** | D **09:01** | D **15:00** | ⭐ **更保守** |
| **D** | D **10:00** | D **14:59** | ⚠️ 很保守 |
⇒ ⭐ **判据：⭐ 若 B/C 仍显著 ⇒ 层 3 可用** ✓
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
FVARS = ["sc", "lu", "fu", "bu", "TA", "PF", "p", "y", "eb", "pg", "OI", "ni",
         "cu", "bc", "ru", "ag", "b", "zn", "CF", "eg", "CY", "al", "RI", "m"]


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2016-01-01")
    a = ap.parse_args()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    conn = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    avail = {r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM futures_minute")}
    print("⭐⭐⭐⭐⭐ 用 1 分钟线回答层 3 的生死问题")
    print("═" * 104)
    print("  ⭐ minute_bars.db 可用品种 %d 个 · 名单交集 %d 个"
          % (len(avail), len([v for v in FVARS if v in avail])))
    print()
    print("  ⭐ 测 4 个进/出场版本（⚠ 用【真实分钟价】）")
    print("     %-26s %8s %12s %9s %10s" % ("版本", "n", "净收益", "t", "胜率"))
    print("     " + "-" * 70)
    # ⭐ 对每个版本收集
    vers = {
        "A 21:00→15:00（⚠️ 不可执行）": ("21:00:00", "-1d", "15:00:00", "0d"),
        "B 09:00→15:00（⭐ 可执行）": ("09:00:00", "0d", "15:00:00", "0d"),
        "C 09:01→15:00（⭐ 保守）": ("09:01:00", "0d", "15:00:00", "0d"),
        "D 10:00→14:59（⚠️ 很保守）": ("10:00:00", "0d", "14:59:00", "0d"),
    }
    results = {k: [] for k in vers}
    for v in FVARS:
        if v not in avail:
            continue
        rows = list(conn.execute(
            "SELECT ts, open, close FROM futures_minute WHERE symbol=? "
            "AND ts >= ? ORDER BY ts", (v, a.start)))
        if len(rows) < 1000:
            continue
        # ⭐ 索引：⭐ ts → (open, close)
        m = {}
        for ts, o, c in rows:
            m[ts] = (o, c)
        # ⭐ 交易日清单（⚠ 用 15:00 收盘日）
        days = sorted({ts[:10] for ts, _, _ in rows})
        for ver, (t_in, din, t_out, dout) in vers.items():
            for D in days:
                ind = D if din == "0d" else (dt.date.fromisoformat(D) - dt.timedelta(days=1)).isoformat()
                # ⭐ 外盘：⭐ 用日历日 ≤ D−1 的最近 CL 日（⚠ L1 对齐）
                cand = [x for x in cds if x <= (dt.date.fromisoformat(D) - dt.timedelta(days=1)).isoformat()]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < 0.01:
                    continue
                kin = ind + " " + t_in
                kout = D + " " + t_out
                if kin not in m or kout not in m:
                    continue
                pin = m[kin][0]        # ⭐ 进场用 open
                pout = m[kout][1]      # ⭐ 出场用 close
                if not pin or not pout:
                    continue
                seg = pout / pin - 1.0
                if abs(seg) > 0.15:
                    continue
                side = 1.0 if fr > 0 else -1.0
                results[ver].append((D, v, side * seg - COST))
    for ver in vers:
        ys = [x[2] for x in results[ver]]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-26s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (ver, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ 分段（⚠ 对可执行版本）
    print("  ── ⭐ 可执行版本的分段（⚠ B 与 C）──")
    for ver in ("B 09:00→15:00（⭐ 可执行）", "C 09:01→15:00（⭐ 保守）"):
        print("     ⭐ %s：" % ver)
        for lab, lo, hi in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                            ("⭐ 2024~2026", "2024", "2026")):
            sub = [x[2] for x in results[ver] if lo <= x[0][:4] <= hi]
            m2, t2, n2 = st(sub)
            print("         ⭐ %-12s n=%-5d 净 %+.4f%% · t **%+.2f**" % (lab, n2, m2 * 100, t2))
    print()
    # ⭐ 逐品种（⚠ B 版）
    print("  ── ⭐ 逐品种（⚠ B 版 · 09:00→15:00）──")
    byv = collections.defaultdict(list)
    for D, v, y in results["B 09:00→15:00（⭐ 可执行）"]:
        byv[v].append(y)
    rws = [(v, *st(x)) for v, x in byv.items() if len(x) >= 200]
    rws.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m2, _, _ in rws if m2 > 0)
    print("     ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）** · |t|>2.5 的 %d 个"
          % (len(rws), pos, 100.0 * pos / len(rws) if rws else 0,
             sum(1 for r in rws if abs(r[2]) > 2.5)))
    print("     ⭐ 最好 6 个：%s" % " ".join("%s:%+.3f%%(t=%+.1f)" % r[:3] for r in rws[:6]))
    print("     ⛔ 最差 4 个：%s" % " ".join("%s:%+.3f%%(t=%+.1f)" % r[:3] for r in rws[-4:]))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    mb, tb, nb = st([x[2] for x in results["B 09:00→15:00（⭐ 可执行）"]])
    print("     ⭐ 版本 A（⚠️ 不可执行）：%s" % ("%.4f%% t=%+.2f" % (
        st([x[2] for x in results["A 21:00→15:00（⚠️ 不可执行）"]])[0] * 100,
        st([x[2] for x in results["A 21:00→15:00（⚠️ 不可执行）"]])[1])))
    print("     ⭐ 版本 B（⭐ 可执行）：**%+.4f%% · t=%+.2f**" % (mb * 100, tb))
    if abs(tb) > 2.5:
        print("     ⭐⭐ **B 仍显著 ⇒ ⭐ 层 3 【可执行】✓**")
    else:
        print("     ⛔ **B 不显著 ⇒ ⛔ 层 3 【不可执行】⇒ 必须修正结论**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **分钟库最新只到 2026-09-24**（⚠️ 有 3 天缺口）")
    print("     ② ⚠ **KQ.m@ 是主连（未复权）** ⇒ ⚠️ 换月日有噪声")
    print("     ③ ⛔ 本器不下单")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
