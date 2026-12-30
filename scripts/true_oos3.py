# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 真·样本外验证 v3（⚠️ 用回补后的 10 月分钟数据）。

## ⚠️ 为什么 v3（⚠️ 照实）
| 版本 | 问题 |
|---|---|
| v1 | ⚠️ 只 3 笔（⚠️ 换月判据需日线 OI ⇒ 10 月缺失 ⇒ 全被跳过）|
| v2 | ⚠️ 修了降级但 ⚠️ **10-09 未收盘 ⇒ 无完整交易日** |
| ⭐ **v3** | ⭐ **等 10-09 收盘 + 回补分钟数据** ⇒ ⭐ **真 OOS** |
## ⚠️ 本器测（⚠️ 两件事）
| # | 检验 |
|---|---|
| **1** | ⭐ **层3** 在 10 月的真 OOS（⚠️ 用分钟库的实际价）|
| **2** | ⭐ **横截面**在 10 月的真 OOS |
"""
from __future__ import annotations

import collections
import datetime as dt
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
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
FR_T = 0.01
OOS = "2026-09-25"


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 3:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 真·样本外验证 v3（⚠ 10 月分钟数据）")
    print("═" * 104)
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    cover = {r[0]: r[1] for r in mb.execute(
        "SELECT symbol, MAX(ts) FROM futures_minute GROUP BY symbol")}
    have = [s for s in cover if cover[s][:10] >= "2026-10-08"]
    print("  ⭐ 分钟库到 ≥10-08 的品种 = **%d**" % len(have))
    print("     %s" % " ".join(sorted(have)[:30]))
    if not have:
        print("  ⛔ 无 ⇒ 先跑回补")
        return 2
    print()
    # ⭐ 建面板（⚠️ 21:00 进场 ⇒ 当日尾根 close 出场）
    panels = {}
    for v in have:
        rows = list(mb.execute(
            "SELECT ts, open, close, volume FROM futures_minute WHERE symbol=? "
            "AND ts >= '2026-09-20' ORDER BY ts", (v,)))
        byday = collections.defaultdict(dict)
        for ts, o, c, vol in rows:
            d, t = ts[:10], ts[11:19]
            hh = int(t[:2])
            if hh >= 21:
                td = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
                byday[td].setdefault(t, (o, c, vol or 0))
                byday[td]["_last"] = (o, c, vol or 0)
            else:
                byday[d].setdefault(t, (o, c, vol or 0))
                byday[d]["_last"] = (o, c, vol or 0)
        panels[v] = byday
    # ⭐ 交易日集
    alld = sorted({d for v in panels for d in panels[v]})
    print("  ⭐ 有分钟数据的交易日 = %d（%s ~ %s）" % (len(alld), alld[0], alld[-1]))
    print()
    # ══ ① 层3（⚠️ OOS）
    print("  ── ① ⭐ 层3 真 OOS（⚠ 21:00 进场 · 尾根 close 出场）──")
    obs = []
    for v in panels:
        for td, dd in panels[v].items():
            if td < OOS:
                continue
            cand = [x for x in cds
                    if x <= (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            if "21:00:00" not in dd or "_last" not in dd:
                continue
            pin = dd["21:00:00"][0]
            pout = dd["_last"][1]
            if not pin or not pout:
                continue
            seg = pout / pin - 1.0
            if abs(seg) > 0.15:
                continue
            obs.append((td, v, (1.0 if fr > 0 else -1.0) * seg - COST, fr))
    byd = collections.defaultdict(list)
    for d, v, y, fr in obs:
        byd[d].append(y)
    daily = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
    m, t, n = tstat([x[2] for x in obs])
    md, td_, nd = tstat(daily)
    print("     ⭐ 逐笔 n=%d 净 %+.4f%% · t=%+.2f" % (n, m * 100, t))
    print("     ⭐ 按日聚类 %d 天 ⇒ 日均 %+.4f%% · t=**%+.2f**" % (nd, md * 100, td_))
    print("     ⭐ 明细：")
    for d in sorted(byd):
        print("        %s ⇒ %d 笔 · 净 %+.4f%%" % (d, len(byd[d]),
                                                 sum(byd[d]) / len(byd[d]) * 100))
    print()
    # ══ ② 横截面（⚠️ OOS）
    print("  ── ② ⭐ 横截面真 OOS（⚠ 用 t−1 的 rel）──")
    # ⭐ 用日段（⚠️ 分钟库算不出跨品种的"当日段"？⚠️ 可以）
    segs = collections.defaultdict(dict)
    for v in panels:
        for td, dd in panels[v].items():
            if "21:00:00" in dd and "_last" in dd and dd["21:00:00"][0]:
                sg = dd["_last"][1] / dd["21:00:00"][0] - 1.0
                if abs(sg) <= 0.15:
                    segs[td][v] = sg
    obs2 = []
    dlist = sorted(segs)
    for i in range(1, len(dlist)):
        d0, d1 = dlist[i - 1], dlist[i]
        if d1 < OOS:
            continue
        row0 = segs[d0]
        if len(row0) < 8:
            continue
        avg = sum(row0.values()) / len(row0)
        rel = {v: row0[v] - avg for v in row0}
        rk = sorted(rel.items(), key=lambda x: -abs(x[1]))[:5]
        for v, r in rk:
            if abs(r) < 0.02 or v not in segs[d1]:
                continue
            obs2.append((d1, v, (-1.0 if r > 0 else 1.0) * segs[d1][v] - COST))
    m2, t2, n2 = tstat([x[2] for x in obs2])
    print("     ⭐ n=%d 净 %+.4f%% · t=%+.2f" % (n2, m2 * 100, t2))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    if nd >= 5:
        print("     ⭐ 层3 真 OOS：日均 %+.4f%% · t=%+.2f（⚠️ 只 %d 天 ⇒ ⚠️ t 不可靠）"
              % (md * 100, td_, nd))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **样本只 10 月**（⚠️ 天数少 ⇒ ⚠️ t 不可靠）")
    print("     ② ⚠ **分钟库是 KQ.m@ 主连**（⚠️ 换月有假跳空）")
    print("     ③ ⛔ 本器不下单")
    mb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
