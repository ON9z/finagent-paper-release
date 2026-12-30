# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 机制分解：⭐ 为什么"高波动 ⇒ 收益 2.4 倍"？

## 两种可能的机制（⚠ 必须分清才能用对）
| # | 机制 | ⚠️ 含意 |
|---|---|---|
| **A** | ⭐ **高的只是"跳空幅度"** ⇒ ⚠️ 那用 `\|z\|` 分层就够了（⚠ 而波动状态无额外信息）|
| **B** | ⭐ **同一 `\|z\|` 下，高波动状态的【回归比率】更大** ⇒ ⭐ **那波动状态是【独立】的调节变量** |
⇒ ⭐ **关键检验**：⭐ **在【固定 \|z\|】下再按市场 σ 分层** ⇒ ⚠️ 若仍单调 ⇒ **机制 B（独立）** ✓

## ⚠ 同时测
| # | 项 |
|---|---|
| **1** | ⭐ **固定 \|z\| 下的市场 σ 分层**（⚠ 分解 A vs B）|
| **2** | ⭐ **逐品种 σ 分层**（⚠ 不用全市场 σ）|
| **3** | ⭐ **方向 × 波动 交互** |
| **4** | ⭐ **回归比率**（⚠ `\|日段\| / \|跳空\|` · 衡量"回补效率"）|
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
    data, market = {}, collections.defaultdict(list)
    for s in syms:
        data[s] = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        prev = None
        for d, o, c, oi in data[s]:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    market[d].append(r)
            prev = c if c else prev
    conn.close()
    idx = {d: sum(v) / len(v) for d, v in market.items() if len(v) >= 10}
    ds_all = sorted(idx)
    mvol = {}
    for i in range(20, len(ds_all)):
        w = [idx[ds_all[j]] for j in range(i - 19, i + 1)]
        mu = sum(w) / 20
        mvol[ds_all[i]] = math.sqrt(sum((x - mu) ** 2 for x in w) / 19)
    # ⭐ 市场 σ 的滚动分位（⚠ 只用过去 252 日 ⇒ 无前视）
    mpct = {}
    vdates = [d for d in ds_all if d in mvol]
    for i, d in enumerate(vdates):
        hist = [mvol[vdates[j]] for j in range(max(0, i - 252), i)]
        if len(hist) < 150:
            continue
        mpct[d] = sum(1 for x in hist if x < mvol[d]) / len(hist)
    print("⭐⭐⭐⭐⭐ 机制分解：为什么高波动收益 2.4 倍？")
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
            # ⭐ 自身 σ 分位（⚠ 该品种自身的 252 日分位）
            ownw = [recs[k][2] / recs[k][3] - 1.0 for k in range(max(0, i - 250), i)]
            ownp = None
            if len(ownw) >= 150:
                cur = math.sqrt(sum((x - sum(ownw) / len(ownw)) ** 2 for x in ownw) / (len(ownw) - 1))
                ownp = sum(1 for x in ownw if abs(x) < cur) / len(ownw)
            obs.append(dict(d=d, s=s, z=z, gap=gap, seg=c / o - 1.0,
                            mp=mpct.get(d), own=ownp, sd=sd))
    print("  ⭐ 观测 **%d**（⚠ 有市场分位 %d · 有自身分位 %d）"
          % (len(obs), sum(1 for x in obs if x["mp"] is not None),
             sum(1 for x in obs if x["own"] is not None)))
    print()

    def y(x):
        return (-1.0 if x["z"] > 0 else 1.0) * x["seg"] - COST

    # ══ 1 固定 |z| 下按市场 σ 分层（⚠ 分解 A vs B）
    print("  ── ① ⭐⭐ 固定 |z| 下按【市场 σ 分位】分层（⚠ 分解机制）──")
    print("     %-12s %-12s %7s %12s %9s" % ("|z| 档", "σ 分位", "数量", "净收益", "t"))
    print("     " + "-" * 56)
    for zlo, zhi in ((2.5, 3.0), (3.0, 4.0), (4.0, 99)):
        sub = [x for x in obs if zlo <= abs(x["z"]) < zhi and x["mp"] is not None]
        sub.sort(key=lambda x: x["mp"])
        q = max(1, len(sub) // 3)
        for k, lab in enumerate(("低 σ", "中 σ", "高 σ")):
            seg = sub[k * q:(k + 1) * q] if k < 2 else sub[2 * q:]
            if len(seg) < 15:
                continue
            mu, t, n = st([y(x) for x in seg])
            print("     %-12s %-12s %7d %+11.4f%% %+8.2f"
                  % ("%.1f~%.1f" % (zlo, zhi), lab, n, mu * 100, t))
    print()
    # ══ 2 逐品种 σ 分层
    print("  ── ② ⭐ 按【品种自身 σ 分位】分层 ──")
    sub = [x for x in obs if x["own"] is not None]
    sub.sort(key=lambda x: x["own"])
    q = len(sub) // 5
    print("     %-14s %7s %12s %9s %10s" % ("自身 σ 分位", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 56)
    for k in range(5):
        seg = sub[k * q:(k + 1) * q] if k < 4 else sub[4 * q:]
        ys = [y(x) for x in seg]
        mu, t, n = st(ys)
        win = sum(1 for v in ys if v > 0) / len(ys)
        print("     %-14s %7d %+11.4f%% %+8.2f %9.1f%%"
              % ("第 %d 分位" % (k + 1), n, mu * 100, t, win * 100))
    print()
    # ══ 3 方向 × 波动
    print("  ── ③ ⭐ 方向 × 市场 σ 交互 ──")
    print("     %-14s %-10s %7s %12s %9s" % ("方向", "σ 档", "数量", "净收益", "t"))
    print("     " + "-" * 56)
    for nm, cond in (("做多", lambda x: x["z"] < 0), ("做空", lambda x: x["z"] > 0)):
        sub = [x for x in obs if cond(x) and x["mp"] is not None]
        sub.sort(key=lambda x: x["mp"])
        half = len(sub) // 2
        for lab, seg in (("低 σ", sub[:half]), ("高 σ", sub[half:])):
            if len(seg) < 15:
                continue
            mu, t, n = st([y(x) for x in seg])
            print("     %-14s %-10s %7d %+11.4f%% %+8.2f" % (nm, lab, n, mu * 100, t))
    print()
    # ══ 4 回归比率（⚠ |日段|/|跳空|）
    print("  ── ④ 回归比率（|日段| 除以 |跳空| 即回补效率）──")
    for nm, key in (("市场 σ", "mp"), ("自身 σ", "own")):
        sub = [x for x in obs if x[key] is not None]
        sub.sort(key=lambda x: x[key])
        q = len(sub) // 4
        parts = []
        for k in range(4):
            seg = sub[k * q:(k + 1) * q] if k < 3 else sub[3 * q:]
            ratios = [abs(x["seg"]) / abs(x["gap"]) for x in seg if x["gap"]]
            if len(ratios) < 10:
                continue
            mu, t, n = st(ratios)
            parts.append("Q%d:%.3f(t=%+.1f)" % (k + 1, mu, t))
        print("     ⭐ %s：%s" % (nm, " · ".join(parts)))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【固定 |z| 后市场 σ 仍单调】⇒ ⭐ **机制 B（独立调节变量）⇒ 可用于加权**")
    print("     ⚠ 若【不再单调】⇒ ⚠ **机制 A（只是跳空更大）⇒ 用 |z| 分层就够**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **σ 分位用滚动 252 日**（⚠ 无前视）")
    print("     ② ⚠ **回归比率的 t 未考虑重叠**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
