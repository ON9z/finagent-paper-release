# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 的【机制分解】：⭐ 为什么 2019+ 比 2016~18 强 4.6 倍？

## ⚠️ 待解释（⚠️ 我的实测）
```
⭐ 训练 2016~2018：t=+0.82（日均 +0.00644%）
⭐ OOS 2019~2026：t=+6.45（日均 +0.02938%）  ⇒ ⭐ **强 4.6 倍**
⚠️ 两个可能：
   ① ⭐ **结构性变化**（⚠️ 真实机制变强）
   ② ⚠️ **样本差别**（⚠️ 2016~18 的品种/流动性不同）
⇒ ⭐ **6 个候选解释，逐个测** ✓
```
## ⚠️ 候选解释
| # | 解释 | ⭐ 检验 |
|---|---|---|
| **1** | ⭐ **SC（原油期货）2018-03 上市** ⇒ ⭐ 国内原油与 CL 直接挂钩 | 剔 SC 后重算 |
| **2** | ⭐ **品种数增加**（2016 少）| 用【固定品种集】重算 |
| **3** | ⭐ **流动性提升** ⇒ ⭐ 信号被更快定价? | 用固定量的品种 |
| **4** | ⚠️ **2016~18 是低油价期**（⚠️ CL 波动小）| 按 CL 波动分层 |
| **5** | ⭐ **夜盘时段扩容**（2019 起多数品种有夜盘）| 无法直接测（⚠️ 日线无时段）|
| **6** | ⚠️ **样本量差**（410 vs 1137 日）| — |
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
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 机制分解（⚠ 为什么 2019+ 强 4.6 倍）")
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
    print("  ⭐ 品种 %d · CL %d 日" % (len(keep), len(cds)))
    # ⭐ 建观测（⚠️ 带年份 + 品种 + CL 波动）
    obs = []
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
            # ⭐ 过滤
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
            obs.append((d, s, fr, (1.0 if fr > 0 else -1.0) * seg - COST, clo[cd]))
    print("  ⭐ 观测 = %d" % len(obs))
    print()
    # ══ ① 基准：训练 vs OOS
    print("  ── ① ⭐ 基准（⚠ 复现 4.6 倍差）──")
    for nm, lo, hi in (("训练 2016~2018", "2016", "2018"),
                       ("OOS 2019~2026", "2019", "2026")):
        sub = [x for x in obs if lo <= x[0][:4] <= hi]
        byd = collections.defaultdict(list)
        for d, s, fr, y, p in sub:
            byd[d].append(y)
        ser = [sum(byd[d]) / len(byd[d]) * LEV for d in sorted(byd)]
        m, t, n = tstat(ser)
        print("     ⭐ %-16s 日数=%-5d 日均 %+.5f%% · t=**%+.2f**" % (nm, n, m * 100, t))
    print()
    # ══ ② 解释 1：剔 SC
    print("  ── ② ⭐ 解释 1：剔掉 SC（⚠ 2018-03 上市 · 与 CL 直接挂钩）──")
    obs2 = [x for x in obs if x[1] != "sc"]
    for nm, lo, hi in (("训练", "2016", "2018"), ("OOS", "2019", "2026")):
        sub = [x for x in obs2 if lo <= x[0][:4] <= hi]
        byd = collections.defaultdict(list)
        for d, s, fr, y, p in sub:
            byd[d].append(y)
        ser = [sum(byd[d]) / len(byd[d]) * LEV for d in sorted(byd)]
        m, t, n = tstat(ser)
        print("     ⭐ 剔 SC %-10s 日均 %+.5f%% · t=**%+.2f**" % (nm, m * 100, t))
    print()
    # ══ ③ 解释 2：固定品种集（⚠️ 2016 年就有的品种）
    print("  ── ③ ⭐ 解释 2：只用【2016 年就活跃】的品种 ──")
    old = []
    for s in keep:
        ds2 = [r[0] for r in px[s] if r[1]]
        if ds2 and ds2[0] <= "2016-06-30" and len(ds2) > 2000:
            old.append(s)
    print("     ⭐ 2016 年就活跃的品种 = %d 个：%s" % (len(old), " ".join(old[:20])))
    obs3 = [x for x in obs if x[1] in old]
    for nm, lo, hi in (("训练", "2016", "2018"), ("OOS", "2019", "2026")):
        sub = [x for x in obs3 if lo <= x[0][:4] <= hi]
        byd = collections.defaultdict(list)
        for d, s, fr, y, p in sub:
            byd[d].append(y)
        ser = [sum(byd[d]) / len(byd[d]) * LEV for d in sorted(byd)]
        m, t, n = tstat(ser)
        print("     ⭐ 固定品种 %-10s 日数=%-5d 日均 %+.5f%% · t=**%+.2f**" % (nm, n, m * 100, t))
    print()
    # ══ ④ 解释 4：按 CL 油价分层
    print("  ── ④ ⭐ 解释 4：按【CL 油价】分层（⚠ 2016~18 是低油价期？）──")
    buckets = [("< $45", 0, 45), ("$45~$70", 45, 70), ("$70~$95", 70, 95),
               ("> $95", 95, 999)]
    for nm, lo, hi in buckets:
        sub = [x for x in obs if lo <= x[4] < hi]
        if len(sub) < 200:
            continue
        byd = collections.defaultdict(list)
        for d, s, fr, y, p in sub:
            byd[d].append(y)
        ser = [sum(byd[d]) / len(byd[d]) * LEV for d in sorted(byd)]
        m, t, n = tstat(ser)
        yrs = sorted({x[0][:4] for x in sub})
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ CL %-8s 日数=%-5d 日均 %+.5f%% · t=**%+.2f** %s （⚠️ 年：%s）"
              % (nm, n, m * 100, t, vd, ",".join(yrs[:6])))
    print()
    # ══ ⑤ 解释 5：逐年（⚠️ 看趋势）
    print("  ── ⑤ ⭐ 逐年（⚠ 看是否有趋势）──")
    byy = collections.defaultdict(list)
    for d, s, fr, y, p in obs:
        byy[d[:4]].append((d, y))
    for y in sorted(byy):
        byd = collections.defaultdict(list)
        for d, yy in byy[y]:
            byd[d].append(yy)
        ser = [sum(byd[d]) / len(byd[d]) * LEV for d in sorted(byd)]
        m, t, n = tstat(ser)
        clmean = sum(x[4] for x in obs if x[0][:4] == y) / max(1, len([x for x in obs if x[0][:4] == y]))
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ %s n=%-5d 日均 %+.5f%% · t=%+.2f %s ｜ ⭐ CL 均价 $%.0f"
              % (y, n, m * 100, t, vd, clmean))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【剔 SC / 固定品种 / 油价分层】后差异仍在 ⇒ ⭐ **是真结构变化**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **油价分层用 CL 收盘价**（⚠️ 非通胀调整）")
    print("     ② 固定品种集用2016年活跃(生存偏差)")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
