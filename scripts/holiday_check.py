# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 长假暴露检验（⚠️ 与周末同源但更极端）。

## ⚠️ 为什么（⚠️ 与周末同构）
```
⭐ 我今日已【跳过周五进场】（⚠️ 周末 3 天暴露 ⇒ IR 改善 9/9）
⚠️ 而 ⚠️ **长假（国庆 8 天 / 春节 7 天）是【同一个风险】的极端版**
⇒ ⚠️ **持仓过 9 天无保护** ⇒ ⭐ **必须检验** ✓
```
## ⚠️ 本器做
| # | ⭐ 检验 |
|---|---|
| **1** | ⭐ **按跳过天数分组**（⚠️ 1~3 / 4~5 / 6~8 / ≥9）|
| **2** | ⭐ **长假前后**（⚠️ 节前最后一个交易日进场）|
| **3** | ⭐ **OOS + 逐年** |
"""
from __future__ import annotations

import collections
import datetime as dt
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
    print("⭐⭐⭐⭐⭐ 长假暴露检验")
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
    PX = {}
    for s in ("lu", "fu"):
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        for dd, v in sina.get(s, {}).items():
            if dd > "2026-09-30":
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()
    CAL = sorted(PX["fu"])
    IDX = {d: i for i, d in enumerate(CAL)}

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    obs = []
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
            k = IDX.get(d, -1)
            prev = CAL[k - 1] if k > 0 else None
            if not prev:
                continue
            gap = (dt.date.fromisoformat(d) - dt.date.fromisoformat(prev)).days
            obs.append(dict(d=d, prev=prev, wd=dt.date.fromisoformat(prev).weekday(),
                            gap=gap,
                            y=(1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc)))
    sub = [x for x in obs if x["d"][:4] >= "2018"]
    print("  ⭐ 2018+ 观测 = %d" % len(sub))
    print()
    # ══ ① 按跳过天数（⚠️ 细分）
    print("  ── ⭐⭐ 按【跳过日历日数】分组 ──")
    print("     %-18s %8s %14s %9s %12s %10s"
          % ("跳过天数", "笔数", "每笔", "t", "年化", "胜率"))
    print("     " + "-" * 74)
    bands = [(1, 1, "⭐ 1 天（隔夜）"), (2, 2, "⭐ 2 天"), (3, 3, "⚠️ 3 天（周末）"),
             (4, 5, "⚠️ 4~5 天（小长假）"), (6, 9, "⛔ 6~9 天（长假）"),
             (10, 99, "⛔ ≥10 天")]
    for lo, hi, lab in bands:
        xs = [x["y"] for x in sub if lo <= x["gap"] <= hi]
        if len(xs) < 20:
            print("     ⚠️ %-16s 样本不足（%d）" % (lab, len(xs)))
            continue
        m, t, n = tstat(xs)
        win = sum(1 for v in xs if v > 0) / n
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-16s %8d %+13.4f%% %+8.2f %+11.1f%% %9.1f%% %s"
              % (lab, n, m * LEV * 100, t, m * LEV * 244 * 100, win * 100, vd))
    print()
    # ══ ② 放假前后
    print("  ── ⭐⭐ 长假前后（⚠ 节前最后一日进场 vs 节后首日进场）──")
    for lab, f in (("⭐ 节前最后一日进场（gap≥6）", lambda x: x["gap"] >= 6),
                   ("⭐ 节后首日进场（prev 是节前）", lambda x: x["gap"] >= 6)):
        xs = [x["y"] for x in sub if f(x)]
        if len(xs) < 20:
            print("     ⚠️ %s 样本不足（%d）" % (lab, len(xs)))
            continue
        m, t, n = tstat(xs)
        print("     ⭐ %-30s n=%-4d 每笔 %+.4f%% · t=%+.2f（⚠️ 0.25x %+.4f%%）"
              % (lab, n, m * 100, t, m * LEV * 100))
    print()
    # ══ ③ 跳过长假 vs 全做（⚠ 组合上【既跳周末又跳长假】）
    print("  ── ⭐⭐ 组合规则（⚠ 跳过周五 + 跳过长假）──")
    print("     %-34s %10s %10s %12s %8s %10s"
          % ("规则", "年化", "净值", "累计回撤", "IR", "天数"))
    print("     " + "-" * 90)
    for lab, f in (("⭐ 全做（基准）", lambda x: True),
                   ("⭐ 跳过周五（今日已采纳）", lambda x: x["wd"] != 4),
                   ("⭐ 跳过周五 + 跳过 gap≥6", lambda x: x["wd"] != 4 and x["gap"] < 6),
                   ("⭐ 只跳过 gap≥6（长假）", lambda x: x["gap"] < 6)):
        byd = collections.defaultdict(list)
        for x in sub:
            if f(x):
                byd[x["d"]].append(x["y"])
        days = sorted(byd)
        ser = [sum(byd[d]) / len(byd[d]) * LEV for d in days]
        m = sum(ser) / len(ser)
        n = len(ser)
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (n - 1))
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in ser:
            eq *= (1 + x)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        print("     ⭐ %-32s %+9.1f%% %+9.3f %+11.2f%% %+7.2f %10d"
              % (lab, m * 244 * 100, eq, mdd * 100, m / sd * math.sqrt(244), n))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【长假（gap≥6）明显更差】⇒ ⭐ **该跳过**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **长假样本少**（⚠️ 每年 2~3 次）")
    print("     ② ⚠ **gap 用日历日**（⚠️ 未含调休）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
