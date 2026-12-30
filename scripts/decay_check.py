# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 的【近期衰减检验】（⚠️ 用刚同步的新鲜日线）。

## ⚠️ 为什么（⚠️ 关键问题）
```
⭐ 我的回测跨 2016~2026 ⇒ ⚠️ 但**本地库只到 2026-09-30**（⚠️ 最新 6 天缺失）
⇒ ⚠️ **最近期表现未知** ⇒ ⭐ 而"edge 是否衰减"决定实盘信心 ✓
⇒ ⭐ 用 `fresh_daily_cache.json`（⚠️ 新浪主连 · 到 2026-10-08）+ 本地库
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ **滚动窗口**（20/60/120 日）的层3 表现 |
| **2** | ⭐ **最近 30 / 60 / 250 日**的 t |
| **3** | ⭐ 衰减趋势（⚠️ 若近期 t 掉 ⇒ ⚠️ 危险）|
"""
from __future__ import annotations

import collections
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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FRESH = ROOT / "logs" / "fresh_daily_cache.json"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
E = ["lu", "fu"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 近期衰减检验")
    print("═" * 110)
    fresh = json.loads(FRESH.read_text(encoding="utf-8")) if FRESH.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    # ⭐ 合并：⭐ 本地库 + 新鲜
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in E:
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[3])   # ⚠️ open, close
        PX[s] = d
    mc.close()
    for s in E:
        dd = sorted(PX[s])
        print("  ⭐ %-4s 共 %d 日 · 最新 **%s**" % (s, len(dd), dd[-1]))
    print()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 建日序列
    byd = collections.defaultdict(list)
    for s in E:
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = PX[s][d]
            if not o or not c:
                continue
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, c))
    days = sorted(byd)
    ser = [sum(byd[d]) / len(byd[d]) for d in days]
    print("  ⭐ 信号日 = %d（%s ~ %s）" % (len(days), days[0], days[-1]))
    print()
    m, t, n = tstat(ser)
    print("  ── ⭐ 全样本 ──")
    print("     ⭐ n=%d · 日均 %+.5f%% · t=**%+.2f** · 年化(0.25x) %+.1f%%"
          % (n, m * 100, t, m * 0.25 * 244 * 100))
    print()
    # ⭐ 滚动窗口
    print("  ── ⭐⭐ 滚动窗口（⚠ 最近 N 日的表现）──")
    print("     %-12s %8s %14s %9s %12s" % ("窗口", "日数", "日均", "t", "年化"))
    print("     " + "-" * 60)
    for w in (30, 60, 120, 250, 500):
        sub = ser[-w:]
        if len(sub) < 10:
            continue
        m2, t2, n2 = tstat(sub)
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "⛔")
        print("     ⭐ 最近 %-6d %8d %+13.5f%% %+8.2f %+11.1f%% %s"
              % (w, n2, m2 * 0.25 * 100, t2, m2 * 0.25 * 244 * 100, vd))
    print()
    # ⭐ 逐年（⚠ 含 2026）
    print("  ── ⭐ 逐年（⚠ 含 2026 最新）──")
    byy = collections.defaultdict(list)
    for d in days:
        byy[d[:4]].append(d)
    for y in sorted(byy):
        sub = [ser[days.index(d)] for d in byy[y]]
        m2, t2, n2 = tstat(sub)
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "")
        print("     ⭐ %s n=%-5d 日均 %+.5f%% · t=%+.2f %s"
              % (y, n2, m2 * 0.25 * 100, t2, vd))
    print()
    # ⭐ 最近 20 日明细
    print("  ── ⭐ 最近 20 个信号日明细 ──")
    for d in days[-20:]:
        print("     ⭐ %s ⇒ %+.4f%%（0.25x）" % (d, sum(byd[d]) / len(byd[d]) * 0.25 * 100))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【最近 30/60 日的 t 仍 > 2.5】⇒ ⭐ **edge 未衰减**")
    print("     ⛔ 若掉到 0 附近 ⇒ ⛔ **edge 已消失 ⇒ 必须停做**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新鲜数据是新浪主连**（⚠️ 与本地库口径可能不同）")
    print("     ② ⚠ **最近 6 日只 2 个品种**（⚠️ 样本小）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
