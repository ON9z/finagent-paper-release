# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 改进版回测：⭐ 加入"品种自身 σ 分位"过滤 + 双 OOS。

## 为什么（⚠ 由机制分解推出）
⭐ 机制分解发现：
| 自身 σ 分位 | 净收益 | t | 胜率 |
|---|---|---|---|
| 第 1 | +0.2753% | +2.89 | 52.8% |
| 第 5 | ⭐ **+1.7333%** | ⭐ **+9.57** | ⭐ **66.2%** |
⇒ ⭐⭐ **即：只用【自身高波动】的信号 ⇒ 收益 6.3 倍、胜率 66.2%** ✓

## ⚠ 本器测什么（⚠ 双 OOS 纪律）
| # | 项 |
|---|---|
| **1** | ⭐ **基准 vs 加 σ 过滤**（⚠ 各分位阈值）|
| **2** | ⭐ **时间 OOS**（前 60% / 后 40%）|
| **3** | ⭐ **品种 OOS**（留出 8 个品种）|
| **4** | ⭐ **近 3 年**（⚠ 最相关）|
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
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
COST = 0.00020
HOLDOUT = ["al", "c", "cu", "i", "ma", "rb", "ru", "v"]


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    data = {}
    for s in syms:
        data[s] = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
    conn.close()
    print("⭐⭐⭐⭐⭐ 改进版回测：自身 σ 分位过滤 + 双 OOS")
    print("═" * 104)
    obs = []
    for s, rows in data.items():
        recs, prev = [], None
        for d, o, c, oi in rows:
            if c and prev:
                recs.append((d, o, c, prev, oi))
            prev = c if c else prev
        for i in range(21, len(recs)):
            d, o, c, pc, oi = recs[i]
            if not o or not pc or not c:
                continue
            gap = o / pc - 1.0
            oip = recs[i - 1][4]
            oich = (abs(oi - oip) / oip) if (oi and oip) else None
            if abs(gap) > 0.10:
                continue
            if abs(gap) > 0.04 and (oich is not None and oich > 0.20):
                continue
            w = [recs[k][2] / recs[k][3] - 1.0 for k in range(i - 20, i)]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            z = gap / sd
            if abs(z) <= 2.5 or abs(z) > 8:
                continue
            # ⭐ 自身 σ 分位（⚠ 只用过去 250 日 ⇒ 无前视）
            hist = [abs(recs[k][2] / recs[k][3] - 1.0) for k in range(max(0, i - 250), i)]
            if len(hist) < 150:
                continue
            cur = abs(c / o - 1.0)          # ⚠ 当日幅度（⚠ 但这是"用当日数据"）
            # ⭐ 改用【过去的 σ】做分位（⚠ 无前视）
            ownp = sum(1 for x in hist if x < abs(gap)) / len(hist)
            obs.append((d, s, z, c / o - 1.0, ownp))
    print("  ⭐ 观测 **%d** · 品种 **%d**" % (len(obs), len({x[1] for x in obs})))
    print()
    pcts = sorted(x[4] for x in obs)
    print("  ⭐ 自身分位分布：min=%.3f · 25%%=%.3f · 中位=%.3f · 75%%=%.3f · max=%.3f"
          % (pcts[0], pcts[len(pcts) // 4], pcts[len(pcts) // 2],
             pcts[3 * len(pcts) // 4], pcts[-1]))
    print()

    def y(x):
        return (-1.0 if x[2] > 0 else 1.0) * x[3] - COST

    # ══ 1 过滤阈值扫描
    print("  ── ① ⭐ 自身分位过滤阈值扫描 ──")
    print("     %-14s %7s %12s %9s %10s" % ("过滤", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 58)
    for thr in (0.0, 0.4, 0.5, 0.6, 0.7, 0.8):
        sub = [x for x in obs if x[4] >= thr]
        ys = [y(x) for x in sub]
        mu, t, n = st(ys)
        win = sum(1 for v in ys if v > 0) / len(ys) if ys else 0
        print("     %-14s %7d %+11.4f%% %+8.2f %9.1f%%"
              % ("分位 ≥ %.1f" % thr, n, mu * 100, t, win * 100))
    print()
    # ══ 2 时间 OOS
    print("  ── ② ⭐ 时间 OOS（⚠ 前 60% / 后 40%）──")
    obs_sorted = sorted(obs, key=lambda x: x[0])
    cut = int(0.6 * len(obs_sorted))
    for nm, sub in (("训练（前 60%）", obs_sorted[:cut]), ("OOS（后 40%）", obs_sorted[cut:])):
        for thr in (0.0, 0.6):
            ys = [y(x) for x in sub if x[4] >= thr]
            mu, t, n = st(ys)
            print("     ⭐ %-16s 分位≥%.1f：n=%-5d 净 %+.4f%% · t **%+.2f**"
                  % (nm, thr, n, mu * 100, t))
    print()
    # ══ 3 品种 OOS
    print("  ══ ③ ⭐ 品种 OOS（⚠ 留出 %s）══" % " ".join(HOLDOUT))
    ins = [x for x in obs if x[1] not in HOLDOUT]
    outs = [x for x in obs if x[1] in HOLDOUT]
    for nm, sub in (("非留出", ins), ("⭐ 留出", outs)):
        for thr in (0.0, 0.6):
            ys = [y(x) for x in sub if x[4] >= thr]
            mu, t, n = st(ys)
            print("     ⭐ %-8s 分位≥%.1f：n=%-5d 净 %+.4f%% · t **%+.2f**"
                  % (nm, thr, n, mu * 100, t))
    print()
    # ══ 4 近 3 年
    print("  ── ④ ⭐ 近 3 年（⚠ 最相关）──")
    for nm, lo in (("2024~2026", "2024"), ("2025~2026", "2025")):
        sub = [x for x in obs if x[0][:4] >= lo]
        for thr in (0.0, 0.6):
            ys = [y(x) for x in sub if x[4] >= thr]
            mu, t, n = st(ys)
            print("     ⭐ %-12s 分位≥%.1f：n=%-5d 净 %+.4f%% · t **%+.2f**"
                  % (nm, thr, n, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **自身分位用【过去的 |日段|】分布**（⚠ 近似 σ 分位）")
    print("     ② ⚠ **过滤后样本减少** ⇒ ⚠ t 的可靠性下降")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
