# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 执行可实现性：⭐ "开盘价限价单"会成交吗？

## 为什么（⚠ 决定"能不能做"）
⭐ 信号 `gap_z` 需要 **21:00 夜盘开盘价** ⇒ ⭐ 而平台 `--price` 是 **GFD 限价单** ⇒
⭐⭐ **所以可行方案 = 【开盘后立刻挂"开盘价"的限价单，当日有效】** ✓
⚠️ **但必须检验**：⭐ **这个价格【真的会成交】吗？**

## ⚠ 检验（⚠ 用日线的 high/low · 无前视）
```
⭐ 做多（跳空为负 ⇒ 反转做多）⇒ 挂【开盘价】买单
   ⇒ ⭐ 若当日 low ≤ 开盘价 ⇒ ⭐ **会成交**（⚠ 开盘后回落触及）
⭐ 做空（跳空为正 ⇒ 反转做空）⇒ 挂【开盘价】卖单
   ⇒ ⭐ 若当日 high ≥ 开盘价 ⇒ ⭐ **会成交**
```
⚠️ **注意**：⭐ **开盘价本身就是交易价** ⇒ ⚠️ **问题是【我能否在开盘瞬间拿到它】** ⇒
⭐⭐ **所以本检验测的是"事后回落/反弹触及开盘价"的比例**（⚠ 保守估计）✓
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
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 500 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    print("⭐⭐⭐⭐⭐ 执行可实现性：开盘价限价单会成交吗？")
    print("═" * 104)
    print("  ⭐ symbol 数 = **%d** · 阈值 |z| > %.1f" % (len(syms), THR))
    obs = []
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, high, low, close, volume FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        recs, rets, vols = [], [], []
        prev = None
        for d, o, h, l, c, v in rows:
            if c and prev:
                rets.append(c / prev - 1.0)
                recs.append((d, o, h, l, c, prev))
                vols.append(v)
            prev = c if c else prev
        for i in range(21, len(recs)):
            d, o, h, l, c, pc = recs[i]
            w = rets[i - 20:i]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd or not o or not pc or not h or not l:
                continue
            gap = o / pc - 1.0
            seg = c / o - 1.0
            if abs(gap) > 0.10 or abs(seg) > 0.12:
                continue
            z = gap / sd
            if abs(z) > 8 or abs(z) <= THR:
                continue
            hist = [x for x in vols[max(0, i - 20):i] if x]
            vr = (vols[i] / (sum(hist) / len(hist))) if (hist and vols[i]) else None
            if vr is not None and vr < 0.5:
                continue
            side = -1.0 if gap > 0 else 1.0
            # ⭐ 限价单会否成交
            filled = (l <= o) if side > 0 else (h >= o)
            # ⭐ 若未成交，保守假设【不交易】（不赚不亏）
            pnl = (side * seg - COST) if filled else 0.0
            obs.append((d, gap, seg, z, s, filled, pnl, o, h, l, c))
    print("  ⭐ 观测（⚠ 已剔换月）**%d**" % len(obs))
    print()
    # ⭐ ① 成交率
    print("  ── ① ⭐ 开盘价限价单的成交率 ──")
    f = sum(1 for x in obs if x[5])
    print("     ⭐ 成交 **%d / %d = %.1f%%**" % (f, len(obs), 100.0 * f / len(obs)))
    print()
    # ⭐ ② 对照收益
    print("  ── ② ⭐ 收益对照（⚠ 三种口径）──")
    print("     %-24s %8s %12s %9s %10s %s"
          % ("口径", "数量", "净收益", "t", "胜率", "判定"))
    print("     " + "-" * 72)
    for nm, sel in (("理想：全部成交", lambda x: True),
                    ("⭐ 限价单：成交才做", lambda x: x[5]),
                    ("⚠ 限价单：未成交记 0", lambda x: True)):
        ys = [x[6] if nm.startswith("⚠") else (x[6] if x[5] else None) for x in obs if sel(x)]
        ys = [y for y in ys if y is not None]
        mu, t, n = tstat(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "⛔")
        print("     %-24s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (nm, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ ③ 按年份（⚠ 近期关键）
    print("  ── ③ ⭐ 按年份（⚠ 用限价单成交才做的口径）──")
    byy = collections.defaultdict(list)
    for x in obs:
        if x[5]:
            byy[x[0][:4]].append(x[6])
    print("     %-8s %7s %12s %9s %10s" % ("年", "成交数", "净收益", "t", "成交率"))
    print("     " + "-" * 52)
    for y in sorted(byy):
        ys = byy[y]
        mu, t, n = tstat(ys)
        tot = sum(1 for x in obs if x[0][:4] == y)
        print("     %-8s %7d %+11.4f%% %+8.2f %9.1f%%"
              % (y, n, mu * 100, t, 100.0 * n / tot if tot else 0))
    print()
    # ⭐ ④ 按极端度
    print("  ── ④ ⭐ 按 |z| 档（⚠ 看成交率与收益是否随极端度提高）──")
    print("     %-12s %7s %10s %12s %9s" % ("|z| 区间", "样本", "成交率", "净收益", "t"))
    print("     " + "-" * 56)
    for lo, hi in ((2.0, 2.5), (2.5, 3.0), (3.0, 4.0), (4.0, 99)):
        sub = [x for x in obs if lo < abs(x[3]) <= hi]
        if len(sub) < 20:
            continue
        fr = sum(1 for x in sub if x[5]) / len(sub)
        ys = [x[6] for x in sub if x[5]]
        mu, t, n = tstat(ys)
        print("     %-12s %7d %9.1f%% %+11.4f%% %+8.2f" % ("%.1f~%.1f" % (lo, hi), len(sub), fr * 100, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① 成交判据用日线 low 与 high 所以它是当日是否触及，不等于开盘瞬间成交")
    print("     ② ⚠ **未成交记 0**（⚠ 保守：不赚不亏）")
    print("     ③ ⛔ 本器不下单")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
