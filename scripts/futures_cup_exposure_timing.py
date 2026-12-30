# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 暴露择时（⚠ 不是信号）—— ⚠ 不依赖 alpha 的【回撤算子】。

## 为什么（⚠ 我一直没考虑的结构性因素）
⭐ 评分函数（⚠ 逐字）：
```
总分 = 最大本金收益率×25% + 账户累计净值×30% + 最大回撤率×20% + 累计净利润×25%
```
⇒ ⭐ **最大回撤是【路径】性质** —— ⚠ 它**只取决于"最坏的那个时点"** ✓
⇒ ⭐⭐ **所以我可以用一个【不依赖 alpha】的算子直接压它**：
⭐ **在最坏时段【降低暴露】**（⚠ 即"暴露择时"）✓
⚠ **而我只测过【静态】波动缩放**（⚠ 定一个杠杆不动）⇒ ⛔ **没测过动态** ✓

## ⚠ 三个暴露择时算子（⚠ 全报，⛔ 不挑）
| # | 算子 | 依据 |
|---|---|---|
| **1** | ⭐ **波动目标**：`暴露 = 目标波动 ÷ 已实现波动` | ⚠ 波动聚集（⚠ 唯一稳健的时序事实） |
| **2** | ⭐ **回撤刹车**：⭐ 从峰值回撤 > x% ⇒ 暴露减半 | ⚠ 直接压回撤 |
| **3** | ⭐ **趋势过滤**：⚠ 组合自身净值在均线下方 ⇒ 减仓 | ⚠ 经典 CTA 做法 |

