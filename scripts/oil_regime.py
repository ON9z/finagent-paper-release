# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 油价机制 → 可执行风控（⚠️ 条件化杠杆 + 压力测试）。

## ⚠️ 我发现的机制（⚠️ 上一轮）
```
⭐ 油价分层单调：< $45 ⇒ t=+1.09 ｜ $45~70 ⇒ +3.85 ｜ $70~95 ⇒ +4.10 ｜ > $95 ⇒ +2.16
⭐ 逐年：2017（$50）t=−0.13 · 2022（$95）t=+3.05 · 2025（$64）t=+3.28
⇒ ⭐ **油价越高 ⇒ 层3 越强**（⚠️ 但 >$95 档 t 反而降 ⇒ ⚠️ 可能反转?）
```
## ⚠️ 本器做（⚠️ 三个检验）
| # | 检验 |
|---|---|
| **1** | ⭐ **油价作为【风控门槛】的效果**（⚠️ 低于 X 美元就停做）|
| **2** | ⭐ **> $95 档的 t 为何降**（⚠️ 样本只 118 日 ⇒ ⚠️ 还是真反转？）|
| **3** | ⭐ **压力测试**：⭐ 历史最差 20 个交易日窗口 |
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
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 油价机制 → 可执行风控")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl, clo = {}, {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
            clo[ds[i]] = c
    cds = sorted(cl)
    print("  ⭐ 品种 %d · CL 最新 $%.2f" % (len(keep), clo[cds[-1]]))
    # ⭐ 建日序列（⚠️ 带油价）
    byd = collections.defaultdict(list)
    pxoil = {}
    for s in keep:
        rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
        for i in range(1, len(rows)):
            d, o, h, l, c = rows[i][:5]
            prev = rows[i - 1]
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            cd = cand[-1]
            fr = cl[cd]
            if abs(fr) < FR_T:
                continue
            if prev[6] and rows[i][6] and abs(rows[i][6] - prev[6]) / prev[6] > 0.20:
                continue
            if prev[4] and abs(o / prev[4] - 1.0) > 0.04:
                continue
            rng = h - l
            if rng > 0 and ((o - l) / rng < 0.02 or (h - o) / rng < 0.02):
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - COST)
            pxoil[d] = clo[cd]
    days = sorted(byd)
    ser = {d: sum(byd[d]) / len(byd[d]) for d in days}
    print("  ⭐ 信号日 = %d" % len(days))
    print()
    # ══ ① 油价门槛
    print("  ── ① ⭐⭐ 油价作为【风控门槛】（⚠ 低于 X 美元就停做 · 0.25x）──")
    print("     %-14s %8s %14s %9s %12s" % ("门槛", "保留日", "日均", "t", "年化"))
    print("     " + "-" * 62)
    for thr in (0, 35, 40, 45, 50, 55, 60):
        sub = [ser[d] * 0.25 for d in days if pxoil.get(d, 0) >= thr]
        if len(sub) < 30:
            continue
        m, t, n = tstat(sub)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ ≥$%-10d %8d %+13.5f%% %+8.2f %+11.1f%% %s"
              % (thr, n, m * 100, t, m * 244 * 100, vd))
    print()
    # ══ ② >$95 档细查
    print("  ── ② ⭐ 高价档细查（⚠ 为何 >$95 的 t 反而低）──")
    for nm, lo, hi in (("$70~85", 70, 85), ("$85~95", 85, 95), ("$95~110", 95, 110),
                       (">$110", 110, 999)):
        sub = [ser[d] * 0.25 for d in days if lo <= pxoil.get(d, 0) < hi]
        if len(sub) < 20:
            print("     ⭐ %-9s 日数 %d（⚠️ 太少）" % (nm, len(sub)))
            continue
        m, t, n = tstat(sub)
        yys = sorted({d[:4] for d in days if lo <= pxoil.get(d, 0) < hi})
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-9s 日数=%-5d 日均 %+.5f%% · t=%+.2f %s （⚠️ %s）"
              % (nm, n, m * 100, t, vd, ",".join(yys)))
    print()
    # ══ ③ 压力测试
    print("  ── ③ ⭐⭐ 压力测试（⚠ 120 日滚动窗口 · 0.25x）──")
    dl = days
    wins = []
    for i in range(len(dl) - 120):
        eq = 1.0
        for k in range(120):
            eq *= (1 + ser[dl[i + k]] * 0.25)
        wins.append((dl[i], dl[i + 119], (eq - 1) * 100))
    wins.sort(key=lambda x: x[2])
    print("     ⭐ 窗口数 = %d" % len(wins))
    print("     ⭐ **最差 8 个 120 日窗口**：")
    for a, b, v in wins[:8]:
        oil = pxoil.get(a, 0)
        print("        %s ~ %s ⇒ **%+.2f%%**（⚠️ 起始油价 $%.0f）" % (a, b, v, oil))
    print()
    print("     ⭐ **最好 3 个**：")
    for a, b, v in wins[-3:]:
        print("        %s ~ %s ⇒ **%+.2f%%**（⚠️ 起始油价 $%.0f）" % (a, b, v, pxoil.get(a, 0)))
    print()
    # ══ ④ 最差单日
    print("  ── ④ ⭐ 最差 10 个单日（⚠ 0.25x）──")
    worst = sorted(days, key=lambda d: ser[d])[:10]
    for d in worst:
        print("     ⭐ %s ⇒ %+.4f%%（油价 $%.0f）" % (d, ser[d] * 0.25 * 100, pxoil.get(d, 0)))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    sub = [ser[d] * 0.25 for d in days if pxoil.get(d, 0) >= 45]
    m, t, n = tstat(sub)
    print("     ⭐ 建议门槛：⭐ **油价 ≥ $45** ⇒ 日均 %+.5f%% · t=**%+.2f** · 日数 %d/%d"
          % (m * 100, t, n, len(days)))
    print("     ⭐ 当前油价 $%.0f ⇒ ⭐ **%s**"
          % (clo[cds[-1]], "✅ 在门槛上方" if clo[cds[-1]] >= 45 else "⚠️ 低于门槛"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **油价门槛是我【样本内】选的**（⚠️ 需 OOS 验证）")
    print("     ② ⚠ **未含融断/极端行情**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
