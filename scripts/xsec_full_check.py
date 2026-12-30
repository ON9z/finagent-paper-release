# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 横截面因子：层3 同款全套检验（⚠️ 纪律⑤ 同一把尺子）。

## ⚠️ 为什么（⚠️ 我只给层3 做了这些）
| 检验 | 层3 | ⚠️ 横截面 |
|---|---|---|
| 置换 Reality Check | ✅ p=0.0050 | ⛔ **没做** |
| A1 换月污染 | ✅ t→19.81 | ⛔ **没做** |
| A10 涨跌停 | ✅ t→20.17 | ⛔ **没做** |
| A5 分层（t−1 滚动）| ✅ 单调 | ⛔ **没做** |
| A8 极端日 | ✅ t→26.53 | ⛔ **没做** |
⇒ ⭐ **本器补齐**（⚠️ 否则我就是双标）✓
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def sharpe(xs: list) -> float:
    n = len(xs)
    if n < 20:
        return 0.0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m / sd * math.sqrt(244)) if sd else 0.0


def main() -> int:
    print("⭐⭐⭐⭐⭐ 横截面因子：层3 同款全套检验")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol, oi = {}, {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    print("  ⭐ 过纪律品种 = %d" % len(keep))
    # ⭐ 建面板（⚠️ 带 换月/涨跌停 标记）
    P = {}
    for s in keep:
        rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
        d = {}
        for i in range(len(rows)):
            td, o, h, l, c, v, o_ = rows[i]
            roll = False
            if i > 0 and rows[i - 1][6] and o_:
                if abs(o_ - rows[i - 1][6]) / rows[i - 1][6] > 0.20:
                    roll = True
            if i > 0 and rows[i - 1][4] and abs(o / rows[i - 1][4] - 1.0) > 0.04:
                roll = True
            rng = h - l
            limit = bool(rng > 0 and ((o - l) / rng < 0.02 or (h - o) / rng < 0.02))
            d[td] = (o, c, roll, limit)
        P[s] = d
    days = sorted({d for s in keep for d in P[s]})
    print("  ⭐ 交易日 = %d" % len(days))
    # ⭐ 建【日 → 候选】表
    panels = []
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        row = []
        for s in keep:
            a, b = P[s].get(d0), P[s].get(d1)
            if not a or not b:
                continue
            if not a[0] or not a[1] or not b[0] or not b[1]:
                continue
            s0 = a[1] / a[0] - 1.0
            s1 = b[1] / b[0] - 1.0
            if abs(s0) > 0.20 or abs(s1) > 0.20:
                continue
            row.append((s, s0, s1, b[2], b[3]))
        if len(row) < 8:
            continue
        avg = sum(x[1] for x in row) / len(row)
        panels.append((d1, [(s, s0 - avg, s1, rl, lm) for s, s0, s1, rl, lm in row]))
    print("  ⭐ 有效交易日 = %d" % len(panels))
    print()

    def series(K, thr, skip_roll=False, skip_limit=False):
        """⭐ 每日取 |rel| 最大的 K 个（⚠️ 且 ≥thr）· 逆方向"""
        out = []
        for d, row in panels:
            rk = sorted(row, key=lambda x: -abs(x[1]))[:K]
            ys = []
            for s, r, s1, rl, lm in rk:
                if abs(r) < thr:
                    continue
                if skip_roll and rl:
                    continue
                if skip_limit and lm:
                    continue
                ys.append((-1.0 if r > 0 else 1.0) * s1 - COST)
            if ys:
                out.append((d, sum(ys) / len(ys)))
        return out
    # ══ ① 基准
    print("  ── ① ⭐ 基准（⚠ 五个 K × 三个阈值）──")
    print("     %-18s %8s %14s %9s %10s" % ("配置", "日数", "日均", "t", "SR"))
    print("     " + "-" * 62)
    base = {}
    for K in (3, 5, 7, 10, 20):
        for thr in (0.0, 0.01, 0.02):
            ser = [y for _, y in series(K, thr)]
            m, t, n = tstat(ser)
            base[(K, thr)] = (m, t, n, sharpe(ser))
            print("     K=%-3d thr=%.2f %8d %+13.4f%% %+8.2f %+9.2f"
                  % (K, thr, n, m * 100, t, sharpe(ser)))
    print()
    # ══ ② A1 + A10
    print("  ── ② ⭐ A1 换月 + A10 涨跌停（⚠ K=5 thr=0.02）──")
    for nm, kr, kl in (("基准", False, False), ("剔换月", True, False),
                       ("剔涨跌停", False, True), ("⭐ 同时剔", True, True)):
        ser = [y for _, y in series(5, 0.02, kr, kl)]
        m, t, n = tstat(ser)
        print("     %-12s 日数=%-5d 日均 %+.4f%% · t=**%+.2f**" % (nm, n, m * 100, t))
    print()
    # ══ ③ 置换 Reality Check
    print("  ── ③ ⭐⭐ 置换 Reality Check（⚠ 打乱 rel 的品种配对 · 200 次）──")
    real_best = max(base.values(), key=lambda x: x[3])
    real_sr = real_best[3]
    print("     ⭐ 真实最优 SR = **%+.2f**" % real_sr)
    rng = random.Random(20261009)
    null = []
    for _ in range(200):
        # ⭐ 每日打乱 rel 与 (s1,roll,limit) 的配对
        shuf = []
        for d, row in panels:
            rels = [x[1] for x in row]
            rng.shuffle(rels)
            shuf.append((d, [(row[i][0], rels[i], row[i][2], row[i][3], row[i][4])
                             for i in range(len(row))]))
        mx = -9e9
        for K in (3, 5, 7, 10, 20):
            for thr in (0.0, 0.01, 0.02):
                ser = []
                for d, row in shuf:
                    rk = sorted(row, key=lambda x: -abs(x[1]))[:K]
                    ys = [(-1.0 if r > 0 else 1.0) * s1 - COST
                          for s, r, s1, rl, lm in rk if abs(r) >= thr]
                    if ys:
                        ser.append(sum(ys) / len(ys))
                mx = max(mx, sharpe(ser))
        null.append(mx)
    null.sort()
    ge = sum(1 for x in null if x >= real_sr)
    p = (ge + 1) / 201
    print("     ⭐ 置换最大 SR：范围 %+.2f~%+.2f · 中位 **%+.2f** · 95 分位 %+.2f"
          % (null[0], null[-1], null[len(null) // 2], null[int(0.95 * len(null))]))
    print("     ⭐ **Reality Check p = %.4f**（%d/200）⇒ %s"
          % (p, ge, "⭐⭐ **过**" if p < 0.01 else ("⚠ 边缘" if p < 0.05 else "⛔ **不过**")))
    print()
    # ══ ④ A8 极端日
    print("  ── ④ ⭐ A8 极端日（⚠ K=5 thr=0.02）──")
    ser = sorted([y for _, y in series(5, 0.02)])
    m0, t0, n0 = tstat(ser)
    k1 = max(1, int(0.01 * len(ser)))
    m1, t1, n1 = tstat(ser[k1:-k1])
    k5 = max(1, int(0.05 * len(ser)))
    m2, t2, n2 = tstat(ser[k5:-k5])
    print("     ⭐ 原始 %+.4f%% t=%+.2f ｜ 剔 1%% %+.4f%% t=%+.2f ｜ 剔 5%% %+.4f%% t=%+.2f"
          % (m0 * 100, t0, m1 * 100, t1, m2 * 100, t2))
    print()
    # ══ ⑤ A5 分层（⚠️ t−1 滚动流动性）
    print("  ── ⑤ ⭐ A5 分层（⚠ 用 t−1 的 250 日滚动成交均量）──")
    rollv = {}
    for s in keep:
        cum, ssum, out = collections.deque(), 0.0, {}
        for r in px[s]:
            v = r[5] or 0
            cum.append(v)
            ssum += v
            if len(cum) > 250:
                ssum -= cum.popleft()
            out[r[0]] = ssum / len(cum) if cum else 0.0
        rollv[s] = out
    # ⭐ 逐日：⚠️ 按【前一日】的滚动量给品种排名
    tier_ser = collections.defaultdict(list)
    for d, row in panels:
        prev = None
        for i, dd in enumerate(days):
            if dd == d:
                prev = days[i - 1] if i > 0 else None
                break
        if prev is None:
            continue
        have = [(s, rollv[s].get(prev, 0), r, s1) for s, r, s1, rl, lm in row]
        have = [x for x in have if x[1] > 0]
        if len(have) < 6:
            continue
        have.sort(key=lambda x: -x[1])
        n3 = len(have) // 3
        for k, (s, rv, r, s1) in enumerate(have):
            if abs(r) < 0.02:
                continue
            tier = "高" if k < n3 else ("中" if k < 2 * n3 else "低")
            tier_ser[tier].append((-1.0 if r > 0 else 1.0) * s1 - COST)
    first = True
    for t_ in ("高", "中", "低"):
        m, tt, n = tstat(tier_ser[t_])
        print("     %s流动 n=%-6d 每笔 %+.4f%% · t=%+.2f" % (t_, n, m * 100, tt))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 置换 p = %.4f ⇒ %s" % (p, "⭐⭐ 过" if p < 0.01 else
                                          ("⚠ 边缘" if p < 0.05 else "⛔ 不过")))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **置换打乱 rel 与收益的配对**（⚠️ 保留当日横截面结构）")
    print("     ② ⚠ **K 与阈值网格 = 15 个配置**（⚠️ 已含在校正中）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
