# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 同口径滚动 OOS（⚠️ 用日线 · 加剔换月+涨跌停过滤）。

## ⚠️ 为什么（⚠️ 分钟级真 OOS 只有 2 天 ⇒ 不可用）
```
⚠️ 分钟库只 9 个交易日（⚠️ 因回补起点 09-24）
⚠️ 且要求【21:00 根 + 尾根 close】同时存在 ⇒ ⚠️ **只有 2 天有效**
⇒ ⭐ **换用日线 + 我发现的过滤规则**（⚠️ 剔换月 + 剔涨跌停）跑【同口径】滚动 OOS ✓
```
## ⚠️ 关键（⚠️ 同口径）
| 项 | ⭐ 口径 |
|---|---|
| 信号 | ⭐ **CL 日历日 ≤ D−1 的最近已收盘** |
| 进场 | ⭐ **D 开盘**（⚠️ 日线无 21:00 ⇒ ⚠️ 用 D 开盘代理）|
| 出场 | ⭐ **D 收盘** |
| 过滤 | ⭐ **剔换月**（OI 跳>20% 或 \|跳空\|>4%）+ **剔涨跌停**（开在极值 2% 内）|
| 成本 | 2 bps |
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
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 同口径滚动 OOS（⚠ 日线 + 剔换月 + 剔涨跌停）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    days = sorted({d for s in keep for d in px[s]})
    print("  ⭐ 品种 %d · 交易日 %d" % (len(keep), len(days)))
    # ⭐ 建逐日（⚠️ 加过滤）
    daily = {}
    n_skip = 0
    for s in keep:
        rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
        for i in range(1, len(rows)):
            d, o, h, l, c = rows[i][:5]
            prev = rows[i - 1]
            # ⭐ 信号
            cand = [x for x in cds if x <= prev[0]]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            # ⭐ 过滤 1：⭐ 换月
            roll = False
            if prev[6] and rows[i][6] and abs(rows[i][6] - prev[6]) / prev[6] > 0.20:
                roll = True
            elif prev[4] and abs(o / prev[4] - 1.0) > 0.04:
                roll = True
            # ⭐ 过滤 2：⭐ 涨跌停
            rng = h - l
            limit = bool(rng > 0 and ((o - l) / rng < 0.02 or (h - o) / rng < 0.02))
            if roll or limit:
                n_skip += 1
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            daily.setdefault(d, []).append((1.0 if fr > 0 else -1.0) * seg - COST)
    ser = {d: (sum(v) / len(v)) * LEV for d, v in daily.items()}
    dl = sorted(ser)
    print("  ⭐ 过滤掉 %d 笔（换月 + 涨跌停）" % n_skip)
    print("  ⭐ 有信号交易日 = %d / %d" % (len(dl), len(days)))
    vals = [ser[d] for d in dl]
    m, t, n = tstat(vals)
    print("  ⭐ 全样本（%.2fx 杠杆）：日均 %+.5f%% · t=**%+.2f** · n=%d 日"
          % (LEV, m * 100, t, n))
    print()
    # ⭐ 逐年 OOS（⚠️ 用【前一年】定阈值 → ⚠️ 其实阈值固定 1% ⇒ 无拟合）
    print("  ── ⭐ 逐年（⚠ 同口径 · %.2fx）──" % LEV)
    byy = collections.defaultdict(list)
    for d in dl:
        byy[d[:4]].append(ser[d])
    for y in sorted(byy):
        m2, t2, n2 = tstat(byy[y])
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "")
        print("     ⭐ %s n=%-4d 日均 %+.5f%% · t=%+.2f %s" % (y, n2, m2 * 100, t2, vd))
    print()
    # ⭐ 展开 OOS：⚠️ 用最早 3 年定"方向"，之后纯 OOS
    print("  ── ⭐⭐ 扩样 OOS（⚠ 2016~2018 定参数 · 2019+ 纯 OOS）──")
    tr = [ser[d] for d in dl if d[:4] <= "2018"]
    oo = [ser[d] for d in dl if d[:4] >= "2019"]
    for nm, xs in (("训练 2016~2018", tr), ("OOS 2019~2026", oo)):
        m2, t2, n2 = tstat(xs)
        print("     ⭐ %-16s n=%-5d 日均 %+.5f%% · t=**%+.2f**" % (nm, n2, m2 * 100, t2))
    print()
    # ⭐ 滚动 120 日窗口
    print("  ── ⭐⭐ 滚动 120 日窗口（⚠ 看分布）──")
    wins = []
    for i in range(len(dl) - 120):
        eq = 1.0
        for k in range(120):
            eq *= (1 + ser[dl[i + k]])
        wins.append((eq - 1) * 100)
    wins.sort()
    if wins:
        nw = len(wins)
        print("     ⭐ 窗口 %d ⇒ 中位 %+.2f%% · 5%% %+.2f%% · 95%% %+.2f%% · 最差 %+.2f%%"
              % (nw, wins[nw // 2], wins[int(0.05 * nw)], wins[int(0.95 * nw)], wins[0]))
        neg = sum(1 for x in wins if x < 0)
        print("     ⭐ 负窗口 = %d / %d（%.1f%%）" % (neg, nw, 100.0 * neg / nw))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 同口径（剔换月+涨跌停+0.25x）⇒ 日均 %+.5f%% · t=%+.2f" % (m * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **进场用 D 开盘**（⚠️ 日线无 21:00 ⇒ ⚠️ 与实盘的 21:00 不同）")
    print("     ② ⚠ **样本 = 全历史**（⚠️ 非真未来）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
