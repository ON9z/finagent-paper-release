# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 策略收益的【运气成分】：⭐ Bootstrap + 逐笔分布。

## 为什么（⚠ 我的新纪律）
⚠️ 回测显示"近 6 月 +2.9% ~ +7.5% NAV" ⇒ ⛔ **但这可能是【少数几笔大赚】造成的** ⇒
⭐⭐ **必须量化：⭐ ① 逐笔分布 ② Bootstrap 置信区间 ③ 去掉最好 N 笔后还剩多少** ✓
"""
from __future__ import annotations

import argparse
import collections
import math
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.000364
NAV = 5_000_000.0
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")


def stats(xs: list) -> tuple:
    n = len(xs)
    if n < 3:
        return (0.0, 0.0, 0.0, 0.0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, sd, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--z", type=float, default=2.5)
    ap.add_argument("--risk", type=float, default=6000.0)
    ap.add_argument("--maxk", type=int, default=10)
    ap.add_argument("--pool", type=int, default=66)
    ap.add_argument("--start", default="2024-01-01")
    a = ap.parse_args()
    import json, pathlib
    specf = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_contract_spec.json")
    spec = json.loads(specf.read_text(encoding="utf-8")) if specf.exists() else {}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = []
    for s, tv in conn.execute(
            "SELECT symbol, AVG(volume*close) tv FROM futures_daily "
            "WHERE symbol NOT IN ('IC','IF','IH','T','TF','TS','TL') "
            "GROUP BY symbol HAVING COUNT(*) > 800 ORDER BY tv DESC"):
        if s not in EXCL and (spec.get(s) or {}).get("mult"):
            syms.append(s)
    pool = syms[:a.pool]
    print("⭐⭐⭐⭐⭐ 策略收益的运气成分（⚠ Bootstrap + 逐笔）")
    print("═" * 104)
    print("  ⭐ 池 %d · z>%.1f · risk=%.0f · maxk=%d · 起 %s" % (len(pool), a.z, a.risk, a.maxk, a.start))
    data = {}
    for s in pool:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        ser, rets = {}, []
        prev = None
        for d, o, c in rows:
            if c and prev:
                rets.append(c / prev - 1.0)
                if o and c:
                    ser[d] = dict(o=o, c=c, pc=prev, sd=None)
            prev = c if c else prev
        ds = sorted(ser)
        for i, d in enumerate(ds):
            j = i - 1
            if j >= 20:
                w = [ser[ds[k]]["c"] / ser[ds[k]]["pc"] - 1.0 for k in range(j - 20, j)]
                mu = sum(w) / len(w)
                ser[d]["sd"] = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
        data[s] = ser
    conn.close()
    cand = collections.defaultdict(list)
    for s in pool:
        m = (spec.get(s) or {}).get("mult")
        for d, r in data[s].items():
            if d < a.start or not r["sd"] or not r["o"] or not r["pc"]:
                continue
            gap = r["o"] / r["pc"] - 1.0
            if abs(gap) > 0.10:
                continue
            z = gap / r["sd"]
            if abs(z) <= a.z or abs(z) > 8:
                continue
            cand[d].append((abs(z), s, z, r, m))
    # ⭐ 逐笔 P&L（⚠ 元）
    per_trade = []      # (date, symbol, pnl_yuan, notional)
    for d in sorted(cand):
        for az, s, z, r, m in sorted(cand[d], reverse=True)[:a.maxk]:
            side = -1.0 if z > 0 else 1.0
            npl = r["o"] * m
            lots = max(0, min(int(a.risk / (r["sd"] * npl)), 200)) if r["sd"] > 0 else 0
            if lots == 0:
                continue
            net = side * (r["c"] / r["o"] - 1.0) - COST
            per_trade.append((d, s, net * lots * npl, lots * npl))
    print("  ⭐ 逐笔 = **%d** 笔" % len(per_trade))
    if not per_trade:
        return 2
    ps = [x[2] for x in per_trade]
    m, sd, t, n = stats(ps)
    print()
    print("  ── ① ⭐ 逐笔分布（⚠ 元）──")
    sp = sorted(ps)
    print("     ⭐ 均值 %+.0f · 标准差 %.0f · ⭐ t = **%+.2f**" % (m, sd, t))
    print("     ⭐ 中位 %+.0f · 最差 %.0f · 最好 %+.0f" % (sp[n // 2], sp[0], sp[-1]))
    print("     ⭐ 分位：5%% %+.0f · 25%% %+.0f · 75%% %+.0f · 95%% %+.0f"
          % (sp[int(0.05 * n)], sp[int(0.25 * n)], sp[int(0.75 * n)], sp[int(0.95 * n)]))
    win = sum(1 for x in ps if x > 0) / n
    print("     ⭐ 胜率 = **%.1f%%**" % (win * 100))
    print()
    print("  ── ② ⭐⭐ 去掉最好 N 笔后（⚠ 关键）──")
    print("     %-10s %12s %12s %10s" % ("去掉最好", "剩余合计(元)", "占 NAV", "t"))
    print("     " + "-" * 50)
    for k in (0, 1, 3, 5, 10, 20, 40):
        rest = sorted(ps, reverse=True)[k:]
        tot = sum(rest)
        _, _, tk, _ = stats(rest)
        print("     %-10s %+12.0f %+11.3f%% %+9.2f" % ("%d 笔" % k, tot, tot / NAV * 100, tk))
    print()
    print("  ── ③ ⭐⭐ Bootstrap 置信区间（⚠ 重抽 2000 次）──")
    rng = random.Random(20261008)
    tots = []
    for _ in range(2000):
        s = sum(rng.choice(ps) for _ in range(n))
        tots.append(s)
    tots.sort()
    print("     ⭐ 总收益：5%% %+.0f · 中位 %+.0f · 95%% %+.0f 元"
          % (tots[100], tots[1000], tots[1900]))
    print("     ⭐ 折 NAV：5%% %+.2f%% · 中位 %+.2f%% · 95%% %+.2f%%"
          % (tots[100] / NAV * 100, tots[1000] / NAV * 100, tots[1900] / NAV * 100))
    neg = sum(1 for x in tots if x <= 0) / len(tots)
    print("     ⭐⭐ **P(总收益 ≤ 0) = %.1f%%**" % (neg * 100))
    print()
    print("  ── ④ ⭐ 按月分布（⚠ 看是否靠个别月）──")
    bym = collections.defaultdict(float)
    for d, s, p, nt in per_trade:
        bym[d[:7]] += p
    sp2 = sorted(bym.values(), reverse=True)
    tot = sum(bym.values())
    top3 = sum(sp2[:3])
    print("     ⭐ 月份数 = %d · ⭐ 最好 3 个月合计 = %+.0f（⚠ 占总收益 **%.0f%%**）"
          % (len(bym), top3, 100.0 * top3 / tot if tot else 0))
    print("     ⭐ 最好 5 个月：%s" % " ".join("%s:%+.0f" % (m, v)
                                             for m, v in sorted(bym.items(), key=lambda x: -x[1])[:5]))
    print("     ⛔ 最差 5 个月：%s" % " ".join("%s:%+.0f" % (m, v)
                                             for m, v in sorted(bym.items(), key=lambda x: x[1])[:5]))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 逐笔 t = %+.2f（⚠ 全样本）" % t)
    print("     ⭐ Bootstrap P(亏) = %.1f%%" % (neg * 100))
    print("     ⭐ 去掉最好 3 笔后 = %+.3f%% NAV" % (sum(sorted(ps, reverse=True)[3:]) / NAV * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **Bootstrap 假设逐笔独立**（⚠ 实际同一天多笔相关）")
    print("     ② ⚠ **未含保证金约束**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
