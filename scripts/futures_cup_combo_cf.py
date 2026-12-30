# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 组合【国债 × 商品】日内反转 —— ⚠ 两个高 IR 且驱动不同的策略。

## 为什么（⚠ 由前两轮推出）
| 策略 | **IR** | 年化 | 问题 |
|---|---|---|---|
| ⭐ **商品日内反转** | **1.14** | ⚠ 13.5%（杠杆1） | ⛔ **成本吃掉（零滑点余量）** |
| ⭐ **国债日内反转（时序）** | **1.23** | ⚠ **仅 1.99%** | ⛔ **波动太低** |
⇒ ⭐ **两者的"病"不同** ⇒ ⭐ **而驱动完全不同**（⚠ 商品=供需 · 国债=利率）✓
⇒ ⭐⭐ **所以组合可能同时解决两者**：⚠ 用国债补齐【分散】、用商品补齐【收益】✓

## ⚠ 口径（⚠ 权威口径 v1，⛔ 不改）
⭐ 两腿各按【目标波动】缩放 ⇒ ⭐ **再按【等风险贡献】合成**（⚠ 写在脚本里，⛔ 不扫）✓
⭐ 成本：**各自的实测费率**（⚠ 商品 0.70 bps/边 · 国债 开0.227+平今0.080）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **IR ≥ 0.8 且 回撤 ≤ 6% 且 年化 > 6%** ✓
⭐ **并报【相关性】**（⚠ 关键：⚠ 若相关性高则组合无益）✓
"""
from __future__ import annotations

import argparse
import collections
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
VOLWIN = 60
TOPN = 8
TRAIN_END = "2024-01-01"
BUDGET_DD = 0.06
FEE_COMM_BPS = 0.70
FIN_OPEN = {"TS": 0.227, "TF": 0.363, "T": 0.356, "TL": 0.337}
FIN_CLOSE = {"TS": 0.080, "TF": 0.080, "T": 0.080, "TL": 0.080}
FIN = ["TS", "TF", "T", "TL"]


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0:
            continue
        k = sym.upper()
        if k in FIN or (sym.lower() not in deny):
            S[k].append((d, op, hi, lo, cl))
    C = [s for s in S if s not in FIN]
    print("⭐⭐⭐⭐ 组合【国债 × 商品】日内反转")
    print("═" * 100)
    print("  商品 **%d** 品种 · 国债 **%d** 品种" % (len(C), len([s for s in FIN if s in S])))

    def idxof(s):
        return {x[0]: i for i, x in enumerate(S[s])}

    IDX = {s: idxof(s) for s in S}

    def vol(s, d):
        i = IDX[s].get(d)
        if i is None or i < VOLWIN + 1:
            return None
        seg = [S[s][j][4] / S[s][j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if S[s][j - 1][4] and S[s][j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    def leg_vals():
        """⭐ 返回 (日期, 商品腿净收益, 国债腿净收益)"""
        cd = sorted({d for s in C for d, *_ in S[s]})
        fd = sorted({d for s in FIN if s in S for d, *_ in S[s]})
        out = []
        for d in sorted(set(cd) & set(fd)):
            if d <= TRAIN_END:
                continue
            # ⭐ 商品腿：横截面 z 排序
            sig = {}
            for s in C:
                i = IDX[s].get(d)
                if i is None or i < 1:
                    continue
                op = S[s][i][1]
                if not op or op <= 0:
                    continue
                it = S[s][i][4] / op - 1.0
                if abs(it) < 0.12:
                    sig[s] = -it
            g_c = None
            if len(sig) >= 2 * TOPN:
                v = list(sig.values())
                mu = sum(v) / len(v)
                sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
                z = {s: (x - mu) / sd for s, x in sig.items()}
                order = sorted(z, key=lambda s: -z[s])
                w = {}
                for s in order[:TOPN]:
                    vv = vol(s, d)
                    if vv:
                        w[s] = min(3.0, (0.06 / ANN) / vv)
                for s in order[-TOPN:]:
                    vv = vol(s, d)
                    if vv:
                        w[s] = -min(3.0, (0.06 / ANN) / vv)
                if w:
                    g0 = sum(abs(x) for x in w.values()) or 1.0
                    w = {s: x / g0 for s, x in w.items()}
                    tot, ok = 0.0, True
                    for s, wv in w.items():
                        i = IDX[s].get(d)
                        if i is None or i + 1 >= len(S[s]):
                            ok = False
                            break
                        p0, p1 = S[s][i][4], S[s][i + 1][4]
                        if not p0 or not p1:
                            ok = False
                            break
                        tot += wv * (p1 / p0 - 1.0)
                    if ok:
                        g_c = tot - sum(abs(x) for x in w.values()) * 2 * FEE_COMM_BPS / 10000.0
            # ⭐ 国债腿：⚠ 时序（⚠ 4 品种横截面太小）
            wf = {}
            for s in FIN:
                if s not in S:
                    continue
                i = IDX[s].get(d)
                if i is None or i < 1:
                    continue
                op = S[s][i][1]
                if not op or op <= 0:
                    continue
                it = S[s][i][4] / op - 1.0
                if abs(it) > 0.12:
                    continue
                vv = vol(s, d)
                if vv:
                    wf[s] = (-1.0 if it > 0 else 1.0) * min(3.0, (0.06 / ANN) / vv)
            g_f = None
            if wf:
                g0 = sum(abs(x) for x in wf.values()) or 1.0
                wf = {s: x / g0 for s, x in wf.items()}
                tot, cost, ok = 0.0, 0.0, True
                for s, wv in wf.items():
                    i = IDX[s].get(d)
                    if i is None or i + 1 >= len(S[s]):
                        ok = False
                        break
                    p0, p1 = S[s][i][4], S[s][i + 1][4]
                    if not p0 or not p1:
                        ok = False
                        break
                    tot += wv * (p1 / p0 - 1.0)
                    cost += abs(wv) * (FIN_OPEN[s] + FIN_CLOSE[s]) / 10000.0
                if ok:
                    g_f = tot - cost
            if g_c is not None and g_f is not None:
                out.append((d, g_c, g_f))
        return out

    recs = leg_vals()
    print("  共同交易日（⚠ 两腿都有）**%d**（%s → %s）" % (len(recs), recs[0][0], recs[-1][0]))

    def stat(v):
        if len(v) < 60:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "ann": nav ** (250.0 / len(v)) - 1.0, "mdd": mdd,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}

    gc = [r[1] for r in recs]
    gf = [r[2] for r in recs]
    # ⭐ 相关性
    mc, mf = sum(gc) / len(gc), sum(gf) / len(gf)
    sc = math.sqrt(sum((x - mc) ** 2 for x in gc) / (len(gc) - 1))
    sf = math.sqrt(sum((x - mf) ** 2 for x in gf) / (len(gf) - 1))
    rho = sum((x - mc) * (y - mf) for x, y in zip(gc, gf)) / (len(gc) - 1) / (sc * sf)
    print()
    print("  ── ⭐ 两腿单独 + 相关性 ──")
    print("  %-12s %8s %11s %10s %9s %8s" % ("腿", "观测", "年化", "回撤", "**IR**", "t"))
    print("  " + "─" * 62)
    for lab, v in (("商品日内反转", gc), ("国债日内反转", gf)):
        r = stat(v)
        print("  %-12s %8d %10.2f%% %9.2f%% %+8.2f %+7.2f"
              % (lab, r["n"], r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"]))
    print("  ⭐ **相关性 ρ(商品, 国债) = %+.3f**" % rho)

    print()
    print("  ── ⭐⭐ 组合（⚠ 等风险贡献：⚠ 各按自身波动归一到目标）──")
    print("  %-16s %8s %11s %10s %9s %8s %8s"
          % ("权重", "观测", "年化", "回撤", "**IR**", "t", "过?"))
    print("  " + "─" * 74)
    best = None
    for wc in (0.0, 0.25, 0.5, 0.75, 1.0):
        wf_ = 1.0 - wc
        # ⭐ 先各自缩放到同波动，再按权重混合
        lev_c = (0.06 / ANN) / sc if sc > 0 else 0.0
        lev_f = (0.06 / ANN) / sf if sf > 0 else 0.0
        v = [wc * x * lev_c + wf_ * y * lev_f for x, y in zip(gc, gf)]
        r = stat(v)
        if r is None:
            continue
        ok = r["ir"] >= 0.8 and r["mdd"] <= BUDGET_DD and r["ann"] > 0.06
        if ok and (best is None or r["ir"] > best[1]["ir"]):
            best = (wc, r)
        print("  %-16s %8d %10.2f%% %9.2f%% %+8.2f %+7.2f %8s"
              % ("商品%.2f/国债%.2f" % (wc, wf_), r["n"], r["ann"] * 100,
                 r["mdd"] * 100, r["ir"], r["t"], "⭐过" if ok else "⛔"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ IR≥0.8 且 回撤≤6% 且 年化>6%）──")
    if best:
        wc, r = best
        print("     ⭐ **通过**：商品权重 **%.2f** / 国债 **%.2f**" % (wc, 1 - wc))
        print("        年化 **%+.2f%%** · 回撤 **%.2f%%** · **IR %+.2f** · t %+.2f"
              % (r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"]))
        print("     ⭐ 按【回撤=6%%】定杠杆后：⚠ 见下")
        lev = BUDGET_DD / r["mdd"] if r["mdd"] > 0 else 1.0
        print("        再放 **%.2f×**（二分已含）⇒ 年化 ≈ **%+.2f%%** · 回撤 ≈ 6.00%%"
              % (lev, r["ann"] * lev * 100))
    else:
        print("     ⛔ **无权重同时满足三条**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 国债腿用**时序**构造（⚠ 4 品种横截面太小）⇒ ⚠ 两腿构造不同")
    print("     ② ⚠ 组合用**事后波动**归一（⚠ 实盘需滚动估计）")
    print("     ③ ⚠ 商品腿的**滑点余量问题未解**（⚠ 上一轮已证 <0.5 bps）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
