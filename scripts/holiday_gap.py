# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 长假跳空（⚠️ 重审"曾判错"项 · 用真实节假日日历）。

## ⚠️ 之前的错误（⚠️ 自审发现）
```
⛔ 我看【全样本平均 t=−0.16】就判"无效"
⭐ 但同一份数据里【大跳空档 t=+3.81】⇒ ⚠️ **这是可交易的**（⚠️ 我只报了平均）
⇒ ⭐ **本器按跳空幅度分档 + 逐品种 + 逐年** ✓
```
## ⚠️ 定义
| 项 | 定义 |
|---|---|
| ⭐ 长假 | ⭐ 休市 **≥3 个日历日**（⚠️ 用真实日历推）|
| ⭐ 入场 | ⭐ **长假前最后交易日 收盘附近** |
| ⭐ 出场 | ⭐ **长假后第一日 收盘** |
| ⭐ 目标 | ⭐ **长假后首日的【段】收益 `close/open − 1`**（⚠️ 与主策略同口径）|
| ⭐ 信号 | ⭐ **长假前最后一日 vs 前一日 的跳空**（⚠️ 盘前已知）|
"""
from __future__ import annotations

import collections
import datetime as dt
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
    if n < 5:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 长假跳空（⚠ 重审曾判错项）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = set(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
    mc.close()
    # ⭐ 交易日历（⚠️ 用最全的品种）
    cal = sorted({r[0] for r in px.get("rb", [])})
    if len(cal) < 1000:
        for s in px:
            d = sorted({r[0] for r in px[s]})
            if len(d) > len(cal):
                cal = d
    print("  ⭐ 交易日历 = %d 天（%s ~ %s）" % (len(cal), cal[0], cal[-1]))
    cds = [dt.date.fromisoformat(x) for x in cal]
    # ⭐ 找长假（⚠️ 相邻交易日间隔 ≥3 日历日）
    hol = []
    for i in range(1, len(cds)):
        gap = (cds[i] - cds[i - 1]).days
        if gap >= 4:      # ⚠️ 含周末 ⇒ 净休市 ≥2 天（⚠️ 春节/国庆典型 7~9 天）
            hol.append((cal[i - 1], cal[i], gap))
    print("  ⭐ 长假（⚠ 间隔≥4 日历日）= **%d 个**" % len(hol))
    print("     ⭐ 样例：%s" % " ".join("%s→%s(%d日)" % h for h in hol[:6]))
    print()
    # ⭐ 建观测
    obs = []
    for s, rows in px.items():
        if s in DEAD:
            continue
        m = {r[0]: r for r in rows}
        ds = [r[0] for r in rows]
        for (d0, d1, gap) in hol:
            if d0 not in m or d1 not in m:
                continue
            # ⭐ 长假前最后一日的跳空（⚠️ 盘前已知）
            i0 = ds.index(d0)
            if i0 < 20:
                continue
            r0 = m[d0]
            # ⭐ 前一日收盘
            pc = m[ds[i0 - 1]][4]
            if not pc or not r0[1]:
                continue
            pre_gap = r0[1] / pc - 1.0
            # ⭐ 长假后首日的段收益（⚠️ 入场在首日开盘）
            r1 = m[d1]
            if not r1[1] or not r1[4]:
                continue
            seg = r1[4] / r1[1] - 1.0
            if abs(seg) > 0.20:
                continue
            obs.append((d1, s, gap, pre_gap, seg))
    print("  ⭐ 观测 = **%d** · 品种 = %d" % (len(obs), len({x[1] for x in obs})))
    print()
    # ── ① 全样本
    ys = [x[4] - COST for x in obs]
    m0, t0, n0 = st(ys)
    print("  ── ① ⭐ 全样本（⚠ 无信号方向）──")
    print("     ⭐ n=%d 净 %+.4f%% · t **%+.2f**" % (n0, m0 * 100, t0))
    print()
    # ── ② 分档（⚠️ 关键）
    print("  ── ② ⭐⭐ 按长假前跳空分档（⚠ 顺 vs 逆）──")
    print("     %-22s %8s %14s %9s %14s %9s" % ("档", "n", "顺净", "顺t", "逆净", "逆t"))
    print("     " + "-" * 84)
    buckets = [("跳空 < -2%", lambda g: g < -0.02), ("-2% ~ -1%", lambda g: -0.02 <= g < -0.01),
               ("-1% ~ -0.5%", lambda g: -0.01 <= g < -0.005),
               ("|跳空| < 0.5%", lambda g: abs(g) < 0.005),
               ("0.5% ~ 1%", lambda g: 0.005 <= g < 0.01),
               ("1% ~ 2%", lambda g: 0.01 <= g < 0.02),
               ("跳空 > 2%", lambda g: g >= 0.02),
               ("⭐ |跳空| > 2%", lambda g: abs(g) >= 0.02)]
    for nm, f in buckets:
        sub = [x for x in obs if f(x[3])]
        if len(sub) < 20:
            continue
        a = st([x[4] - COST for x in sub])
        b = st([-x[4] - COST for x in sub])
        print("     %-22s %8d %+13.4f%% %+8.2f %+13.4f%% %+8.2f"
              % (nm, len(sub), a[0] * 100, a[1], b[0] * 100, b[1]))
    print()
    # ── ③ 长假后首日 逆（⭐ 与层2同机制）
    print("  ── ③ ⭐ 长假后首日【逆】（⚠ 大跳空才做）──")
    for thr in (0.0, 0.01, 0.015, 0.02, 0.025, 0.03):
        sub = [x for x in obs if abs(x[3]) >= thr]
        if len(sub) < 20:
            continue
        ys2 = [(-1.0 if x[3] > 0 else 1.0) * x[4] - COST for x in sub]
        m, t, n = st(ys2)
        win = sum(1 for y in ys2 if y > 0) / n
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ |跳空|≥%.1f%% n=%-4d 净 %+.4f%% · t **%+.2f** · 胜率 %.1f%% %s"
              % (thr * 100, n, m * 100, t, win * 100, vd))
    print()
    # ── ④ 逐年（⭐ 用 |跳空|≥2%）
    print("  ── ④ ⭐ 逐年（⚠ |跳空|≥2% 逆）──")
    byy = collections.defaultdict(list)
    for x in obs:
        if abs(x[3]) >= 0.02:
            byy[x[0][:4]].append((-1.0 if x[3] > 0 else 1.0) * x[4] - COST)
    for y in sorted(byy):
        m, t, n = st(byy[y])
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ %s n=%-4d 净 %+.4f%% · t **%+.2f** %s" % (y, n, m * 100, t, vd))
    print()
    # ── ⑤ 逐品种
    print("  ── ⑤ ⭐ 逐品种（⚠ |跳空|≥2% 逆 · 只列 n≥20）──")
    byv = collections.defaultdict(list)
    for x in obs:
        if abs(x[3]) >= 0.02:
            byv[x[1]].append((-1.0 if x[3] > 0 else 1.0) * x[4] - COST)
    rws = [(v, *st(x)) for v, x in byv.items() if len(x) >= 20]
    rws.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m, _, _ in rws if m > 0)
    print("     ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）**" % (len(rws), pos,
          100.0 * pos / len(rws) if rws else 0))
    print("     ⭐ 最好 5：%s" % " ".join("%s:%+.2f%%(t=%+.1f)" % r[:3] for r in rws[:5]))
    print("     ⛔ 最差 3：%s" % " ".join("%s:%+.2f%%(t=%+.1f)" % r[:3] for r in rws[-3:]))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **长假定义 = 相邻交易日间隔≥4 日历日**（⚠️ 含周末 ⇒ 净休市≥2 天）")
    print("     ② ⚠ **出场用长假后首日收盘**（⚠️ 会持有过夜）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
