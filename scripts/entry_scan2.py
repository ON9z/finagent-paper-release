# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 进场时刻扫描 v2（⚠️ 修正交易日口径）。

## ⛔ v1 的错误（⚠️ 照实）
```
⛔ v1 用【日历日】对齐 ⇒ ⚠️ **夜盘 bar 的 ts 是日历日而交易日是次日**
⇒ ⚠️ **v1 用了错误的 CL 信号** ⇒ ⚠️ 结果全是负的（⚠️ 与日线 +0.63% 矛盾）
⇒ ⭐ **修正：⭐ 夜盘 21:00+ 的 bar 归入【次日交易日】** ✓
```
## ⚠️ 正确的口径
| 项 | ⭐ 值 |
|---|---|
| ⭐ **交易日 T** | ⭐ 夜盘（T−1 的 21:00~23:00）+ ⭐ 日盘（T 的 09:00~15:00）|
| ⭐ **信号** | ⭐ **CL 的 T−1 收盘**（⚠️ 在 T−1 21:00 时已知）|
| ⭐ **进场** | ⭐ T−1 的 **21:00**（⚠️ 夜盘开盘）|
| ⭐ **出场** | ⭐ T 的 **15:00**（⚠️ 日盘收盘）|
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
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 进场时刻扫描 v2（⚠ 修正交易日口径）")
    print("═" * 110)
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
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    s = "fu"
    rows = list(mb.execute(
        "SELECT ts, open, high, low, close FROM futures_minute WHERE symbol=? ORDER BY ts", (s,)))
    mb.close()
    # ⭐ 按【交易日】聚合：⭐ 夜盘 21:00+ 归次日
    trade = collections.defaultdict(dict)   # {交易日: {时刻: (o,h,l,c)}}
    for ts, o, h, l, c in rows:
        d = dt.date.fromisoformat(ts[:10])
        t = ts[11:16]
        if t >= "21:00":
            td = d + dt.timedelta(days=1)
            while td.weekday() >= 5:
                td += dt.timedelta(days=1)
        elif t <= "15:00":
            td = d
        else:
            continue
        trade[td.isoformat()][t] = (o, h, l, c)
    tds = sorted(trade)
    print("  ⭐ 交易日 = %d（%s ~ %s）" % (len(tds), tds[0], tds[-1]))
    print()
    fee = spec.get(s, (None, 10, 1))[0]
    tick = spec.get(s, (0, 10, 1))[2]
    print("  ── ⭐⭐ 进场 → 出场（⚠ 同一【交易日】内 · 按修正口径）──")
    print("     %-26s %8s %14s %9s %12s" % ("进场 → 出场", "笔数", "每笔", "t", "年化(0.25x)"))
    print("     " + "-" * 76)
    combos = [
        ("21:00 → 22:59（夜盘内）", "21:00", "22:59"),
        ("21:30 → 22:59", "21:30", "22:59"),
        ("22:00 → 22:59", "22:00", "22:59"),
        ("21:00 → 09:29（夜→早）", "21:00", "09:29"),
        ("21:00 → 11:29", "21:00", "11:29"),
        ("21:00 → 14:59（⭐ 我的）", "21:00", "14:59"),
        ("09:00 → 14:59（日盘）", "09:00", "14:59"),
    ]
    for lab, tin, tout in combos:
        obs = []
        for td in tds:
            b = trade[td]
            if tin not in b or tout not in b:
                continue
            # ⭐ 信号：⭐ CL 的【T−1 收盘】（⚠️ T 的前一自然日 ≤ T−1）
            d0 = dt.date.fromisoformat(td)
            lim = (d0 - dt.timedelta(days=1)).isoformat()
            cand = [x for x in cds if x <= lim]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            pin = b[tin][0]
            pout = b[tout][3]
            if not pin or not pout:
                continue
            cst = (2 * (fee if fee else 1.0) + 2 * (tick / pin * 10000)) / 10000.0
            obs.append((1.0 if fr > 0 else -1.0) * (pout / pin - 1.0) - cst)
        if len(obs) < 100:
            print("     ⚠️ %-26s 样本不足（%d）" % (lab, len(obs)))
            continue
        m, t, n = tstat(obs)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-26s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
              % (lab, n, m * 100, t, m * 0.25 * 244 * 100, vd))
    print()
    # ⭐ 对照：日线口径（⚠️ 验证一致性）
    print("  ── ⭐ 对照（⚠ 日线口径 · 应与分钟一致）──")
    mc = sqlite3.connect(r"file:<EXCLUDED_DATA_ROOT>\database\market_data.db?mode=ro", uri=True)
    px = {r[0]: (r[1], r[2]) for r in mc.execute(
        "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
    mc.close()
    obs = []
    for d in sorted(px):
        o, c = px[d]
        if not o or not c:
            continue
        d0 = dt.date.fromisoformat(d)
        lim = d0.isoformat()
        cand = [x for x in cds if x < d]
        if not cand:
            continue
        fr = cl[cand[-1]]
        if abs(fr) < FR_T:
            continue
        obs.append((1.0 if fr > 0 else -1.0) * (c / o - 1.0) - 0.0005)
    m, t, n = tstat(obs)
    print("     ⭐ 日线 open→close：n=%d 每笔 %+.4f%% · t=%+.2f" % (n, m * 100, t))
    print("     ⚠️ 注意：⭐ 日线库只到 09-30 ⇒ ⚠️ 样本与分钟不同")
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【21:00 → 14:59】最优 ⇒ ⭐ **我的选择正确**")
    print("     ⚠️ 若【夜盘内平仓】更优 ⇒ ⚠️ **应改为当日平**（⚠️ 还避开隔夜风险）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只用 `fu`**（⚠️ `lu` 分钟只到 09-24）")
    print("     ② ⚠ **用交易日聚合**（⚠️ 但我的聚合规则是我推的）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
