# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 合成数据污染自审（⚠️ 关键 · 我的结论是否依赖新浪数据）。

## ⚠️ 为什么（⚠️ 自查发现的风险）
```
⚠️ 我的回测【混用两个源】：
   ⭐ 本地 `futures_daily`（⚠️ 到 2026-09-30）
   ⭐ 新浪日线（⚠️ 只补 10-08 与 10-09）
⚠️ 而 ⚠️ **两源的 `lu` 差 4~6%**（⚠️ 有报道：本地 5469 vs 新浪 5162）
⇒ ⭐ **必须做【纯本地】对照**（⚠️ 即只用本地库 · 剔除合成日）✓
```
## ⚠️ 本器做
| # | ⭐ 版本 | ⚠️ 数据 |
|---|---|---|
| **1** | ⭐ **纯本地**（⚠️ 到 2026-09-30）| 只用 `futures_daily` |
| **2** | ⭐ **+新浪补 2 日** | 混用（⚠️ 我的监控用这个）|
| **3** | ⭐ **+新浪全覆盖**（⚠️ 若主连口径不同 ⇒ 会污染）| 全用新浪 |
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sqlite3
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINA = ROOT / "logs" / "sina_daily.json"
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
    print("⭐⭐⭐⭐⭐ 合成数据污染自审")
    print("═" * 110)
    sina = json.loads(SINA.read_text(encoding="utf-8")) if SINA.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    cds2 = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    LOCAL = {}
    for s in ("lu", "fu"):
        LOCAL[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    def build(PX):
        byd = collections.defaultdict(list)
        for s in ("lu", "fu"):
            rows = sorted(PX[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, cc = PX[s][d]
                if not o or not cc:
                    continue
                cand = [x for x in cds2 if x < d]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                po, pc = PX[s][rows[i - 1]]
                if pc and abs(o / pc - 1.0) > 0.04:
                    continue
                seg = cc / o - 1.0
                if abs(seg) > 0.15:
                    continue
                byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc))
        days = [d for d in sorted(byd) if d[:4] >= "2018"]
        return [sum(byd[d]) / len(byd[d]) for d in days], days

    # ⭐ 三个版本
    v1 = {s: dict(LOCAL[s]) for s in ("lu", "fu")}
    v2 = {s: dict(LOCAL[s]) for s in ("lu", "fu")}
    for s in ("lu", "fu"):
        for dd, val in sina.get(s, {}).items():
            if dd > "2026-09-30":
                v2[s][dd] = (val[0], val[3])
    v3 = {}
    for s in ("lu", "fu"):
        d = dict(LOCAL[s])
        for dd, val in sina.get(s, {}).items():
            d[dd] = (val[0], val[3])   # ⚠️ 新浪全覆盖
        v3[s] = d
    print("  ── ⭐⭐ 三个数据版本 ──")
    print("     %-34s %8s %10s %14s %9s %12s"
          % ("版本", "信号日", "最新日", "日均", "t", "年化"))
    print("     " + "-" * 92)
    for lab, PX in (("⭐ 纯本地（到 2026-09-30）", v1),
                    ("⭐ +新浪补 2 日（我的监控）", v2),
                    ("⚠️ 新浪全覆盖（⚠️ 口径可能不同）", v3)):
        ser, days = build(PX)
        m, t, n = tstat(ser)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-32s %8d %10s %+13.5f%% %+8.2f %+11.1f%% %s"
              % (lab, n, days[-1], m * LEV * 100, t, m * LEV * 244 * 100, vd))
    print()
    # ⭐ lu 的两源差异
    print("  ── ⭐ lu 的两源对照（⚠ 找口径差异）──")
    loc = LOCAL["lu"]
    sn = sina.get("lu", {})
    ov = sorted(set(loc) & set(sn))[-6:]
    for d in ov:
        a, b = loc[d][1], sn[d][3]
        dd = (a / b - 1.0) * 100 if b else 0
        print("     ⭐ %s：本地 close=%-8.0f 新浪 close=%-8.0f ⇒ ⚠️ 差 **%+.2f%%**"
              % (d, a, b, dd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【纯本地与混合版本的 t 接近】⇒ ⭐ **合成数据无实质影响**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪与本地的主连口径可能不同**（⚠️ `lu` 已见差异）")
    print("     ② ⚠ **纯本地缺最近 6 日** ⇒ ⚠️ 无法反映当前")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
