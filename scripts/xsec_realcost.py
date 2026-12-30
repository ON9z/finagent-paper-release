# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 横截面因子的【真实成本】重算（⚠️ 用已确证的费率表）。

## ⚠️ 为什么（⚠️ 它每日换仓 ⇒ 成本极敏感）
```
⭐ 横截面因子：⭐ **每日换仓**（⚠️ 平昨日 + 开今日）
⇒ ⚠️ **每日 2 次往返**？⚠️ 不 —— 每日 1 次换手（平+开 = 1 个往返）
⭐ 而毛收益 = **+0.0486%**（⚠️ 我此前测的）
⇒ ⚠️ **若往返成本 > 4.86 bps ⇒ ⭐ 净收益为负** ✓
```
## ⚠️ 本器做
| # | 成本档 | ⭐ 说明 |
|---|---|---|
| **C0** | **0 bps** | ⭐ 毛 |
| **C1** | ⭐ **2.0 bps** | ⭐ **只手续费（rb 级 · 已确证）** |
| **C2** | ⭐ **3.6 bps** | ⭐ 手续费 + 半价差（⚠️ 实测口径）|
| **C3** | ⭐ **5.0 bps** | ⚠️ 保守 |
| **C4** | ⭐ **8.0 bps** | ⚠️ 很保守（低流动品种）|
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
VJ = ROOT / "logs" / "fuyao_varieties.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 横截面因子真实成本重算")
    print("═" * 104)
    # ⭐ 逐品种【往返手续费】（⚠️ 已确证 fee_rate 单位 = 万分之一）
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol, lastp = {}, {}, {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
        r = list(mc.execute(
            "SELECT close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)))
        v = [x[1] for x in r if x[1]]
        vol[s] = sum(v) / len(v) if v else 0.0
        lastp[s] = r[0][0] if r else 0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    # ⭐ 逐品种往返成本（⚠️ 手续费 ×2 + 半价差 ×2 · 半价差用 1 tick 代理）
    cost = {}
    for s in keep:
        fee = spec.get(s, (None,))[0]
        tick = spec.get(s, (0, 0, 1))[2]
        p = lastp.get(s) or 1
        fee_bps = 2 * (fee if fee else 1.0)          # ⚠️ 往返手续费
        tick_bps = 2 * (tick / p * 10000)             # ⚠️ 往返价差上界
        cost[s] = (fee_bps + tick_bps) / 10000.0
    top = sorted(keep, key=lambda s: cost[s])[:8]
    print("  ── ⭐ 最便宜的 8 个品种（⚠ 往返成本）──")
    for s in top:
        fee = spec.get(s, (None,))[0]
        print("     ⭐ %-5s fee_rate=%-5s ⇒ ⭐ **往返 %.2f bps**"
              % (s, fee, cost[s] * 10000))
    print()
    worst = sorted(keep, key=lambda s: -cost[s])[:5]
    print("  ⚠️ 最贵的 5 个：%s" % " ".join(
        "%s(%.1fbps)" % (s, cost[s] * 10000) for s in worst))
    print()
    # ⭐ 建面板
    days = sorted({d for s in keep for d in px[s]})
    panels = []
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        row = []
        for s in keep:
            a, b = px[s].get(d0), px[s].get(d1)
            if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                continue
            s0 = a[1] / a[0] - 1.0
            s1 = b[1] / b[0] - 1.0
            if abs(s0) > 0.20 or abs(s1) > 0.20:
                continue
            row.append((s, s0, s1))
        if len(row) < 8:
            continue
        avg = sum(x[1] for x in row) / len(row)
        panels.append((d1, [(s, s0 - avg, s1) for s, s0, s1 in row]))
    print("  ⭐ 有效交易日 = %d" % len(panels))
    print()
    # ⭐ 用【逐品种真实成本】重算
    print("  ── ⭐⭐ 用【逐品种真实成本】重算（⚠ 逆方向 · K=3/5/20）──")
    print("     ⭐ 成本 = 手续费×2 + tick×2 的 bps（⚠ 逐品种不同）")
    print()
    print("     %-8s %-14s %8s %14s %9s %10s"
          % ("K", "阈值", "笔数", "每笔净", "t", "胜率"))
    print("     " + "-" * 68)
    for K in (3, 5, 20):
        for thr in (0.0, 0.015, 0.02):
            per = []
            for d, row in panels:
                rk = sorted(row, key=lambda x: -abs(x[1]))[:K]
                for s, r, s1 in rk:
                    if abs(r) < thr:
                        continue
                    per.append((-1.0 if r > 0 else 1.0) * s1 - cost.get(s, 0.0004))
            if len(per) < 100:
                continue
            m, t, n = tstat(per)
            win = sum(1 for y in per if y > 0) / n
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("     K=%-6d %-14s %8d %+13.4f%% %+8.2f %9.1f%% %s"
                  % (K, "≥%.1f%%" % (thr * 100), n, m * 100, t, win * 100, vd))
    print()
    # ⭐ 毛 vs 净对照
    print("  ── ⭐⭐⭐ 毛/净对照（⚠ K=5 · 阈值 1.5%）──")
    for nm, c in (("⭐ C0 毛（0 bps）", 0.0),
                  ("⭐ C1 只手续费（2 bps）", 0.0002),
                  ("⭐ C2 手续费+价差（3.6 bps）", 0.00036),
                  ("⚠️ C3 保守（5 bps）", 0.0005),
                  ("⚠️ C4 很保守（8 bps）", 0.0008)):
        per = []
        for d, row in panels:
            rk = sorted(row, key=lambda x: -abs(x[1]))[:5]
            for s, r, s1 in rk:
                if abs(r) < 0.015:
                    continue
                per.append((-1.0 if r > 0 else 1.0) * s1 - c)
        m, t, n = tstat(per)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-30s 每笔 %+.4f%% · t=**%+.2f** %s" % (nm, m * 100, t, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    per = []
    for d, row in panels:
        rk = sorted(row, key=lambda x: -abs(x[1]))[:5]
        for s, r, s1 in rk:
            if abs(r) < 0.015:
                continue
            per.append((-1.0 if r > 0 else 1.0) * s1 - cost.get(s, 0.0004))
    m, t, n = tstat(per)
    print("     ⭐ 用真实逐品种成本：每笔 **%+.4f%%** · t=**%+.2f**" % (m * 100, t))
    print("     ⭐ 若每笔 ≤ 0 ⇒ ⛔ **横截面因子【不可执行】**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **半价差用 1 tick 代理**（⚠️ 低流动性品种会更大）")
    print("     ② ⚠ **每日换仓 ⇒ 成本乘数高**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
