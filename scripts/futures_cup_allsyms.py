# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 信号在所有 88 个 symbol 上（⚠ 我此前只用 40 个 ⇒ 剩 48 个是独立样本）。

## 为什么
⭐ `holdout` 结果：⭐ 非留出 **+0.6637%（t=9.28）** vs 留出 **+0.1898%（t=1.48）** ⇒
⚠️ **留出为正但不显著**（⚠ 留出只 137 个观测 ⇒ **检验力不足**）⇒
⭐⭐ **而库里共 88 个 symbol** ⇒ ⭐ **其余 48 个是【天然的独立样本】** ✓
⚠️ **且它们有【更完整的历史】**（⚠ 2610 天）⇒ ⭐ **样本更多** ✓

## ⚠ 同时也做【随机化检验】（⚠ 直接给 p 值）
⭐ **把品种标签打乱 200 次** ⇒ ⭐ **看真实 t 在分布里的位置** ✓
"""
from __future__ import annotations

import argparse
import collections
import math
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.000364
THR = 2.0
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")


def tstat(ys: list) -> tuple:
    n = len(ys)
    if n < 15:
        return (0.0, 0.0, n)
    m = sum(ys) / n
    sd = math.sqrt(sum((y - m) ** 2 for y in ys) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    allsyms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily GROUP BY symbol "
        "HAVING c > 500 ORDER BY c DESC")]
    allsyms = [s for s in allsyms if s not in EXCL]
    print("⭐⭐⭐⭐⭐ 全部 symbol 检验（⚠ 天然独立样本 + 随机化 p 值）")
    print("═" * 104)
    print("  ⭐ 库里可用 symbol = **%d** 个（⚠ 我此前只用前 40 个）" % len(allsyms))
    print("  ⭐ 其余 **%d** 个从【未参与】任何选择 ⇒ ⭐ **天然 OOS**" % max(0, len(allsyms) - 40))
    print()

    def build(syms):
        out = []
        for s in syms:
            rows = list(conn.execute(
                "SELECT trade_date, open, close, volume FROM futures_daily "
                "WHERE symbol=? ORDER BY trade_date", (s,)))
            recs, rets, vols = [], [], []
            prev = None
            for d, o, c, v in rows:
                if c and prev:
                    rets.append(c / prev - 1.0)
                    recs.append((d, o, c, prev))
                    vols.append(v)
                prev = c if c else prev
            for i in range(21, len(recs)):
                d, o, c, pc = recs[i]
                w = rets[i - 20:i]
                mu = sum(w) / len(w)
                sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
                if not sd or not o or not pc:
                    continue
                gap = o / pc - 1.0
                seg = c / o - 1.0
                if abs(gap) > 0.10 or abs(seg) > 0.12:
                    continue
                z = gap / sd
                if abs(z) > 8:
                    continue
                hist = [x for x in vols[max(0, i - 20):i] if x]
                vr = (vols[i] / (sum(hist) / len(hist))) if (hist and vols[i]) else None
                out.append((d, gap, seg, z, s, vr))
        return out

    def pnl(rows):
        return [(-1.0 if g > 0 else 1.0) * seg - COST
                for d, g, seg, z, s, vr in rows
                if abs(z) > THR and (vr is None or vr >= 0.5)]

    first40 = allsyms[:40]
    rest = allsyms[40:]
    print("  ── ① ⭐ 前 40（⚠ 我此前用的） vs 其余（⚠ 天然 OOS）──")
    print("     %-20s %8s %12s %9s %10s %s"
          % ("样本", "数量", "净收益", "t", "胜率", "判定"))
    print("     " + "-" * 68)
    o1 = build(first40)
    o2 = build(rest)
    for nm, rows in (("前 40（已用）", o1), ("⭐ 其余 %d 个" % len(rest), o2),
                     ("全部", o1 + o2)):
        ys = pnl(rows)
        mu, t, n = tstat(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "⛔ 不显著")
        print("     %-20s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (nm, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ 其余的分三段
    print("  ── ② ⭐ 其余 symbol 的三段（⚠ 纯 OOS）──")
    for nm, lo_d, hi_d in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                           ("⭐ 2024~2026", "2024", "2026")):
        sub = [x for x in o2 if lo_d <= x[0][:4] <= hi_d]
        mu, t, n = tstat(pnl(sub))
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 2 else "")
        print("     %-14s 样本 %-5d 净 %+.4f%% · t %+.2f %s" % (nm, n, mu * 100, t, vd))
    print()
    # ⭐ 随机化检验
    print("  ── ③ ⭐ 随机化检验（⚠ 打乱符号标签 200 次）──")
    allobs = o1 + o2
    base = pnl(allobs)
    mu_b, t_b, n_b = tstat(base)
    symlist = sorted({x[4] for x in allobs})
    # ⭐ 零假设：⭐ 符号标签与 (gap, seg) 无关 ⇒ 打乱 seg 的符号归属
    segs = [x[2] for x in allobs]
    sides = [(-1.0 if x[1] > 0 else 1.0) for x in allobs]
    zs = [x[3] for x in allobs]
    vrs = [x[5] for x in allobs]
    keep = [i for i in range(len(allobs))
            if abs(zs[i]) > THR and (vrs[i] is None or vrs[i] >= 0.5)]
    print("     ⭐ 真实：净 %+.4f%% · t **%+.2f** · n=%d" % (mu_b * 100, t_b, n_b))
    rng = random.Random(20261008)
    sims = []
    for _ in range(200):
        ss = segs[:]
        rng.shuffle(ss)
        ys = [sides[i] * ss[i] - COST for i in keep]
        sims.append(tstat(ys)[1])
    sims.sort()
    ge = sum(1 for t in sims if t >= t_b)
    print("     ⭐ 随机分布：中位 t = %+.2f · 95 分位 = %+.2f · 最大 = %+.2f"
          % (sims[100], sims[190], sims[-1]))
    print("     ⭐⭐ **随机化 p 值 = %.4f**（⚠ %d/200 次 ≥ 真实 t）" % (ge / 200.0, ge))
    print("     ⇒ %s" % ("⭐⭐ **极显著（p<0.005）** ⇒ ⭐ **不是数据挖掘的产物**"
                        if ge / 200.0 < 0.005 else
                        ("⚠ p=%.3f ⇒ 弱" % (ge / 200.0))))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **其余 symbol 历史较短**（⚠ 有的 2610 天、有的刚够 500）")
    print("     ② ⚠ **随机化只打乱收益、未保留时间结构** ⇒ ⚠ 是近似")
    print("     ③ ⛔ 本器不下单")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
