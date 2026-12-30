# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 整数手友好组合（⚠️ 去掉 `sc` 的 3 品种方案）。

## ⚠️ 问题（⚠️ LLM 问 5）
```
⚠️ `sc` 一手名义 **711,000** ⇒ ⚠️ 0.25x 目标每品种 312,500 ⇒ ⚠️ **1 手 = 目标 2.3 倍**
⇒ ⚠️ 实际杠杆从 0.25x 漂到 **0.319x**（+28%）
⇒ ⭐ **测：去掉 `sc`（只 lu/fu/bu）能否精确到 0.25x 且不损收益** ✓
```
## ⚠️ 三个方案
| # | 组合 | ⭐ 特点 |
|---|---|---|
| **A** | `sc`+`lu`+`fu`+`bu`（⭐ 现用）| ⚠️ 杠杆漂 +28% |
| **B** | ⭐ **`lu`+`fu`+`bu`**（⚠️ 去 sc）| ⭐ 可精确 0.25x |
| **C** | ⭐ **只 `lu`+`fu`**（⚠️ 最简）| ⭐ 最小足迹 |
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
FR_T = 0.01
NAV = 5_000_000


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 整数手友好组合（⚠ 去掉 sc）")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1,
                        x.get("margin_rate") or 0.09)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    px, lastp = {}, {}
    for s in ("sc", "lu", "fu", "bu", "pg", "eb", "l", "pp"):
        px[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        r = list(mc.execute(
            "SELECT close FROM futures_daily WHERE symbol=? ORDER BY trade_date DESC LIMIT 1", (s,)))
        lastp[s] = r[0][0] if r and r[0][0] else 0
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
        fee = spec.get(s, (None, 10, 1, 0.09))[0]
        tick = spec.get(s, (None, 10, 1, 0.09))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    def run(univ, lev=0.25):
        byd = collections.defaultdict(list)
        per = []
        for s in univ:
            rows = sorted(px[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, c = px[s][d]
                if not o or not c:
                    continue
                cand = [x for x in cds if x < d]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                po, pc = px[s][rows[i - 1]]
                if pc and abs(o / pc - 1.0) > 0.04:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                y = (1.0 if fr > 0 else -1.0) * seg - cost_of(s, c)
                byd[d].append(y)
                per.append((d, s, y))
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        m, t, n = tstat(ser)
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (len(ser) - 1)) if len(ser) > 1 else 0
        ir = (m / sd * math.sqrt(244)) if sd else 0
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in ser:
            eq *= (1 + x * lev)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        return m, t, n, ir, mdd, per

    # ══ ① 三方案对照
    print("  ── ① ⭐ 三方案（⚠ 0.25x · 逐品种真实成本）──")
    print("     %-26s %6s %8s %14s %9s %12s %10s %10s"
          % ("组合", "品种", "日数", "日均", "t", "年化", "IR", "回撤"))
    print("     " + "-" * 90)
    for nm, u in (("⭐ A sc+lu+fu+bu", ["sc", "lu", "fu", "bu"]),
                  ("⭐ B lu+fu+bu（⚠️ 去 sc）", ["lu", "fu", "bu"]),
                  ("⭐ C lu+fu", ["lu", "fu"]),
                  ("⭐ D lu+bu", ["lu", "bu"]),
                  ("⭐ E lu+fu+bu+pg", ["lu", "fu", "bu", "pg"]),
                  ("⭐ F lu+fu+bu+eb+l", ["lu", "fu", "bu", "eb", "l"])):
        m, t, n, ir, mdd, per = run(u)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-26s %6d %8d %+13.5f%% %+8.2f %+11.1f%% %+9.2f %+9.2f%% %s"
              % (nm, len(u), n, m * 0.25 * 100, t, m * 0.25 * 244 * 100, ir, mdd * 100, vd))
    print()
    # ══ ② 手数设计（⚠️ 每方案在 0.25x 下的手数）
    print("  ── ② ⭐ 手数设计（⚠ 0.25x ⇒ 目标名义 %.0f）──" % (NAV * 0.25))
    tgt = NAV * 0.25
    for nm, u in (("⭐ B lu+fu+bu", ["lu", "fu", "bu"]),
                  ("⭐ C lu+fu", ["lu", "fu"]),
                  ("⭐ E lu+fu+bu+pg", ["lu", "fu", "bu", "pg"])):
        per_v = tgt / len(u)
        print("     ⭐ %s：每品种目标名义 %.0f" % (nm, per_v))
        tot_n = tot_m = 0.0
        for s in u:
            mr, mult, tick, mrate = spec.get(s, (None, 10, 1, 0.09))
            nt = lastp[s] * mult
            lots = max(1, round(per_v / nt))
            nn, mm = nt * lots, nt * lots * mrate
            tot_n += nn
            tot_m += mm
            print("        ⭐ %-5s 一手名义 %-9.0f ⇒ **%d 手**（名义 %.0f）" % (s, nt, lots, nn))
        print("        ⭐ 合计名义 **%.0f（%.3fx）** · 保证金 **%.0f（%.2f%% NAV）**"
              % (tot_n, tot_n / NAV, tot_m, tot_m / NAV * 100))
    print()
    # ══ ③ 逐年（⚠️ 方案 B）
    print("  ── ③ ⭐ 逐年（⚠ 方案 B lu+fu+bu）──")
    m, t, n, ir, mdd, per = run(["lu", "fu", "bu"])
    byy = collections.defaultdict(list)
    for d, s, y in per:
        byy[d[:4]].append(y)
    posy = 0
    for y in sorted(byy):
        m2, t2, n2 = tstat(byy[y])
        if m2 > 0:
            posy += 1
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "")
        print("     ⭐ %s n=%-5d 每笔 %+.4f%% · t=%+.2f %s" % (y, n2, m2 * 100, t2, vd))
    print("     ⭐ 逐年正：**%d / %d**" % (posy, len(byy)))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【B（去 sc）】的 t/IR 与 A 接近 ⇒ ⭐ **采纳 B**（⚠️ 整数手友好）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **手数用四舍五入**（⚠️ 实际要取整）")
    print("     ② ⚠ **未含冲击成本**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
