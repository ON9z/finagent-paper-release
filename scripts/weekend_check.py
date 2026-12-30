# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 周末/假期持仓暴露（⚠️ 从未考虑的结构性风险）。

## ⚠️ 为什么（⚠️ 自查发现）
```
⭐ 我的策略：⭐ **进场 = (D−1) 日历日 21:00** ⇒ ⚠️ **若 D 是周一 ⇒ 进场在【周五 21:00】**
⇒ ⚠️ **持仓跨越整个周末（⚠️ 60 小时）** ⇒ ⚠️ **无法止损、无法应对消息**
⚠️ 而 ⚠️ **长假（国庆/春节）更极端**（⚠️ 可达 9 天）
⇒ ⭐ **必须检验**：⭐ **周一进场的表现是否更差？** ✓
```
## ⚠️ 本器做
| # | ⭐ 检验 |
|---|---|
| **1** | ⭐ **按【进场日】的星期分组**（⚠️ 周一进 = 周末暴露）|
| **2** | ⭐ **长假前后**（⚠️ 国庆/春节）|
| **3** | ⭐ **假期跳空**（⚠️ 与普通隔夜对比）|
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
WD = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 周末/假期持仓暴露检验")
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
    # ⭐ 交易日历（⚠️ 用 fu）
    CAL = sorted(PX["fu"])

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    # ⭐ 建观测：⭐ 带【进场日】与【持仓天数】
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
            # ⭐ 进场日 = D−1 日历日（⚠️ 用 CAL 找前一个交易日）
            k = CAL.index(d) if d in CAL else -1
            prev = CAL[k - 1] if k > 0 else None
            if not prev:
                continue
            pbd = dt.date.fromisoformat(prev)
            gap_days = (dt.date.fromisoformat(d) - pbd).days
            obs.append(dict(d=d, prev=prev, s=s, wd=pbd.weekday(),
                            gap=gap_days,
                            y=(1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc)))
    sub = [x for x in obs if x["d"][:4] >= "2018"]
    print("  ⭐ 2018+ 观测 = %d" % len(sub))
    print()
    # ══ ① 按进场日星期
    print("  ── ⭐⭐ 按【进场日】的星期（⚠ 周一进 = 周末暴露）──")
    print("     %-10s %8s %14s %9s %12s %10s"
          % ("进场日", "笔数", "每笔", "t", "年化", "胜率"))
    print("     " + "-" * 68)
    byw = collections.defaultdict(list)
    for x in sub:
        byw[x["wd"]].append(x["y"])
    for w in sorted(byw):
        xs = byw[w]
        m, t, n = tstat(xs)
        win = sum(1 for v in xs if v > 0) / n
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-8s %8d %+13.4f%% %+8.2f %+11.1f%% %9.1f%% %s"
              % (WD[w], n, m * LEV * 100, t, m * LEV * 244 * 100, win * 100, vd))
    print()
    # ══ ② 按【跳过的日历日数】
    print("  ── ⭐⭐ 按【跳过的日历日数】（⚠ 1 = 普通隔夜 · 3 = 周末 · >3 = 长假）──")
    print("     %-16s %8s %14s %9s %12s"
          % ("跳过天数", "笔数", "每笔", "t", "年化"))
    print("     " + "-" * 62)
    byg = collections.defaultdict(list)
    for x in sub:
        byg[min(x["gap"], 5)].append(x["y"])
    for g in sorted(byg):
        xs = byg[g]
        if len(xs) < 30:
            continue
        m, t, n = tstat(xs)
        lab = "%d 天" % g if g < 5 else "≥5 天（长假）"
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-14s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
              % (lab, n, m * LEV * 100, t, m * LEV * 244 * 100, vd))
    print()
    # ══ ③ 逐品种 × 进场日
    print("  ── ⭐ 逐品种 × 进场日 ──")
    for s in ("lu", "fu"):
        ss = [x for x in sub if x["s"] == s]
        print("     ⭐ %s：" % s)
        for w in range(5):
            xs = [x["y"] for x in ss if x["wd"] == w]
            if len(xs) < 20:
                continue
            m, t, n = tstat(xs)
            print("        ⭐ %-4s n=%-4d 每笔 %+.4f%% · t=%+.2f"
                  % (WD[w], n, m * LEV * 100, t))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【周一进场明显更差】⇒ ⚠️ **周末暴露是风险** ⇒ ⭐ 可考虑跳过")
    print("     ⛔ 若【无差异】⇒ ⛔ **周末暴露不是问题**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **进场日用日历日推**（⚠️ 未用真实交易时段）")
    print("     ② ⚠ **长假样本少**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
