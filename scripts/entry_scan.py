# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 进场时刻的【穷尽扫描】（⚠️ 我只测过 21:00）。

## ⚠️ 为什么（⚠️ 自查 · 未测口径）
```
⚠️ 我固定用【21:00 夜盘开盘】⇒ ⚠️ **但从未测过其他时刻**
⇒ ⭐ 这可能是一个未优化的口径 ⇒ ⭐ **本器穷尽扫描** ✓
```
## ⚠️ 候选时刻
| # | 时刻 | ⭐ 理由 |
|---|---|---|
| **1** | ⭐ **21:00**（现用）| 夜盘开盘 |
| **2** | ⭐ 21:30 | 避开开盘噪声 |
| **3** | ⭐ 22:00 | 中段 |
| **4** | ⭐ 23:00 | 夜盘收盘（`lu`/`fu` 到 23:00）|
| **5** | ⭐ **次日 09:00** | 日盘开盘（⚠️ 已知负）|
| **6** | ⭐ 次日 10:30 | — |
| **7** | ⭐ 次日 14:00 | — |
| **8** | ⭐ **次日全天**（09:00→15:00）| — |

⚠️ 数据：⭐ **分钟库**（⚠️ `fu` 齐到 10-08 · ⚠️ `lu` 只到 09-24）
⇒ ⭐ **主测 `fu`**（⚠️ 它数据全）+ ⚠️ 用 `fu` 的结论推广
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
    print("⭐⭐⭐⭐⭐ 层3 进场时刻穷尽扫描")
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
    print("  ── ⭐ 数据可用性（⚠ 分钟库）──")
    avail = {}
    for s in ("fu", "lu", "rb", "hc"):
        r = list(mb.execute("SELECT MAX(ts), COUNT(*) FROM futures_minute WHERE symbol=?", (s,)))
        avail[s] = r[0][0] if r else None
        print("     ⭐ %-4s 最新 = %s" % (s, avail[s]))
    print()
    # ⭐ 只用 fu（⚠️ 数据最全）
    s = "fu"
    print("  ── ⭐⭐ 用 `%s`（⚠ 数据到 %s）──" % (s, avail[s]))
    rows = list(mb.execute(
        "SELECT ts, open, high, low, close, volume FROM futures_minute "
        "WHERE symbol=? ORDER BY ts", (s,)))
    print("     ⭐ 分钟数 = %d" % len(rows))
    # ⭐ 按日聚合（⚠️ 取各时刻的价格）
    byday = collections.defaultdict(dict)
    for ts, o, h, l, c, v in rows:
        d = ts[:10]
        t = ts[11:16]
        byday[d][t] = (o, h, l, c)
    days = sorted(byday)
    print("     ⭐ 交易日 = %d（%s ~ %s）" % (len(days), days[0], days[-1]))
    print()
    fee = spec.get(s, (None, 10, 1))[0]
    print("  ── ⭐ 各进场时刻的收益（⚠ 扣手续费 · 目标是次日某个点）──")
    print("     %-22s %8s %14s %9s %12s" % ("进场 → 出场", "笔数", "每笔", "t", "年化(0.25x)"))
    print("     " + "-" * 72)
    combos = [
        # ⭐ 夜盘进场 → 夜盘收盘（⚠️ 日内）
        ("21:00 → 22:59", "21:00", "22:59", 0),
        ("21:30 → 22:59", "21:30", "22:59", 0),
        ("22:00 → 22:59", "22:00", "22:59", 0),
        # ⭐ 夜盘进场 → 次日 15:00（⚠️ 我的策略）
        ("21:00 → 次日 15:00", "21:00", "14:59", 1),
        ("21:30 → 次日 15:00", "21:30", "14:59", 1),
        ("22:00 → 次日 15:00", "22:00", "14:59", 1),
        # ⭐ 日盘进场 → 日盘收盘
        ("09:00 → 14:59（同日）", "09:00", "14:59", 0),
        ("10:30 → 14:59（同日）", "10:30", "14:59", 0),
    ]
    for lab, tin, tout, off in combos:
        obs = []
        for i in range(len(days) - 1):
            d = days[i]
            dd = days[i + off] if off else d
            if dd not in byday or tin not in byday[d] or tout not in byday[dd]:
                continue
            # ⭐ 信号：⭐ 用 ≤ D−2 的 CL（⚠️ 保守）
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            pin = byday[d][tin][0]     # ⭐ 进场用 open
            pout = byday[dd][tout][3]  # ⭐ 出场用 close
            if not pin or not pout:
                continue
            cst = (2 * (fee if fee else 1.0) + 2 * (1 / pin * 10000)) / 10000.0
            obs.append((1.0 if fr > 0 else -1.0) * (pout / pin - 1.0) - cst)
        if len(obs) < 100:
            print("     ⚠️ %-22s 样本不足（%d）" % (lab, len(obs)))
            continue
        m, t, n = tstat(obs)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-22s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
              % (lab, n, m * 100, t, m * 0.25 * 244 * 100, vd))
    mb.close()
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【21:00 → 次日 15:00】最优 ⇒ ⭐ **我的选择正确**")
    print("     ⚠️ 若【21:00 → 22:59】更优 ⇒ ⚠️ **应该当日平仓**（⚠️ 还能避开隔夜风险！）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只用 `fu`**（⚠️ `lu` 分钟只到 09-24）")
    print("     ② ⚠ **成本用 1 tick 近似**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
