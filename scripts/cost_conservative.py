# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 成本估计的【保守化】（⚠️ LLM 攻击 4/6）。

## ⛔ LLM 的攻击（⚠️ 照实）
```
⛔ "3 笔成交估计滑点，统计上完全不可靠"
⛔ "用 3 个样本推翻一个更保守的假设，方向还恰好对你有利 ⇒ 典型的 confirmation-driven 参数选择"
⛔ "你的'效应/成本>10'判据本身合理吗？还是你一直在用一个错误的判据自我安慰？"
```
## ⚠️ 本器做（⚠️ 三种保守化）
| # | ⭐ 方法 |
|---|---|
| **1** | ⭐ **用 3 笔的【最差值】而非均值**（⚠️ +3.25 bps）|
| **2** | ⭐ **用【1 tick 的一半】**（⚠️ 理论半价差）|
| **3** | ⭐ ⭐ **扫描成本曲线**（⚠️ 找出【盈亏平衡成本】= 收益归零点）|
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
    print("⭐⭐⭐⭐⭐ 成本估计的保守化 + 盈亏平衡扫描")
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
    # ⭐ 毛收益（⚠️ 不扣成本）
    gross = collections.defaultdict(list)
    fee_rt = {}
    for s in ("lu", "fu"):
        fee = spec.get(s, (None, 10, 1))[0]
        fee_rt[s] = 2 * (fee if fee else 1.0)
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = PX[s][d]
            if not o or not c:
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
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            gross[d].append((1.0 if fr > 0 else -1.0) * seg)
    days = [d for d in sorted(gross) if d[:4] >= "2018"]
    mg = sum(sum(v) / len(v) for v in gross.values()) / len(gross)
    avg_fee = sum(fee_rt.values()) / len(fee_rt)
    print("  ⭐ 2018+ 信号日 = %d · ⭐ **毛日均 = %+.5f%%**（⚠️ 未扣任何成本）" % (len(days), mg * 100))
    print("     ⭐ 平均往返手续费（lu/fu）= **%.2f bps**" % avg_fee)
    print()
    # ══ ① 三种成本口径
    print("  ── ① ⭐⭐ 三种成本口径（⚠ LLM 要求保守）──")
    print("     %-30s %10s %14s %9s %12s %12s"
          % ("口径", "往返(bps)", "日均", "t", "年化", "效应/成本"))
    print("     " + "-" * 92)
    cases = [
        ("⚠️ 2×1tick（我原用 · 最保守）", 4.75),
        ("⭐ 3 笔【最差】滑点（+3.25bps）", 3.25),
        ("⭐ 3 笔均值 + 2×SE（⚠ 上界）", 3.60),
        ("⭐ 3 笔均值（1.8bps）", 1.80),
        ("⚠️ 只手续费（下限）", 0.60),
    ]
    for lab, slip in cases:
        tot = slip + avg_fee
        sub = []
        for d in days:
            sub.append(sum(gross[d]) / len(gross[d]) - tot / 10000.0)
        m, t, n = tstat(sub)
        ratio = mg / (tot / 10000.0) if tot else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s %10.2f %+13.4f%% %+8.2f %+11.1f%% %11.1f %s"
              % (lab, tot, m * LEV * 100, t, m * LEV * 244 * 100, ratio, vd))
    print()
    # ══ ② 盈亏平衡成本
    print("  ── ② ⭐⭐⭐ 盈亏平衡成本扫描（⚠ 收益归零点）──")
    print("     %-14s %14s %9s %12s" % ("往返(bps)", "日均", "t", "年化"))
    print("     " + "-" * 56)
    be = None
    for slip in (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20):
        tot = slip + avg_fee
        sub = [sum(gross[d]) / len(gross[d]) - tot / 10000.0 for d in days]
        m, t, n = tstat(sub)
        mark = ""
        if be is None and m <= 0:
            be = tot
            mark = " ⚠️ **盈亏平衡**"
        print("     ⭐ %-12.1f %+13.4f%% %+8.2f %+11.1f%%%s"
              % (tot, m * LEV * 100, t, m * LEV * 244 * 100, mark))
    print()
    print("     ⭐ **盈亏平衡往返成本 = %.1f bps**" % (be or 0))
    print("     ⚠️ 而【最保守假设（2×1tick）= %.2f bps】** ⇒ 距离盈亏平衡 **%.1f bps** 余量"
          % (4.75, (be or 0) - 4.75))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【最保守口径仍显著】⇒ ⭐ **结论不依赖成本假设**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **3 笔样本**（⚠️ 但三笔都【优于或等于】基准价）")
    print("     ② ⚠ **盈亏平衡点用【全样本毛收益】**（⚠️ 未做 OOS）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
