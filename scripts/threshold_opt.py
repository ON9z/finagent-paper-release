# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 阈值优化（⚠️ 我用 1% 但没测过最优）。

## ⚠️ 为什么（⚠️ 自查：这是我的"未测口径"）
```
⚠️ 我固定用 |CL ret| ≥ **1%** 作为触发阈值 ⇒ ⚠️ **但我从未测过其他阈值**
⇒ ⚠️ 而且【阈值 × 成本】有 trade-off：
   ⭐ 高阈值 ⇒ 信号更强但日子少（⚠️ 影响门槛）
   ⭐ 低阈值 ⇒ 日子多但每日 edge 小
⇒ ⭐ **本器扫 0%~2.5%** ✓
```
## ⚠️ 同时测
| # | 内容 |
|---|---|
| **1** | ⭐ 阈值扫描（⚠️ 日均 · t · 年化 · IR）|
| **2** | ⭐ **效应/成本比**（⚠️ 关键判据）|
| **3** | ⭐ **信号日数**（⚠️ 对门槛的影响）|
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
VJ = ROOT / "logs" / "fuyao_varieties.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
CORE = ["sc", "lu", "fu", "bu"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 阈值优化（核心能源）")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    px = {}
    for s in CORE:
        px[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
    rb = [r[0] for r in mc.execute(
        "SELECT trade_date FROM futures_daily WHERE symbol='rb' ORDER BY trade_date")]
    mc.close()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)

    def cost_of(s, p):
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 预计算（⚠️ 记录 |CL ret| 供阈值筛选）
    ALL = []
    for s in CORE:
        rows = sorted(px[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = px[s][d]
            if not o or not c:
                continue
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            cd = cand[-1]
            fr = cl[cd]
            po, pc = px[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            ALL.append((d, s, abs(fr), (1.0 if fr > 0 else -1.0) * seg, cost_of(s, c)))
    print("  ⭐ 全部观测（⚠ 无阈值）= %d" % len(ALL))
    print()
    print("  ── ⭐⭐ 阈值扫描 ──")
    print("     %-8s %8s %10s %14s %9s %12s %11s %12s %10s"
          % ("阈值", "笔数", "信号日", "日均", "t", "年化", "IR", "效应/成本", "毛效应"))
    print("     " + "-" * 108)
    best = None
    for thr in (0.0, 0.0025, 0.005, 0.0075, 0.01, 0.0125, 0.015, 0.02, 0.025):
        sub = [x for x in ALL if x[2] >= thr]
        if len(sub) < 100:
            continue
        byd = collections.defaultdict(list)
        for d, s, a, y, c in sub:
            byd[d].append(y - c)
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        m, t, n = tstat(ser)
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (len(ser) - 1)) if len(ser) > 1 else 0
        ir = (m / sd * math.sqrt(244)) if sd else 0
        g = sum(x[3] for x in sub) / len(sub)
        c_avg = sum(x[4] for x in sub) / len(sub)
        ratio = g / c_avg if c_avg else 0
        nsig = len(ser)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        star = ""
        if best is None or abs(t) > best[1]:
            best = (thr, abs(t), m * 0.25 * 244)
            star = " ⭐**最优 t**"
        print("     ⭐ %-5.2f%% %8d %10d %+13.5f%% %+8.2f %+11.1f%% %+10.2f %11.1f %+11.5f%%%s"
              % (thr * 100, n, nsig, m * 0.25 * 100, t, m * 0.25 * 244 * 100, ir,
                 ratio, g * 100, star))
    print()
    print("  ── ⭐ 关键对照（⚠ 阈值 0 vs 1%）──")
    for thr in (0.0, 0.01):
        sub = [x for x in ALL if x[2] >= thr]
        byd = collections.defaultdict(list)
        for d, s, a, y, c in sub:
            byd[d].append(y - c)
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        m, t, n = tstat(ser)
        g = sum(x[3] for x in sub) / len(sub)
        c_avg = sum(x[4] for x in sub) / len(sub)
        print("     ⭐ 阈值 %-5.2f%%：日均 %+.5f%% · t=%+.2f · 年化 %+.1f%% · ⭐ **信号日 %d/%d（%.0f%%）** · 效应/成本 %.1f"
              % (thr * 100, m * 0.25 * 100, t, m * 0.25 * 244 * 100, len(ser), len(rb),
                 100.0 * len(ser) / len(rb), g / c_avg))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 阈值 0 ⇒ ⭐ **每天都做** ⇒ ⭐ **自动满足月度门槛**（⚠️ 但信号弱）")
    print("     ⭐ 阈值 1% ⇒ ⭐ **59%% 的日子** ⇒ ⚠️ 剩下靠层1")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **阈值 0 时信号只有符号**（⚠️ 无强度信息）")
    print("     ② ⚠ **未含滑点**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
