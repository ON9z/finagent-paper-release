# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 2018+ 期间的最差窗口（⚠️ 直接决定杠杆与心理承受）。

## ⚠️ 为什么（⚠️ 决定实盘能否坚持）
```
⭐ 2018+ 的日均 +0.8549%（t=+16.02）⇒ ⚠️ 但**平均值不等于体验**
⇒ ⚠️ 我需要知道：⭐ **最坏的连续亏损是多少天？回撤多深？多长？**
⇒ ⭐ 这决定：⭐ **我能否在实盘中坚持**（⚠️ 而不是被回撤吓退）✓
```
## ⚠️ 本器算
| # | 内容 |
|---|---|
| **1** | ⭐ **最长连亏**（⚠️ 天数）|
| **2** | ⭐ **最大回撤**（⚠️ 0.25x）与**持续天数** |
| **3** | ⭐ **最差 20/60/120 日窗口** |
| **4** | ⭐ **恢复时间**（⚠️ 从谷底回前高）|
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
FRESH = ROOT / "logs" / "fresh_daily_cache.json"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
E = ["lu", "fu"]
LEV = 0.25


def main() -> int:
    print("⭐⭐⭐⭐⭐ 2018+ 的最差窗口（0.25x）")
    print("═" * 110)
    fresh = json.loads(FRESH.read_text(encoding="utf-8")) if FRESH.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in E:
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    byd = collections.defaultdict(list)
    for s in E:
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = PX[s][d]
            if not o or not c:
                continue
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, c))
    # ⭐ 只用 2018+
    days = [d for d in sorted(byd) if d[:4] >= "2018"]
    ser = [(d, sum(byd[d]) / len(byd[d]) * LEV) for d in days]
    print("  ⭐ 2018+ 信号日 = %d（%s ~ %s）" % (len(ser), ser[0][0], ser[-1][0]))
    print()
    # ⭐ ① 最长连亏
    mx = cur = 0
    mx_s = cur_s = None
    for d, r in ser:
        if r < 0:
            if cur == 0:
                cur_s = d
            cur += 1
            if cur > mx:
                mx, mx_s = cur, cur_s
        else:
            cur = 0
    print("  ── ⭐ 最长连亏 ──")
    print("     ⭐ **%d 个信号日**（⚠️ 起于 %s）" % (mx, mx_s))
    # ⭐ ② 最大回撤
    eq, peak, mdd, mdd_s, peak_s = 1.0, 1.0, 0.0, None, None
    for d, r in ser:
        eq *= (1 + r)
        if eq > peak:
            peak, peak_s = eq, d
        dd = eq / peak - 1.0
        if dd < mdd:
            mdd, mdd_s = dd, d
    print()
    print("  ── ⭐⭐ 最大回撤 ──")
    print("     ⭐ **%.2f%%**（⚠️ 从 %s 的峰 ⇒ %s 的谷）" % (mdd * 100, peak_s, mdd_s))
    # ⭐ 恢复
    rec = None
    for d, r in ser:
        if d <= mdd_s:
            continue
        eq2 = 1.0
        for d2, r2 in ser:
            eq2 *= (1 + r2)
            if d2 == d:
                break
        if eq2 >= peak:
            rec = d
            break
    print("     ⭐ 恢复日 = %s" % (rec or "⚠️ 尚未恢复"))
    # ⭐ ③ 最差窗口
    print()
    print("  ── ⭐ 最差窗口 ──")
    for w in (20, 60, 120):
        if len(ser) <= w:
            continue
        wins = []
        for i in range(len(ser) - w):
            eq3 = 1.0
            for k in range(w):
                eq3 *= (1 + ser[i + k][1])
            wins.append((ser[i][0], ser[i + w - 1][0], (eq3 - 1) * 100))
        wins.sort(key=lambda x: x[2])
        print("     ⭐ 最差 %3d 日：**%+.2f%%**（%s ~ %s）"
              % (w, wins[0][2], wins[0][0], wins[0][1]))
        print("        最好 %3d 日：**%+.2f%%**（%s ~ %s）"
              % (w, wins[-1][2], wins[-1][0], wins[-1][1]))
    # ⭐ ④ 分布
    print()
    print("  ── ⭐ 单日分布（0.25x）──")
    rs = sorted(r for _, r in ser)
    n = len(rs)
    for q, lab in ((0.01, "1%"), (0.05, "5%"), (0.25, "25%"), (0.5, "中位"),
                   (0.75, "75%"), (0.95, "95%"), (0.99, "99%")):
        print("     ⭐ %-6s **%+.4f%%**" % (lab, rs[int(q * n)] * 100))
    print("     ⭐ 最差单日 **%+.4f%%** · 最好单日 **%+.4f%%**"
          % (rs[0] * 100, rs[-1] * 100))
    print("     ⭐ 胜率 **%.1f%%**" % (100.0 * sum(1 for r in rs if r > 0) / n))
    print()
    # ⭐ ⑤ 若用更高杠杆
    print("  ── ⭐⭐ 杠杆敏感性（⚠ 最大回撤 vs 年化）──")
    print("     %-8s %14s %12s %12s" % ("杠杆", "年化", "最大回撤", "回撤/年化"))
    print("     " + "-" * 50)
    for L in (0.10, 0.15, 0.20, 0.25, 0.35, 0.50):
        eq, peak, mdd2 = 1.0, 1.0, 0.0
        for _, r in ser:
            eq *= (1 + r / LEV * L)
            peak = max(peak, eq)
            mdd2 = min(mdd2, eq / peak - 1.0)
        m = sum(r for _, r in ser) / len(ser) / LEV * L
        ann = m * 244
        print("     ⭐ %-6.2f %+13.1f%% %+11.2f%% %11.2f"
              % (L, ann * 100, mdd2 * 100, abs(mdd2 / ann) if ann else 0))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新鲜数据是新浪主连**")
    print("     ② ⚠ **回撤按【信号日】计**（⚠️ 非逐日盯市）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
