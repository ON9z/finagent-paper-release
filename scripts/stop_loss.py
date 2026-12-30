# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 止损层（⚠️ 回撤占评分 20% 而我【从未测过止损】）。

## ⚠️ 为什么（⚠️ 层面审计的 P1）
```
⭐ 大赛评分：⭐ **最大回撤占 20%** · 净值占 30% · 利润 25% · 收益 25%
⇒ ⚠️ 而我的持有期是 **18 小时**（21:00 → 次日 15:00）
   ⇒ ⚠️ **日内可能大幅逆行** ⇒ ⚠️ 而我从没测过【止损】！
⇒ ⭐ **本器穷尽测止损/止盈** ✓
```
## ⚠️ 候选（⚠️ 用【分钟数据】）
| # | 规则 |
|---|---|
| **1** | ⭐ 无止损（基准）|
| **2** | ⭐ 止损 −0.5% / −1% / −1.5% / −2% |
| **3** | ⭐ 止盈 +1% / +1.5% / +2% |
| **4** | ⭐ 止损 + 止盈 组合 |
| **5** | ⭐ **时间止损**（⚠️ 22:59 前未盈利则平）|

⚠️ 数据：⭐ **新浪分钟**（⚠️ 11 品种 · 但只 7 天）⇒ ⚠️ **样本太小**
⇒ ⭐ **替代：用日线做【隔夜止损】近似**（⚠️ 但日线不含日内路径）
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
    print("⭐⭐⭐⭐⭐ 止损层（2018+）")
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
    for s in ("lu", "fu"):
        d = {}
        for r in mc.execute("SELECT trade_date, open, high, low, close FROM futures_daily "
                            "WHERE symbol=?", (s,)):
            d[r[0]] = (r[1], r[2], r[3], r[4])   # ⭐ o,h,l,c（⚠️ 含高低 ⇒ 可估日内路径）
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[1], v[2], v[3])
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 建观测（⚠️ 带 high/low ⇒ 可判断止损是否触发）
    obs = []
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, h, l, c = PX[s][d]
            if not o or not c or not h or not l:
                continue
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, ph, pl, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            sgn = 1.0 if fr > 0 else -1.0
            # ⭐ 多头的有利/不利幅度
            fav = (h / o - 1.0) if sgn > 0 else (1.0 - l / o)
            adv = (1.0 - l / o) if sgn > 0 else (h / o - 1.0)
            obs.append((d, s, sgn, seg, fav, adv, cost_of(s, c)))
    days = sorted({x[0] for x in obs if x[0][:4] >= "2018"})
    print("  ⭐ 2018+ 观测 = %d 笔 · 信号日 = %d" % (
        len([x for x in obs if x[0][:4] >= "2018"]), len(days)))
    print()
    # ⭐ 止损/止盈扫描
    print("  ── ⭐⭐ 止损/止盈扫描（⚠ 用 high/low 判断触发顺序）──")
    print("     %-22s %14s %9s %12s %10s %10s"
          % ("规则", "每笔", "t", "年化", "最大回撤", "胜率"))
    print("     " + "-" * 84)
    results = {}
    rules = [("⭐ 无止损（基准）", None, None)]
    for sl in (0.005, 0.0075, 0.01, 0.015, 0.02):
        rules.append(("⭐ 止损 −%.2f%%" % (sl * 100), sl, None))
    for tp in (0.01, 0.015, 0.02, 0.03):
        rules.append(("⭐ 止盈 +%.2f%%" % (tp * 100), None, tp))
    for sl in (0.01, 0.015):
        for tp in (0.015, 0.02):
            rules.append(("⭐ 止损 %.1f%% + 止盈 %.1f%%" % (sl * 100, tp * 100), sl, tp))
    for lab, sl, tp in rules:
        per = []
        for d, s, sgn, seg, fav, adv, cst in obs:
            if d[:4] < "2018":
                continue
            gross = sgn * seg
            # ⚠️ 保守假设：⭐ 若【止损与止盈都触发】⇒ 先算止损（⚠️ 最保守）
            if sl is not None and adv >= sl:
                gross = -sl
            elif tp is not None and fav >= tp:
                gross = tp
            per.append(gross - cst)
        if len(per) < 100:
            continue
        m, t, n = tstat(per)
        # ⭐ 按日聚合算回撤
        byd = collections.defaultdict(list)
        for (d, s, sgn, seg, fav, adv, cst) in obs:
            if d[:4] < "2018":
                continue
            gross = sgn * seg
            if sl is not None and adv >= sl:
                gross = -sl
            elif tp is not None and fav >= tp:
                gross = tp
            byd[d].append(gross - cst)
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in ser:
            eq *= (1 + x * LEV)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        win = sum(1 for x in per if x > 0) / len(per)
        results[lab] = (m, t, mdd, win)
        print("     ⭐ %-20s %+13.5f%% %+8.2f %+11.1f%% %+9.2f%% %9.1f%%"
              % (lab, m * LEV * 100, t, m * LEV * 244 * 100, mdd * 100, win * 100))
    print()
    # ⭐ 判定
    print("  ── ⭐⭐⭐ 判定 ──")
    base = results.get("⭐ 无止损（基准）")
    if base:
        print("     ⭐ 基准：每笔 %+.5f%% · t=%+.2f · 回撤 %.2f%%"
              % (base[0] * LEV * 100, base[1], base[2] * 100))
        best = min(results.items(), key=lambda kv: kv[1][2])
        print("     ⭐ **回撤最小**：%s ⇒ 回撤 %.2f%%（⚠️ 每笔 %+.5f%% · t=%+.2f）"
              % (best[0], best[1][2] * 100, best[1][0] * LEV * 100, best[1][1]))
        print("     ⇒ ⭐ %s" % ("✅ **止损改善回撤且不损收益 ⇒ 采纳**"
                              if best[1][2] < base[2] and best[1][1] > base[1] * 0.9
                              else "⚠️ **止损损收益 ⇒ 需权衡**"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **用日线 high/low 判断**（⚠️ 不知【先后顺序】⇒ 保守算止损优先）")
    print("     ② ⚠ **不含隔夜跳空**（⚠️ 21:00→09:00 的路径无数据）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
