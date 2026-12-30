# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层2 深度自查：⚠️ 为什么 t=+13.46 vs t=−0.29（⚠️ 逐项对比差异源）。

## ⚠️ 可能的差异源（⚠️ 逐项测）
| # | 差异 | ⚠️ 我的旧脚本 | ⚠️ 新脚本 |
|---|---|---|---|
| **1** | ⭐ 收益类型 | ⚠️ **对数收益** `ln(c/o)` | ⚠️ 简单收益 `c/o−1` |
| **2** | ⭐ 品种名单 | ⚠️ **73 个（含死品种）** | ⚠️ 剔死 + 流动性 |
| **3** | ⭐ σ 窗口 | ⚠️ 20 | 20 |
| **4** | ⭐ 门槛 | ⚠️ \|z\|>2.5 | \|z\|>2.5 |
| **5** | ⭐ 成本 | ⚠️ 2 bps | 2 bps |
⇒ ⭐ **本器逐项对照 · ⭐ 找出是哪一项** ✓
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


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层2 深度自查（⚠ 找 t=+13.46 vs −0.29 的差异源）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms_all = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms_all:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
    mc.close()
    print("  ⭐ 库里品种 = %d" % len(syms_all))
    print()
    # ⭐ 六种组合（⚠️ 逐项）
    combos = [
        ("⚠️ 无过滤 + 对数收益", False, True),
        ("⚠️ 无过滤 + 简单收益", False, False),
        ("⭐ 剔死品种 + 对数收益", "dead", True),
        ("⭐ 剔死品种 + 简单收益", "dead", False),
        ("⭐ 剔死+流动性 + 对数收益", "liq", True),
        ("⭐ 剔死+流动性 + 简单收益", "liq", False),
    ]
    print("  ── ⭐ 逐项对照 ──")
    print("     %-30s %8s %14s %9s %10s" % ("组合", "n", "净收益", "t", "胜率"))
    print("     " + "-" * 76)
    for nm, filt, use_log in combos:
        obs = []
        for s, rows0 in px.items():
            rows = [r for r in rows0 if r[1] and r[2] and r[3]]
            if len(rows) < 300:
                continue
            if filt == "dead" and s in DEAD:
                continue
            if filt == "liq":
                if s in DEAD:
                    continue
                vol = sum(r[3] for r in rows[-250:]) / 250
                if vol < 5000:
                    continue
            gs = [0.0] * len(rows)
            for i in range(1, len(rows)):
                pc = rows[i - 1][2]
                op = rows[i][1]
                if pc:
                    gs[i] = math.log(op / pc) if use_log else (op / pc - 1.0)
            for i in range(21, len(rows)):
                w = gs[i - 20:i]
                mu = sum(w) / len(w)
                sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
                if not sd:
                    continue
                gz = (gs[i] - mu) / sd
                if abs(gz) <= 2.5:
                    continue
                o, c = rows[i][1], rows[i][2]
                if not o or not c:
                    continue
                seg = (math.log(c / o) if use_log else (c / o - 1.0))
                if abs(seg) > 0.15:
                    continue
                obs.append((rows[i][0], s, gz, (-1.0 if gz > 0 else 1.0) * seg - COST))
        ys = [x[3] for x in obs]
        m, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / n if n else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-30s %8d %+13.4f%% %+8.2f %9.1f%% %s"
              % (nm, n, m * 100, t, win * 100, vd))
    print()
    # ⭐ 再测：⚠️ 用【我的旧名单】（⚠️ 24 个 FGOOD）
    GOOD = ["sc", "lu", "fu", "bu", "TA", "PF", "p", "y", "eb", "pg", "OI", "ni",
            "cu", "bc", "ru", "ag", "b", "zn", "CF", "eg", "CY", "al", "RI", "m"]
    print("  ── ⭐ 用我此前的 24 品种名单（⚠ FGOOD）──")
    obs = []
    for s in GOOD:
        if s not in px:
            continue
        rows = [r for r in px[s] if r[1] and r[2] and r[3]]
        if len(rows) < 300:
            continue
        gs = [0.0] * len(rows)
        for i in range(1, len(rows)):
            pc, op = rows[i - 1][2], rows[i][1]
            if pc:
                gs[i] = math.log(op / pc)
        for i in range(21, len(rows)):
            w = gs[i - 20:i]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            gz = (gs[i] - mu) / sd
            if abs(gz) <= 2.5:
                continue
            o, c = rows[i][1], rows[i][2]
            if not o or not c:
                continue
            seg = math.log(c / o)
            if abs(seg) > 0.15:
                continue
            obs.append((rows[i][0], s, gz, (-1.0 if gz > 0 else 1.0) * seg - COST))
    ys = [x[3] for x in obs]
    m, t, n = st(ys)
    win = sum(1 for y in ys if y > 0) / n if n else 0
    print("     ⭐ 24 品种 + 对数收益 + 无流动性过滤：n=%d 净 %+.4f%% · t **%+.2f** · 胜率 %.1f%%"
          % (n, m * 100, t, win * 100))
    byy = collections.defaultdict(list)
    for d, s, gz, y in obs:
        byy[d[:4]].append(y)
    pos = sum(1 for y in sorted(byy) if sum(byy[y]) / len(byy[y]) > 0)
    print("     ⭐ 逐年正：%d/%d" % (pos, len(byy)))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【对数收益 + 无流动性过滤】仍显著 ⇒ ⭐ 差异源 = 流动性过滤")
    print("     ⛔ 若都塌 ⇒ ⛔ **我的层2 结论作废**")
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **本器只测同日口径**（⚠️ 次日口径已证为负）")
    print("     ② ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
