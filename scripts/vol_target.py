# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 波动率目标化（⚠️ 教科书标准做法 · 我从未测过）。

## ⚠️ 为什么（⚠️ 层面审计的 P3）
```
⭐ 标准做法：⭐ **仓位 ∝ 目标波动率 / 近期波动率**
⇒ ⭐ 效果：⭐ **平稳化收益** ⇒ ⚠️ 提升 IR 与净值平滑度
⇒ ⚠️ 而【净值占评分 30%】+【回撤占 20%】⇒ ⭐ **平滑化可能很有价值** ✓
```
## ⚠️ 候选
| # | 规则 |
|---|---|
| **1** | ⭐ 固定杠杆 0.25x（基准）|
| **2** | ⭐ **波动率目标**（⚠️ 用 CL 的 20 日波动）|
| **3** | ⭐ **波动率目标**（⚠️ 用能源系自身的 20 日波动）|
| **4** | ⭐ 上限截断的 vol target（⚠️ 防止极端放大）|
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


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 波动率目标化")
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
    cds = sorted(cache["CL"])
    for i in range(1, len(cds)):
        p, c = cache["CL"][cds[i - 1]][1], cache["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = c / p - 1.0
    cds2 = sorted(cl)
    # ⭐ CL 的 20 日波动（⚠️ 截至【前一日】⇒ 无前视）
    clvol = {}
    for i in range(20, len(cds2)):
        rs = [cl[cds2[k]] for k in range(i - 20, i)]
        m = sum(rs) / len(rs)
        clvol[cds2[i]] = math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1))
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

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0   # ⭐ 用实测滑点

    # ⭐ 建观测（⚠️ 带该日的 CL 波动）
    byd = collections.defaultdict(list)
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = PX[s][d]
            if not o or not c:
                continue
            cand = [x for x in cds2 if x < d]
            if not cand:
                continue
            cd = cand[-1]
            fr = cl[cd]
            if abs(fr) < FR_T:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append(((1.0 if fr > 0 else -1.0) * seg - cost_of(s, c),
                           clvol.get(cd, 0.0)))
    days = [d for d in sorted(byd) if d[:4] >= "2018"]
    vols = [byd[d][0][1] for d in days if byd[d][0][1] > 0]
    med = sorted(vols)[len(vols) // 2] if vols else 0.02
    print("  ⭐ 2018+ 信号日 = %d · CL 波动中位 = %.4f" % (len(days), med))
    print()
    # ⭐ 对照
    print("  ── ⭐⭐ 波动率目标对照（⚠ 目标 = 中位波动 %.4f）──" % med)
    print("     %-30s %14s %9s %12s %10s %10s"
          % ("规则", "日均", "t", "年化", "IR", "最大回撤"))
    print("     " + "-" * 90)
    for lab, f in (
        ("⭐ 固定 0.25x（基准）", lambda v, s: LEV),
        ("⭐ vol target（无截断）", lambda v, s: LEV * med / v if v > 0 else LEV),
        ("⭐ vol target（截断 0.5~2x）",
         lambda v, s: LEV * min(2.0, max(0.5, med / v)) if v > 0 else LEV),
        ("⭐ vol target（截断 0.75~1.5x）",
         lambda v, s: LEV * min(1.5, max(0.75, med / v)) if v > 0 else LEV),
        ("⚠️ 逆波动（只降不加）",
         lambda v, s: LEV * min(1.0, med / v) if v > 0 else LEV),
    ):
        ser = []
        for d in days:
            ys = [y for y, v in byd[d]]
            vv = byd[d][0][1]
            ser.append(sum(ys) / len(ys) * f(vv, 0))
        m, t, n = tstat(ser)
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (n - 1))
        ir = m / sd * math.sqrt(244) if sd else 0
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in ser:
            eq *= (1 + x)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s %+13.5f%% %+8.2f %+11.1f%% %+9.2f %+9.2f%% %s"
              % (lab, m * 100, t, m * 244 * 100, ir, mdd * 100, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【vol target 的 IR 与回撤【都】优于基准】⇒ ⭐ **采纳**")
    print()
    print("  ⚠ 三条底线（照实）：")
    print("     ① ⚠ **用 CL 的 20 日波动**（⚠️ 截至前一日 ⇒ 无前视）")
    print("     ② ⚠ **波动是【月度水平】** ⇒ ⚠️ 调整不频繁")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
