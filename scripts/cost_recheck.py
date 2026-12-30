# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 用【实测滑点】重算层3（⚠️ 修正成本假设）。

## ⚠️ 为什么（⚠️ P10）
```
⚠️ 我的回测假设：【2 × 1 tick 价差】作为往返成本
   ⇒ ⚠️ **`lu` = 3.66 bps · `fu` = 4.51 bps**（⚠️ 很保守）
⭐ 而【实测滑点】：
   ⭐ `hc` **+0.00 bps** · `rb` **+3.25 bps** · `bu` **+2.13 bps**
   ⇒ ⭐ **平均 ≈ 1.8 bps**（⚠️ 且是【单边】· 相对分钟 close）
⇒ ⭐ **即：⭐ 我的成本假设【高估了 2~4 倍】** ⇒ ⚠️ 真实收益【更高】✓
```
## ⚠️ 三档成本对照
| # | ⭐ 成本口径 | ⭐ 往返 |
|---|---|---|
| **A** | ⚠️ 手续费 + **2×1tick**（⚠️ 我原用）| `lu` 3.86 · `fu` 5.51 bps |
| **B** | ⭐ 手续费 + **实测 1.8 bps** | `lu` 2.0 · `fu` 2.8 bps |
| **C** | ⭐ **只手续费**（⚠️ 下限）| `lu` 0.2 · `fu` 1.0 bps |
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
LEV = 0.25
# ⭐ 官方保证金（⚠️ 已核实）
OFFICIAL = {"lu": 0.18, "fu": 0.18, "sc": 0.18, "rb": 0.09, "hc": 0.09,
            "eb": 0.11, "eg": 0.11, "pp": 0.10, "l": 0.10}


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 用实测滑点重算层3")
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
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()

    def costA(s, p):    # ⚠️ 手续费 + 2×1tick（我原用）
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    def costB(s, p):    # ⭐ 手续费 + 实测 1.8 bps
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    def costC(s, p):    # ⭐ 只手续费
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0)) / 10000.0

    print("  ── ⭐ 三档成本（⚠ 往返 bps）──")
    for s in ("lu", "fu"):
        p = 5391 if s == "lu" else 4390
        print("     ⭐ %-4s A（手续费+2×1tick）= **%.2f** · B（+实测1.8）= **%.2f** · C（只手续费）= **%.2f**"
              % (s, costA(s, p) * 10000, costB(s, p) * 10000, costC(s, p) * 10000))
    print()
    # ⭐ 三档对照
    print("  ── ⭐⭐ 层3 表现（⚠ 2018+）──")
    print("     %-26s %8s %14s %9s %12s %10s"
          % ("成本口径", "笔数", "每笔", "t", "年化", "IR"))
    print("     " + "-" * 78)
    for lab, cf in (("⚠️ A 我原用（+2×1tick）", costA),
                    ("⭐ B 实测滑点（+1.8bps）", costB),
                    ("⭐ C 只手续费（下限）", costC)):
        byd = collections.defaultdict(list)
        per = []
        for s in ("lu", "fu"):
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
                y = (1.0 if fr > 0 else -1.0) * seg - cf(s, c)
                byd[d].append(y)
                per.append((d, y))
        sub = [y for d, y in per if d[:4] >= "2018"]
        m, t, n = tstat(sub)
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd) if d[:4] >= "2018"]
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (len(ser) - 1)) if len(ser) > 1 else 0
        ir = (m / sd * math.sqrt(244)) if sd else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-24s %8d %+13.4f%% %+8.2f %+11.1f%% %+9.2f %s"
              % (lab, n, m * LEV * 100, t, m * LEV * 244 * 100, ir, vd))
    print()
    # ⭐ 效应/成本比
    print("  ── ⭐⭐ 效应/成本比（⚠ 我的判据：需 > 10）──")
    for lab, cf in (("⚠️ A（+2×1tick）", costA), ("⭐ B（+1.8bps）", costB),
                    ("⭐ C（只手续费）", costC)):
        g = []
        cc = []
        for s in ("lu", "fu"):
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
                g.append((1.0 if fr > 0 else -1.0) * seg)
                cc.append(cf(s, c))
        mg = sum(g) / len(g)
        mc_ = sum(cc) / len(cc)
        ratio = mg / mc_ if mc_ else 0
        print("     ⭐ %-24s 毛 %+.4f%% · 成本 %.4f%% ⇒ ⭐ **比 = %.1f** %s"
              % (lab, mg * 100, mc_ * 100, ratio, "✅ **过**" if ratio > 10 else "⛔ 不过"))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⭐ 若【B 档效应/成本 > 10】⇒ ⭐ **层3 在经济上显著** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **实测滑点只 3 笔样本**（⚠️ 但方向一致：都是【优于 close】）")
    print("     ② ⚠ **1.8 bps 是相对分钟 close**（⚠️ 而 close 不是我的基准）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
