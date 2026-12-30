# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ CL 收益的自相关（⚠️ 基础但未测）。

## ⚠️ 为什么（⚠️ 自查发现）
```
⚠️ 我的信号：⭐ **CL 的【单日】收益符号**（⚠️ 阈值 1%）
⇒ ⚠️ 而 ⚠️ **我从未测过 CL 收益的【自相关】**
   ⭐ 若 CL 有【正自相关】（趋势）⇒ ⭐ **前一日信号可加强今日**
   ⭐ 若 CL 有【负自相关】（反转）⇒ ⭐ **应剔除【连续同向】**
⇒ ⭐ **这是一个基础性质** ✓
```
## ⚠️ 本器做
| # | ⭐ 检验 |
|---|---|
| **1** | ⭐ **CL 收益的 lag-1~5 自相关** |
| **2** | ⭐ **条件收益**（⚠️ 前一日同向 vs 反向）|
| **3** | ⭐ **连续同向 N 天后的表现** |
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
    print("⭐⭐⭐⭐⭐ CL 收益的自相关")
    print("═" * 110)
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    clp = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
            clp[cds[i]] = cc
    rds = sorted(cl)
    print("  ⭐ CL 样本 = %d 日（%s ~ %s）" % (len(rds), rds[0], rds[-1]))
    print()
    # ══ ① 自相关
    print("  ── ⭐⭐ CL 收益的自相关（⚠ 全样本 与 2018+）──")
    print("     %-8s %14s %12s %14s %12s" % ("lag", "全样本 ρ", "t", "2018+ ρ", "t"))
    print("     " + "-" * 64)
    for lag in (1, 2, 3, 4, 5):
        for lab, lo in (("全", None), ("18+", "2018")):
            xs = [(cl[rds[i]], cl[rds[i - lag]]) for i in range(lag, len(rds))
                  if (lo is None or rds[i][:4] >= lo)]
            a = [x[0] for x in xs]
            b = [x[1] for x in xs]
            n = len(a)
            ma, mb = sum(a) / n, sum(b) / n
            va = sum((x - ma) ** 2 for x in a)
            vb = sum((x - mb) ** 2 for x in b)
            rho = sum((a[i] - ma) * (b[i] - mb) for i in range(n)) / math.sqrt(va * vb) if va and vb else 0
            t = rho * math.sqrt(n - 2) / math.sqrt(1 - rho * rho) if abs(rho) < 1 else 0
            if lab == "全":
                print("     ⭐ %-6d %+13.4f %+11.2f" % (lag, rho, t), end="")
            else:
                print(" %+13.4f %+11.2f" % (rho, t))
    print()
    # ══ ② 条件：前一日同向 vs 反向
    print("  ── ⭐⭐ 条件收益（⚠ 用 CL 自身）──")
    print("     %-30s %8s %14s %9s" % ("条件", "笔数", "平均", "t"))
    print("     " + "-" * 66)
    for lab, f in (("⭐ 前一日同向（趋势）", lambda a, b: a * b > 0),
                   ("⭐ 前一日反向（反转）", lambda a, b: a * b < 0),
                   ("⭐ 前一日 |ret| ≥ 1% 同向",
                    lambda a, b: abs(b) >= 0.01 and a * b > 0)):
        xs = [cl[rds[i]] for i in range(1, len(rds))
              if rds[i][:4] >= "2018" and f(cl[rds[i]], cl[rds[i - 1]])]
        m, t, n = tstat(xs)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s %8d %+13.4f%% %+8.2f %s" % (lab, n, m * 100, t, vd))
    print()
    # ══ ③ 连续同向 N 天后（⚠️ 对层3 的影响）
    print("  ── ⭐⭐ 层3 的条件表现（⚠ 按进场日的 CL 与前一日是否同向）──")
    sina = json.loads(SINA.read_text(encoding="utf-8")) if SINA.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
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
            cand = [x for x in rds if x < d]
            if len(cand) < 2:
                continue
            cd = cand[-1]
            fr = cl[cd]
            if abs(fr) < FR_T:
                continue
            prev_same = (fr * cl[cand[-2]] > 0)
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = cc / o - 1.0
            if abs(seg) > 0.15:
                continue
            obs.append(dict(d=d, same=prev_same,
                            y=(1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc)))
    sub = [x for x in obs if x["d"][:4] >= "2018"]
    print("     %-30s %8s %14s %9s %12s"
          % ("条件", "笔数", "每笔", "t", "年化"))
    print("     " + "-" * 78)
    for lab, f in (("⭐ 全部（基准）", lambda x: True),
                   ("⭐ CL 与前一日【同向】", lambda x: x["same"]),
                   ("⭐ CL 与前一日【反向】", lambda x: not x["same"])):
        xs = [x["y"] for x in sub if f(x)]
        if len(xs) < 50:
            continue
        m, t, n = tstat(xs)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
              % (lab, n, m * LEV * 100, t, m * LEV * 244 * 100, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【自相关显著】⇒ ⭐ **可作辅助过滤**")
    print("     ⛔ 若【近零】⇒ ⛔ **CL 是随机游走 ⇒ 单日信号已是最优用法**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **CL 日界在北京 0:00~02:30**（⚠️ 已实证）")
    print("     ② ⚠ **自相关用全样本**（⚠️ 未做滚动）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
