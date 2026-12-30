# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 品种外 OOS：⭐ 留出 8 个品种【完全不看】⇒ 再验证。

## 为什么（⚠ 最后一关）
⭐ `sigma_validate` 5/5 通过 ⇒ ⚠️ **但那只做了【时间 OOS】** ⇒
⛔ **若信号本质是"某些品种的特性" ⇒ 时间 OOS 会【照样通过】** ⇒
⭐⭐ **所以必须做【品种外】：⭐ 随机留出 8 个品种，只用其余 32 个做全部拟合，
   再看那 8 个是否仍为正** ✓

## ⚠ 诚实设计
| # | 点 |
|---|---|
| **1** | ⭐ **留出品种【用固定名单】**（⚠ 不用"看起来好"的品种）|
| **2** | ⭐ **留出品种的名字在【看到结果前】就写死在代码里** |
| **3** | ⭐ **拟合（阈值选择）只用非留出品种** |
"""
from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.000364

# ⭐ 留出品种（⚠ 在【看到结果前】写死 · ⚠ 按字母序均匀取 8 个 · ⛔ 不是我挑的）
HOLDOUT = ["al", "c", "cu", "i", "ma", "rb", "ru", "v"]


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
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
        "ORDER BY c DESC LIMIT 40")]
    closes = {}
    for s in syms:
        closes[s] = list(conn.execute(
            "SELECT trade_date, open, close, volume FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
    conn.close()
    print("⭐⭐⭐⭐⭐ 品种外 OOS（⚠ 留出 8 个品种 · 名单在看到结果前写死）")
    print("═" * 104)
    print("  ⭐ 留出品种 = %s" % " ".join(HOLDOUT))
    print()

    def build():
        out = []
        for s, rows in closes.items():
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

    obs = build()
    inside = [x for x in obs if x[4] not in HOLDOUT]
    outside = [x for x in obs if x[4] in HOLDOUT]
    print("  ⭐ 非留出（32 品种）观测 **%d** · 留出（8 品种）观测 **%d**"
          % (len(inside), len(outside)))
    print("  ⭐ 留出品种的观测占比 = **%.1f%%**" % (100.0 * len(outside) / len(obs)))
    print()

    def pnl(rows, thr, clean=True):
        return [(-1.0 if g > 0 else 1.0) * seg - COST
                for d, g, seg, z, s, vr in rows
                if abs(z) > thr and (not clean or vr is None or vr >= 0.5)]

    # ⭐ 只用在【非留出】上选阈值
    print("  ── ① ⭐ 阈值选择（⚠ 只用非留出 32 品种 · ⛔ 不看留出）──")
    print("     %-8s %8s %12s %9s" % ("|z|阈", "样本", "净收益", "t"))
    print("     " + "-" * 42)
    best = None
    for thr in (1.0, 1.5, 2.0, 2.5, 3.0):
        mu, t, n = tstat(pnl(inside, thr))
        print("     %-8.1f %8d %+11.4f%% %+8.2f" % (thr, n, mu * 100, t))
        if best is None or abs(t) > abs(best[2]):
            best = (thr, mu, t)
    thr = best[0]
    print("     ⭐ **选定阈值 |z| > %.1f**（⚠ 按非留出品种的 t 最大）" % thr)
    print()
    print("  ── ② ⭐⭐ 留出品种的结果（⚠ **这才是 OOS**）──")
    print("     %-18s %8s %12s %9s %10s %s" % ("样本", "数量", "净收益", "t", "胜率", "判定"))
    print("     " + "-" * 66)
    for nm, rows in (("非留出 32 品种", inside), ("⭐ 留出 8 品种", outside),
                     ("全部 40 品种", obs)):
        ys = pnl(rows, thr)
        mu, t, n = tstat(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "⛔ 不显著")
        print("     %-18s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (nm, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ 逐留出品种
    print("  ── ③ ⭐ 留出品种逐个（⚠ 看是否靠个别品种）──")
    bys = collections.defaultdict(list)
    for x in outside:
        bys[x[4]].append(x)
    pos = 0
    for s in sorted(bys):
        ys = pnl(bys[s], thr)
        mu, t, n = tstat(ys)
        if mu > 0:
            pos += 1
        print("     ⭐ %-5s 样本 %-4d 净 %+.4f%% · t %+.2f" % (s, n, mu * 100, t))
    print("     ⭐ 留出品种里为正的 = **%d / %d**" % (pos, len(bys)))
    print()
    # ⭐ 留出品种的三段
    print("  ── ④ ⭐ 留出品种的三段（⚠ 双重 OOS：品种外 × 时间外）──")
    for nm, lo_d, hi_d in (("训练 2016~2022", "2016", "2022"),
                           ("OOS 2023~2024", "2023", "2024"),
                           ("⭐ 近期 2025~2026", "2025", "2026")):
        ys = [y for (d, g, seg, z, s, vr), y in
              zip([x for x in outside if abs(x[3]) > thr and (x[5] is None or x[5] >= 0.5)],
                  pnl(outside, thr)) if lo_d <= d[:4] <= hi_d]
        mu, t, n = tstat(ys)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 2 else "")
        print("     %-22s 样本 %-4d 净 %+.4f%% · t %+.2f %s" % (nm, n, mu * 100, t, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    mu_i, t_i, n_i = tstat(pnl(inside, thr))
    mu_o, t_o, n_o = tstat(pnl(outside, thr))
    print("     ⭐ 非留出：%+.4f%%（t=%+.2f）· 留出：%+.4f%%（t=%+.2f）" % (mu_i * 100, t_i, mu_o * 100, t_o))
    if mu_o > 0 and abs(t_o) > 2:
        print("     ⭐⭐ **品种外 OOS 通过** ⇒ ⭐ **信号不是靠特定品种** ✓")
    elif mu_o > 0:
        print("     ⚠ **留出为正但不显著**（⚠ 样本少 %d）⇒ ⚠ 弱支持" % n_o)
    else:
        print("     ⛔ **留出为负 ⇒ 品种外 OOS 【不通过】**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **留出名单是按字母序取的**（⚠ 非随机）⇒ ⚠ 但【结果前写死】")
    print("     ② ⚠ 留出品种只 8 个 ⇒ ⚠ 样本少")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
