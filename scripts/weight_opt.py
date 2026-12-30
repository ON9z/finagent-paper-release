# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 权重优化（⚠️ 我从未优化过 · 一直用等权）。

## ⚠️ 为什么（⚠️ 自查 · 未优化项）
```
⚠️ `lu`+`fu` 我【一直用等权】（⚠️ 各 50%）⇒ ⚠️ **但从未测过其他权重**
⇒ ⭐ 而且：⭐ `lu` 单独 t=+16.01 · `fu` 单独 t=+13.02 ⇒ ⭐ **`lu` 更强**
⇒ ⚠️ 那么【超配 lu】是否更好？⇒ ⭐ **本器穷尽扫描** ✓
```
## ⚠️ 候选权重
| # | ⭐ 权重 |
|---|---|
| **1** | ⭐ 等权 50/50（现用）|
| **2** | ⭐ 逆波动率加权 |
| **3** | ⭐ `lu` 70 / `fu` 30 |
| **4** | ⭐ `lu` 100（只 `lu`）|
| **5** | ⭐ `fu` 100（只 `fu`）|
| **6** | ⭐ 按 t 加权 |
| **7** | ⭐ 最小方差（⚠️ ρ=0.798）|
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
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 权重优化（⚠ 从未优化过）")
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
    for s in E:
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 每品种每日
    D = collections.defaultdict(dict)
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
            D[d][s] = (1.0 if fr > 0 else -1.0) * seg - cost_of(s, c)
    days = [d for d in sorted(D) if d[:4] >= "2018" and len(D[d]) == 2]
    print("  ⭐ 2018+ 且两品种齐全的日数 = %d" % len(days))
    a = [D[d]["lu"] for d in days]
    b = [D[d]["fu"] for d in days]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    cov = sum((a[i] - ma) * (b[i] - mb) for i in range(len(a))) / (len(a) - 1)
    print("     ⭐ lu 日均 %+.5f%% · σ=%.5f" % (ma * 100, math.sqrt(va)))
    print("     ⭐ fu 日均 %+.5f%% · σ=%.5f" % (mb * 100, math.sqrt(vb)))
    print("     ⭐ 相关 %.3f" % (cov / math.sqrt(va * vb)))
    print()
    # ⭐ 权重候选
    import itertools
    cands = [
        ("⭐ 等权 50/50（现用）", 0.5, 0.5),
        ("⭐ 逆波动率", None, None),
        ("⭐ lu 70 / fu 30", 0.7, 0.3),
        ("⭐ lu 60 / fu 40", 0.6, 0.4),
        ("⭐ lu 80 / fu 20", 0.8, 0.2),
        ("⭐ 只 lu（100/0）", 1.0, 0.0),
        ("⭐ 只 fu（0/100）", 0.0, 1.0),
        ("⭐ 最小方差", None, None),
    ]
    print("  ── ⭐⭐ 权重对照（⚠ 2018+ · 0.25x · 逐品种成本）──")
    print("     %-24s %14s %9s %12s %10s %10s"
          % ("权重", "日均", "t", "年化", "IR", "最大回撤"))
    print("     " + "-" * 86)
    for lab, wl, wf in cands:
        if wl is None and "逆波动" in lab:
            sl, sf = math.sqrt(va), math.sqrt(vb)
            tot = 1 / sl + 1 / sf
            wl, wf = (1 / sl) / tot, (1 / sf) / tot
        elif wl is None:
            # ⭐ 最小方差（⚠ ρ 已知）
            r = cov / math.sqrt(va * vb)
            wl = (vb - cov) / (va + vb - 2 * cov)
            wf = 1 - wl
        ser = [D[d]["lu"] * wl + D[d]["fu"] * wf for d in days]
        m, t, n = tstat(ser)
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (n - 1))
        ir = m / sd * math.sqrt(244) if sd else 0
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in ser:
            eq *= (1 + x * LEV)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-22s %+13.5f%% %+8.2f %+11.1f%% %+9.2f %+9.2f%% %s"
              % ("%s [%.0f/%.0f]" % (lab[:14], wl * 100, wf * 100), m * LEV * 100,
                 t, m * LEV * 244 * 100, ir, mdd * 100, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【等权】接近最优 ⇒ ⭐ **保持等权**（⚠️ 更稳健 · 更少参数）")
    print("     ⭐ 若【只 lu】明显更优 ⇒ ⚠️ **考虑集中**（⚠️ 但样本风险）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **权重用【全样本】优化 ⇒ 有前视**（⚠️ 只作参考）")
    print("     ② ⚠ **只 2 个品种** ⇒ ⚠️ 权重优化的样本风险高")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
