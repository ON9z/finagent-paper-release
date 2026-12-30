# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 板块相对强弱【修正版】（⚠️ 修掉我自己的重言式）。

## ⛔ 我上一版的重言式（⚠️ 必须照实记录）
```
⛔ 信号 = 品种(日段,t) − 板块均值(日段,t)     ← ⚠️ 分子含目标本身
⛔ 目标 = 品种(日段,t)
⇒ 共享项 ⇒ t=+85~+112 ⛔ 是【重言式】· ⛔ 不是发现
```
## ⭐ 修正（⚠️ 两道）
| # | 修法 |
|---|---|
| **1** | ⭐ **信号用 `t−1` 的相对强弱**（⚠️ 严格前视）|
| **2** | ⭐ **板块均值【剔除自身】**（⚠️ 去掉共享项）|
| **3** | ⭐ **目标用 `t` 的日段**（⚠️ 但入场在 `t` 开盘 ⇒ ⚠️ 仍可执行）|
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
PLATES = {
    "有色": ["cu", "al", "zn", "ni", "sn", "pb", "ss", "ao", "bc"],
    "黑色": ["rb", "hc", "i", "j", "jm", "SF", "SM"],
    "能化": ["sc", "fu", "bu", "lu", "TA", "PF", "eg", "pp", "l", "v", "MA",
           "FG", "SA", "eb", "pg", "ru", "sp", "UR"],
    "农产品": ["m", "y", "p", "OI", "RM", "CF", "SR", "c", "cs", "a", "b",
            "AP", "CJ", "jd", "lh"],
    "贵金属": ["au", "ag"],
}


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 板块相对强弱【修正版】（⚠ 修重言式）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = set(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    mc.close()
    # ⭐ 预计算每品种每日段
    seg = {}
    for s, m in px.items():
        seg[s] = {}
        for d, (o, c) in m.items():
            if o and c:
                v = c / o - 1.0
                if abs(v) <= 0.20:
                    seg[s][d] = v
    print("  ── ⭐ 修正版：信号用 t−1 相对强弱 · 板块均值剔自身 · 目标 t 日段 ──")
    print("     %-8s %-18s %8s %14s %9s %10s" % ("板块", "方向", "n", "净收益", "t", "胜率"))
    print("     " + "-" * 76)
    for pn, vs in PLATES.items():
        have = [v for v in vs if v in seg and v not in DEAD]
        if len(have) < 3:
            continue
        # ⭐ 建 obs：⭐ rel(t−1) ⇒ seg(t)
        obs = []
        # ⭐ 先算每日板块均值（剔自身 ⇒ 每个品种单独算）
        for v in have:
            ds = sorted(seg[v])
            others = [x for x in have if x != v]
            for i in range(1, len(ds)):
                d0 = ds[i - 1]
                d1 = ds[i]
                # ⭐ t−1 的自身段
                s0 = seg[v].get(d0)
                if s0 is None:
                    continue
                # ⭐ t−1 的板块均值（⚠️ 剔除自身）
                oth = [seg[x].get(d0) for x in others]
                oth = [x for x in oth if x is not None]
                if len(oth) < 2:
                    continue
                plat0 = sum(oth) / len(oth)
                rel0 = s0 - plat0              # ⭐ 信号（⚠️ 严格 t−1）
                # ⭐ 目标：⭐ t 日段
                s1 = seg[v].get(d1)
                if s1 is None:
                    continue
                obs.append((d1, v, rel0, s1))
        if len(obs) < 300:
            continue
        for nm, f in (("顺(强者更强)", lambda r, s: (1.0 if r > 0 else -1.0) * s),
                      ("逆(强者回落)", lambda r, s: (-1.0 if r > 0 else 1.0) * s)):
            ys = [f(r, s) - COST for _, _, r, s in obs]
            m, t, n = st(ys)
            win = sum(1 for y in ys if y > 0) / n
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("     %-8s %-18s %8d %+13.4f%% %+8.2f %9.1f%% %s"
                  % (pn, nm, n, m * 100, t, win * 100, vd))
    print()
    # ⭐ 同时测：⭐ 全市场层面的相对强弱（⚠️ 剔自身）
    print("  ── ⭐ 全市场相对强弱（⚠ 剔自身 · 严格 t−1）──")
    allv = [v for v in seg if v not in DEAD and len(seg[v]) > 500]
    obs = []
    for v in allv:
        ds = sorted(seg[v])
        for i in range(1, len(ds)):
            d0, d1 = ds[i - 1], ds[i]
            s0 = seg[v].get(d0)
            s1 = seg[v].get(d1)
            if s0 is None or s1 is None:
                continue
            # ⚠️ 用【全市场】均值剔自身（⚠️ 采样 100 个以省时）
            oth = [seg[x].get(d0) for x in allv[:120] if x != v]
            oth = [x for x in oth if x is not None]
            if len(oth) < 20:
                continue
            rel0 = s0 - sum(oth) / len(oth)
            obs.append((d1, v, rel0, s1))
    print("     ⭐ n=%d · 品种=%d" % (len(obs), len({x[1] for x in obs})))
    for nm, f in (("顺(强者更强)", lambda r, s: (1.0 if r > 0 else -1.0) * s),
                  ("逆(强者回落)", lambda r, s: (-1.0 if r > 0 else 1.0) * s)):
        ys = [f(r, s) - COST for _, _, r, s in obs]
        m, t, n = st(ys)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-16s n=%-6d 净 %+.4f%% · t **%+.2f** %s" % (nm, n, m * 100, t, vd))
    print()
    # ⭐ 分档（⚠️ 看单调性）
    print("  ── ⭐ 全市场相对强弱【逆】分档（⚠ 看单调性）──")
    for thr in (0.0, 0.005, 0.010, 0.015, 0.020):
        sub = [x for x in obs if abs(x[2]) >= thr]
        if len(sub) < 50:
            continue
        ys = [(-1.0 if r > 0 else 1.0) * s - COST for _, _, r, s in sub]
        m, t, n = st(ys)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ |相对强弱|≥%.1f%% n=%-6d 净 %+.4f%% · t **%+.2f** %s"
              % (thr * 100, n, m * 100, t, vd))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⭐ **本版已修重言式**（⚠️ 上一版 t=+85~112 作废）")
    print("     ② ⚠ **板块均值只含我列出的品种**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
