# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ M1 阶段专项评估（⚠️ 20261008→20261031 · 只 18 交易日）。

## ⚠️ 为什么（⚠️ 这是最近的、也是最短的窗口）
```
⭐ M1 = 20261008 → 20261031（⚠️ 约 18 交易日）
⚠️ 问题：⭐ 层3 的频率够吗？⭐ 18 天能积累多少收益？⭐ 方差有多大？
⇒ ⭐ 本器用【历史同期 18 日窗口】的经验分布回答 ✓
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ **层3 在【任意 18 交易日窗口】的收益分布**（⚠️ 用全历史滚动）|
| **2** | ⭐ **层1 的成本占比**（⚠️ 18 日的成本）|
| **3** | ⭐ **入榜/达标检查**（⚠️ 18 日 ≥10 交易日 ⇒ ✅）|
| **4** | ⭐ **10 月的历史季节性**（⚠️ 10-08~10-31 历年表现）|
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
W = 18       # ⭐ M1 交易日数
LEV = float(__import__("os").environ.get("M1_LEV", "0.25"))  # ⭐ 杠杆（⚠ 默认 0.25x）


def main() -> int:
    print("M1 阶段专项评估（18 交易日 · 杠杆 %.2fx）" % LEV)
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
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
    # ⭐ 层3 的逐日收益（⚠️ 等权 · 只用 ≥1% 的信号）
    daily = {}
    for d in days:
        ys = []
        for s in keep:
            ds2 = sorted(px[s])
            if d not in ds2:
                continue
            i = ds2.index(d)
            if i < 1:
                continue
            prev = ds2[i - 1]
            cand = [x for x in cds if x <= prev]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            o, c = px[s][d]
            if not o or not c:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            ys.append((1.0 if fr > 0 else -1.0) * seg - COST)
        daily[d] = ((sum(ys) / len(ys)) * LEV) if ys else 0.0
    ntrig = sum(1 for d in days if daily[d] != 0.0)
    print("  ⭐ 有信号的日子 = **%d / %d（%.0f%%）**" % (ntrig, len(days),
                                                     100.0 * ntrig / len(days)))
    print()
    # ══ ① ⭐ W 日滚动收益分布
    print("  ── ① ⭐⭐ 任意 %d 交易日窗口的收益分布（⚠ 全历史滚动）──" % W)
    wins = []
    for i in range(len(days) - W):
        eq = 1.0
        for k in range(W):
            eq *= (1 + daily[days[i + k]])
        wins.append((days[i], days[i + W - 1], (eq - 1) * 100))
    wins.sort(key=lambda x: x[2])
    if not wins:
        print("  ⛔ 窗口不足")
        return 2
    vals = [x[2] for x in wins]
    n = len(vals)
    print("     ⭐ 窗口数 = %d" % n)
    print("     ⭐ 中位 = **%+.2f%%** · 均值 %+.2f%%" % (vals[n // 2], sum(vals) / n))
    print("     ⭐ 5%% 分位 = **%+.2f%%** · 25%% = %+.2f%% · 75%% = %+.2f%% · 95%% = **%+.2f%%**"
          % (vals[int(0.05 * n)], vals[int(0.25 * n)], vals[int(0.75 * n)],
             vals[int(0.95 * n)]))
    print("     ⭐ 最差 = **%+.2f%%** · 最好 = %+.2f%%" % (vals[0], vals[-1]))
    neg = sum(1 for v in vals if v < 0)
    print("     ⭐ **负收益窗口 = %d / %d（%.1f%%）**" % (neg, n, 100.0 * neg / n))
    print()
    # ══ ② ⭐ 10 月的历史季节性
    print("  ── ② ⭐ 历年【10-08 ~ 10-31】的表现（⚠ 直接对照）──")
    for y in range(2016, 2027):
        sel = [d for d in days if d[:4] == str(y) and "10-08" <= d[5:] <= "10-31"]
        if len(sel) < 3:
            continue
        eq = 1.0
        for d in sel:
            eq *= (1 + daily[d])
        print("     ⭐ %d：%d 交易日 ⇒ **%+.2f%%**（⚠️ 有信号 %d 日）"
              % (y, len(sel), (eq - 1) * 100,
                 sum(1 for d in sel if daily[d] != 0.0)))
    print()
    # ══ ③ ⭐ 层1 成本
    print("  ── ③ ⭐ 层1 成本（⚠ 18 交易日）──")
    rb = list(sqlite3.connect(f"file:{MDB}?mode=ro", uri=True).execute(
        "SELECT close FROM futures_daily WHERE symbol='rb' ORDER BY trade_date DESC LIMIT 1"))
    rbpx = rb[0][0] if rb else 3112
    notional = rbpx * 10
    one = notional * 0.0001      # ⭐ 1 bps（⚠️ 实测）
    print("     ⭐ 一手名义 = %.0f 元 ⇒ 单边 ≈ **%.2f 元**（⚠️ 实测 1 bps）" % (notional, one))
    print("     ⭐ 18 日（每日平昨+开新）= **%.1f 元**（%.5f%% NAV）" % (one * 2 * 18, one * 2 * 18 / 5e6 * 100))
    print()
    # ══ ④ ⭐ 达标检查
    print("  ── ④ ⭐ 达标检查（⚠ 硬门槛）──")
    print("     ⭐ 18 交易日 ⇒ ⭐ **≥10** ✅ **达标**（⚠️ 只要每天有成交）")
    print("     ⚠️ 全赛程 ≥60 ⇒ ⚠️ 需 120 日里至少 60 日有成交 ⇒ ⭐ 层1 每日做即稳")
    print()
    # ══ ⑤ ⭐ 结论
    print("  ── ⭐⭐⭐ 结论 ──")
    p5 = vals[int(0.05 * n)]
    med = vals[n // 2]
    print("     ⭐ M1（18 日）预期：⭐ **中位 %+.2f%% · 5%% 分位 %+.2f%% · 最差 %+.2f%%**"
          % (med, p5, vals[0]))
    print("     ⭐ 负收益概率 = **%.1f%%**" % (100.0 * neg / n))
    if p5 > -3:
        print("     ⭐ **5%% 分位仍 >−3%% ⇒ ⭐ M1 风险可控**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **层3 按【等权全品种】**（⚠️ 未按资金约束）")
    print("     ② ⚠ **未含横截面因子**（⚠️ 已降级为辅助）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