⚠ **标的用我做过的最好单因子 `intra`（日内反转）**，⚠ 但**只关心风险指标**（⛔ 不追收益）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **回撤显著下降** 且 **IR 不下降** ⇒ ⭐ **算子有效** ✓
（⚠ 注意：⭐ 这**不需要 alpha 变强** —— ⚠ 它只要"在最坏时段少暴露"）
"""
from __future__ import annotations

import argparse
import collections
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
VOLWIN = 60
TOPN = 8
FEE = 0.70


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 暴露择时（⚠ 不依赖 alpha 的回撤算子）")
    print("═" * 108)
    print("  ⭐ 评分函数：回撤占 **20%**，且**只取决于最坏时点** ⇒ 可直接压 ✓")
    print("  ⭐ 标的：**日内反转**（⚠ 我做过的最稳单因子，⚠ 留出 IR +0.91）")
    print()

    # ⭐ 先造【逐日原始收益】（⚠ 杠杆=1）
    raw = []
    for d in days:
        if d <= TRAIN_END:
            continue
        sig = {}
        for s, arr in S.items():
            i = IDX[s].get(d)
            if i is None or i < 1:
                continue
            op, cl = arr[i][1], arr[i][4]
            if not op or op <= 0:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            sig[s] = -it
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        w = {s: 1.0 / TOPN for s in order[:TOPN]}
        w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
        # ⭐ 单笔金额
        r = sum(w[s] * (S[s][IDX[s][d] + 1][4] / S[s][IDX[s][d]][4] - 1.0)
                for s in w if IDX[s].get(d) is not None
                and IDX[s][d] + 1 < len(S[s]) and S[s][IDX[s][d]][4])
        cost = sum(abs(x) for x in w.values()) * 2 * FEE / 10000.0
        raw.append((d, r - cost))
    print("  留出 **%d** 日（%s → %s）" % (len(raw), raw[0][0], raw[-1][0]))

    def stat(vals, dates=None):
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "mdd": min(mdd, 1.0),
                "ann": (nav ** (250.0 / len(vals)) - 1.0) if nav > 0 else -1.0,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0}

    base = stat([x[1] for x in raw])
    print()
    print("  ── ① ⭐ **基准**（⚠ 暴露恒为 1）──")
    print("     年化 **%+.2f%%** · 波动 **%.2f%%** · 回撤 **%.2f%%** · IR **%+.2f**"
          % (base["ann"] * 100, base["sd"] * ANN * 100, base["mdd"] * 100, base["ir"]))

    print()
    print("  ── ② ⭐ **三个暴露择时算子**（⚠ 全报，⛔ 不调参）──")
    print("  %-34s %11s %10s %11s %9s %9s"
          % ("算子", "年化", "波动", "回撤", "**IR**", "回撤↓?"))
    print("  " + "─" * 90)
    res = {}
    # ⭐ 算子 1：波动目标
    for tgt in (0.06, 0.10, 0.15):
        out = []
        hist = []
        for d, r in raw:
            if len(hist) >= 20:
                mu = sum(hist[-20:]) / 20
                sd = math.sqrt(sum((x - mu) ** 2 for x in hist[-20:]) / 19)
                lev = min(2.0, (tgt / ANN) / sd) if sd > 1e-9 else 1.0
            else:
                lev = 1.0
            out.append(r * lev)
            hist.append(r)
        s = stat(out)
        res[("波动目标", tgt)] = s
        print("  %-34s %10.2f%% %9.2f%% %10.2f%% %+8.2f %9s"
              % ("波动目标 %.0f%%" % (tgt * 100), s["ann"] * 100, s["sd"] * ANN * 100,
                 s["mdd"] * 100, s["ir"],
                 "⭐" if s["mdd"] < base["mdd"] else ""))
    # ⭐ 算子 2：回撤刹车
    for dd_th in (0.02, 0.04, 0.06):
        out, nav, peak = [], 1.0, 1.0
        for d, r in raw:
            dd = 1.0 - nav / peak if peak > 0 else 0.0
            lev = 0.5 if dd > dd_th else 1.0
            x = r * lev
            out.append(x)
            nav *= (1 + x)
            peak = max(peak, nav)
        s = stat(out)
        res[("回撤刹车", dd_th)] = s
        print("  %-34s %10.2f%% %9.2f%% %10.2f%% %+8.2f %9s"
              % ("回撤刹车 >%.0f%%" % (dd_th * 100), s["ann"] * 100, s["sd"] * ANN * 100,
                 s["mdd"] * 100, s["ir"],
                 "⭐" if s["mdd"] < base["mdd"] else ""))
    # ⭐ 算子 3：趋势过滤
    for L in (60, 120):
        out, navs = [], []
        for d, r in raw:
            lev = 1.0
            if len(navs) >= L:
                ma = sum(navs[-L:]) / L
                if navs[-1] < ma:
                    lev = 0.0
            out.append(r * lev)
            navs.append(r)
        s = stat(out)
        res[("趋势过滤", L)] = s
        print("  %-34s %10.2f%% %9.2f%% %10.2f%% %+8.2f %9s"
              % ("趋势过滤 MA%d（下方空仓）" % L, s["ann"] * 100, s["sd"] * ANN * 100,
                 s["mdd"] * 100, s["ir"],
                 "⭐" if s["mdd"] < base["mdd"] else ""))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 回撤下降 且 IR 不降）──")
    good = {k: v for k, v in res.items()
            if v["mdd"] < base["mdd"] - 1e-6 and v["ir"] >= base["ir"] - 0.05}
    if good:
        for k, v in sorted(good.items(), key=lambda kv: kv[1]["mdd"]):
            print("     ⭐ **%s %s** ⇒ 回撤 **%.2f%%**（⚠ 基准 %.2f%%）· IR **%+.2f**（⚠ 基准 %+.2f）"
                  % (k[0], k[1], v["mdd"] * 100, base["mdd"] * 100, v["ir"], base["ir"]))
    else:
        print("     ⛔ **无算子同时满足**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **阈值是我先验选的**（⛔ 未搜）⇒ ⚠ 但也没在留出段调 ✓")
    print("     ② ⚠ 波动目标用**过去 20 日**（⚠ 无前视 ✓）")
    print("     ③ ⚠ 未含**滑点**（⚠ 且择时会**增加换手** ⇒ ⚠ 成本被低估）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
