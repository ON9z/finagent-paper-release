# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 三因子组合回测（⚠️ 层2 σ跳空 + 层3 外盘 + ⭐新 横截面逆）。

## ⚠️ 三个因子（⚠️ 机制正交）
| 因子 | 机制 | 方向 | 已验证 |
|---|---|---|---|
| ⭐ **层2** | ⭐ **单品种**跳空 σ 归一 | 反转 | t=+13~19 |
| ⭐ **层3** | ⭐ **跨市场**（CL→国内）| 趋势 | t=+17~24 |
| ⭐⭐ **新** | ⭐ **品种间**相对强弱 | 反转 | t=+2.4~3.2 |

## ⚠️ 本器测
① ⭐ **各自独立**（⚠️ 基准）
② ⭐ **两两组合**（⚠️ 相关性）
③ ⭐ **三因子同时**（⚠️ 叠加）
④ ⭐ **相关性矩阵**（⚠️ 判断是否真的正交）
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
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def corr(a: list, b: list) -> float:
    n = min(len(a), len(b))
    if n < 20:
        return 0.0
    a, b = a[:n], b[:n]
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if not va or not vb:
        return 0.0
    return sum((a[i] - ma) * (b[i] - mb) for i in range(n)) / math.sqrt(va * vb)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 三因子组合回测")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    syms = [s for s in syms if s not in DEAD]
    px = {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    mc.close()
    days = sorted({d for s in syms for d in px[s]})
    print("  ⭐ 交易日 = %d · 品种 = %d" % (len(days), len(syms)))
    # ⭐ 外盘
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print()
    # ⭐ 逐日逐品种建三个因子的收益（⚠️ 严格前视）
    rec = []
    for i in range(21, len(days)):
        d0, d1 = days[i - 1], days[i]
        row = []
        for s in syms:
            a, b = px[s].get(d0), px[s].get(d1)
            if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                continue
            s0 = a[1] / a[0] - 1.0
            s1 = b[1] / b[0] - 1.0
            if abs(s0) > 0.20 or abs(s1) > 0.20:
                continue
            row.append((s, s0, s1))
        if len(row) < 8:
            continue
        avg = sum(x[1] for x in row) / len(row)
        # ⭐ 外盘（⚠️ 日历日 ≤ d0）
        cand = [x for x in cds if x <= d0]
        fr = cl[cand[-1]] if cand else 0.0
        for s, s0, s1 in row:
            # ⭐ 层2：σ归一跳空（⚠️ 用 d0 的跳空 ⇒ 目标 d1 日段？⚠️ 不 —— 层2 是 d0 当天）
            #     ⭐ 这里统一口径：⭐ 信号在 d0 收盘后可得 ⇒ 目标 d1 日段
            rows = px[s]
            hist = sorted(rows)
            idx = hist.index(d0) if d0 in rows else -1
            if idx < 21:
                continue
            g = []
            for k in range(idx - 20, idx + 1):
                if k < 1:
                    continue
                # ⚠️ px[s] 存的是 (open, close)
                pc = rows[hist[k - 1]][1]
                op = rows[hist[k]][0]
                if pc and op:
                    g.append(op / pc - 1.0)
            if len(g) < 15:
                continue
            mu = sum(g) / len(g)
            sd = math.sqrt(sum((x - mu) ** 2 for x in g) / (len(g) - 1))
            if not sd:
                continue
            gz = (g[-1] - mu) / sd
            rec.append(dict(d=d1, s=s, s1=s1, rel=s0 - avg, fr=fr, gz=gz))
    print("  ⭐ 记录 = **%d**" % len(rec))
    byday = collections.defaultdict(list)
    for x in rec:
        byday[x["d"]].append(x)
    print("  ⭐ 有效交易日 = %d" % len(byday))
    print()
    # ⭐ 定义三个策略的（⚠️ 每日）收益序列
    def p_gap(x):
        return (-1.0 if x["gz"] > 2.5 else (1.0 if x["gz"] < -2.5 else 0.0)) * x["s1"] - \
               (COST if abs(x["gz"]) > 2.5 else 0.0)

    def p_fx(x):
        return (0.0 if abs(x["fr"]) < 0.01 else (1.0 if x["fr"] > 0 else -1.0) * x["s1"]) - \
               (COST if abs(x["fr"]) >= 0.01 else 0.0)

    def p_xs(x, thr=0.02):
        return 0.0   # ⚠️ 横截面需排序 ⇒ 单独算
    # ⭐ 逐日
    seqs = {"层2 跳空σ": [], "层3 外盘": [], "新 横截面逆(K=5)": []}
    both23 = []
    allthree = []
    for d in sorted(byday):
        rs = byday[d]
        # ⭐ 层2
        g2 = [p_gap(x) for x in rs if abs(x["gz"]) > 2.5]
        v2 = sum(g2) / len(g2) if g2 else 0.0
        # ⭐ 层3
        f3 = [p_fx(x) for x in rs if abs(x["fr"]) >= 0.01]
        v3 = sum(f3) / len(f3) if f3 else 0.0
        # ⭐ 横截面（⚠️ 取最极端 5 个）
        rk = sorted(rs, key=lambda x: -abs(x["rel"]))[:5]
        x5 = [((-1.0 if x["rel"] > 0 else 1.0) * x["s1"] - COST) for x in rk
              if abs(x["rel"]) >= 0.02]
        v5 = sum(x5) / len(x5) if x5 else 0.0
        seqs["层2 跳空σ"].append(v2)
        seqs["层3 外盘"].append(v3)
        seqs["新 横截面逆(K=5)"].append(v5)
        both23.append(v2 + v3)
        allthree.append(v2 + v3 + v5)
    print("  ── ① ⭐ 各自（⚠ 日均 · 按日序列）──")
    for k in seqs:
        m, t, n = st(seqs[k])
        pos = sum(1 for x in seqs[k] if x > 0)
        print("     ⭐ %-22s 日均 %+.4f%% · t **%+.2f** · 正日 %d/%d"
              % (k, m * 100, t, pos, n))
    print()
    print("  ── ② ⭐ 组合 ──")
    m23, t23, n23 = st(both23)
    ma, ta, na = st(allthree)
    print("     ⭐ 层2+层3           日均 %+.4f%% · t **%+.2f**" % (m23 * 100, t23))
    print("     ⭐ 层2+层3+横截面      日均 %+.4f%% · t **%+.2f**" % (ma * 100, ta))
    print()
    print("  ── ③ ⭐ 相关性矩阵（⚠ 判断是否正交）──")
    ks = list(seqs)
    print("     %-22s %s" % ("", " ".join("%10s" % k[:8] for k in ks)))
    for a in ks:
        row = []
        for b in ks:
            row.append("%10.3f" % corr(seqs[a], seqs[b]))
        print("     %-22s %s" % (a[:22], " ".join(row)))
    print()
    print("  ── ④ ⭐ 分段（⚠ 组合）──")
    ds_sorted = sorted(byday)
    byy = collections.defaultdict(list)
    for i, d in enumerate(ds_sorted):
        byy[d[:4]].append(allthree[i])
    for y in sorted(byy):
        m, t, n = st(byy[y])
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ %s n=%-4d 日均 %+.4f%% · t **%+.2f** %s" % (y, n, m * 100, t, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 三因子组合 日均 **%+.4f%%** ⇒ ⭐ **60 交易日 ≈ %+.2f%%**"
          % (ma * 100, ma * 60 * 100))
    print("     ⭐ 对比 层2+层3：日均 %+.4f%% ⇒ 60 日 ≈ %+.2f%%"
          % (m23 * 100, m23 * 60 * 100))
    print("     ⭐ 新因子的【增量】：%+.4f%%/日" % ((ma - m23) * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **三个策略都按 1 单位/品种**（⚠️ 未做风险预算）")
    print("     ② ⚠ **层2/层3 的触发频率不同** ⇒ ⚠️ 需归一")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
