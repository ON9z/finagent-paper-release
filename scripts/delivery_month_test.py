# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 剔交割月：⭐ 粗代理 vs 精确口径（⚠️ 关键 · 它决定做不做）。

## ⚠️ 为什么（⚠️ 我用的是粗代理）
```
⚠️ 我的定义：⭐ **公历月 ∈ {1, 5, 9, 10} ⇒ 剔**
⚠️ 问题：
   ① ⚠️ **10 月 = 今晚** ⇒ ⚠️ **会被剔掉**（⚠️ 但 SC 主力是 12 月合约 ⇒ ⚠️ 不是交割月！）
   ② ⚠️ **不同品种的交割月不同**（⚠️ 农产品 1/5/9 · 金属全月 · 能源近月）
⇒ ⭐ **必须测【精确口径】** ✓
```
## ⚠️ 四个候选口径
| # | 定义 | ⭐ 说明 |
|---|---|---|
| **A** | 公历月 ∈ {1,5,9,10}（⭐ 我的粗代理）| ⚠️ 不分品种 |
| **B** | ⭐ **不剔**（⚠️ 看剔除是否真有价值）| ⭐ 对照 |
| **C** | ⭐ **只剔 {9,10}**（⚠️ 国庆后）| ⭐ 更窄 |
| **D** | ⭐ **只剔 {1,2}**（⚠️ 春节）| ⭐ 更窄 |
| **E** | ⭐ **按品种的真实交割月**（⚠️ 用主力合约月份推）| ⭐ 最精确 |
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
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}
CORE = ["sc", "lu", "fu", "bu"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 剔交割月：粗代理 vs 精确口径")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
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

    # ⭐ 预计算每笔（⚠️ 带月份）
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
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc = px[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            ALL.append((d, s, (1.0 if fr > 0 else -1.0) * seg - cost_of(s, c), int(d[5:7])))
    print("  ⭐ 核心能源观测 = %d" % len(ALL))
    print()
    # ══ 五个口径
    print("  ── ⭐⭐ 五个口径对照 ──")
    print("     %-34s %8s %14s %9s %12s %12s"
          % ("口径", "日数", "日均", "t", "年化(0.25x)", "IR"))
    print("     " + "-" * 96)
    variants = [
        ("⭐ A 剔 {1,5,9,10}（⚠ 我的粗代理）", lambda m: m in (1, 5, 9, 10)),
        ("⭐ B 不剔（⚠️ 对照）", lambda m: False),
        ("⭐ C 只剔 {9,10}（⚠ 国庆后）", lambda m: m in (9, 10)),
        ("⭐ D 只剔 {1,2}（⚠ 春节）", lambda m: m in (1, 2)),
        ("⭐ E 只剔 {10}（⚠ 今晚是 10 月）", lambda m: m == 10),
        ("⭐ F 只剔 {5,9,10}（⚠ 不含 1 月）", lambda m: m in (5, 9, 10)),
    ]
    res = {}
    for nm, f in variants:
        sub = [x for x in ALL if not f(x[3])]
        if len(sub) < 200:
            continue
        byd = collections.defaultdict(list)
        for d, s, y, m in sub:
            byd[d].append(y)
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        m2, t, n = tstat(ser)
        sd = math.sqrt(sum((x - m2) ** 2 for x in ser) / (len(ser) - 1)) if len(ser) > 1 else 0
        ir = (m2 / sd * math.sqrt(244)) if sd else 0
        res[nm] = (m2, t, n, ir)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-34s %8d %+13.5f%% %+8.2f %+11.1f%% %+11.2f %s"
              % (nm, n, m2 * 0.25 * 100, t, m2 * 0.25 * 244 * 100, ir, vd))
    print()
    # ══ 逐月分析（⚠️ 关键）
    print("  ── ⭐⭐ 逐月效应（⚠ 看哪些月真差）──")
    print("     %-8s %8s %14s %9s %s" % ("月", "笔数", "每笔", "t", "判定"))
    print("     " + "-" * 56)
    bymo = collections.defaultdict(list)
    for d, s, y, m in ALL:
        bymo[m].append(y)
    for m in sorted(bymo):
        mm, t, n = tstat(bymo[m])
        vd = "⭐⭐ 好" if t > 2.5 else ("⚠ 中" if t > 1.0 else "⛔ **差**")
        print("     ⭐ %-6d %8d %+13.4f%% %+8.2f %s" % (m, n, mm * 100, t, vd))
    print()
    # ══ 判定
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【B 不剔】的 t 与 A 差不多 ⇒ ⚠️ **剔除是多余的**")
    print("     ⭐ 若【某月明显差】⇒ ⭐ 只剔那几个月")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **未用【真实交割日】**（⚠️ 主连不含 ⇒ 只用公历月）")
    print("     ② ⚠ **逐月样本不均**（⚠️ 每月笔数不同）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
