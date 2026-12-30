# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 状态依赖的【符号切换】：⭐ 低波动反转 · 高波动延续？

## 为什么（⚠ 由上一轮数据直接指出）
| σ 分位区间 | 跳空反转的净收益 | t |
|---|---|---|
| 0.20~0.40 | **+0.0943%** | +3.36 |
| 0.40~0.60 | +0.0701% | +2.06 |
| **0.60~0.80** | ⚠️ **−0.0568%** | −1.52 |
| **0.80~1.00** | ⚠️ **−0.0472%** | −1.36 |
⇒ ⭐ **即：低波动区为正、高波动区为负** ⇒
⭐⭐ **假设 H：⭐ 低波动 ⇒ 跳空【反转】；高波动 ⇒ 跳空【延续】** ✓

## ⚠ 检验（⚠ 三关）
```
⭐ 规则 R：⭐ σ分位 < 0.5 ⇒ 反转方向；σ分位 ≥ 0.5 ⇒ 延续方向
⭐ 关 1：训练 2016~2022 是否有效
⭐ 关 2：OOS 2023~2024 是否同号
⭐ 关 3：⭐ 近期 2025~2026 是否仍有效
```
⚠️ **并做【参数敏感性】**（⚠ 阈值 0.4/0.5/0.6 都要看 · ⛔ 不挑最好的）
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


def tstat(ys: list) -> tuple:
    n = len(ys)
    if n < 20:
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
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
        "ORDER BY c DESC LIMIT 40")]
    closes = {}
    for s in syms:
        closes[s] = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
    conn.close()
    bydate = collections.defaultdict(list)
    for s, rows in closes.items():
        prev = None
        for d, o, c in rows:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    bydate[d].append(r)
            prev = c if c else prev
    idx = {d: sum(v) / len(v) for d, v in bydate.items() if len(v) >= 10}
    ds = sorted(idx)
    sig = {}
    for i in range(20, len(ds)):
        w = [idx[ds[j]] for j in range(i - 19, i + 1)]
        m = sum(w) / 20
        sig[ds[i]] = math.sqrt(sum((x - m) ** 2 for x in w) / 19)
    pct = {}
    for i in range(252, len(ds)):
        d = ds[i]
        hist = [sig[ds[j]] for j in range(i - 252, i) if ds[j] in sig]
        if len(hist) < 200:
            continue
        pct[d] = sum(1 for x in hist if x < sig[d]) / len(hist)
    # ⭐ 观测：⭐ 记录 (日期, 跳空, 日段)
    raw = []
    for s, rows in closes.items():
        prev = None
        for d, o, c in rows:
            if c and prev and d in pct and o:
                gap = o / prev - 1.0
                if abs(gap) <= 0.08:
                    seg = c / o - 1.0
                    if abs(seg) < 0.12 and abs(gap) > 0.005:
                        raw.append((d, gap, seg, pct[d]))
            prev = c if c else prev
    print("⭐⭐⭐⭐⭐ 状态依赖的符号切换：低波动反转 · 高波动延续？")
    print("═" * 104)
    print("  ⭐ 观测 **%d** · 覆盖 %s ~ %s" % (len(raw), min(r[0] for r in raw), max(r[0] for r in raw)))
    print()
    # ⭐ 参数敏感性
    print("  ── ① ⭐ 参数敏感性（⚠ 阈值 0.4 / 0.5 / 0.6）──")
    print("     %-8s %-10s %7s %12s %10s %s"
          % ("阈值", "方向规则", "样本", "净收益", "t", "判定"))
    print("     " + "-" * 66)
    for thr in (0.4, 0.5, 0.6):
        for name, mode in (("低反转/高延续", "switch"), ("全反转", "rev"),
                           ("全延续", "mom")):
            ys = []
            for d, gap, seg, r in raw:
                if mode == "rev":
                    side = -1.0 if gap > 0 else 1.0
                elif mode == "mom":
                    side = 1.0 if gap > 0 else -1.0
                else:
                    side = (-1.0 if gap > 0 else 1.0) if r < thr else (1.0 if gap > 0 else -1.0)
                ys.append(side * seg - COST)
            mu, t, n = tstat(ys)
            vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
            print("     %-8.1f %-10s %7d %+11.4f%% %+9.2f %s" % (thr, name, n, mu * 100, t, vd))
        print()
    # ⭐ 三段验证（⚠ 用 switch 规则 · 阈值 0.5）
    print("  ── ② ⭐ 三段验证（⚠ switch 规则 · 阈值 0.5）──")
    print("     %-22s %7s %12s %10s %s" % ("段", "样本", "净收益", "t", "判定"))
    print("     " + "-" * 62)
    for nm, lo_d, hi_d in (("训练 2016~2022", "2016", "2022"),
                           ("OOS 2023~2024", "2023", "2024"),
                           ("⭐ 近期 2025~2026", "2025", "2026")):
        ys = []
        for d, gap, seg, r in raw:
            if not (lo_d <= d[:4] <= hi_d):
                continue
            side = (-1.0 if gap > 0 else 1.0) if r < 0.5 else (1.0 if gap > 0 else -1.0)
            ys.append(side * seg - COST)
        mu, t, n = tstat(ys)
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-22s %7d %+11.4f%% %+9.2f %s" % (nm, n, mu * 100, t, vd))
    print()
    print("  ── ③ ⭐ 分段拆解：低波动段 vs 高波动段（⚠ 阈值 0.5）──")
    print("     %-14s %-22s %7s %12s %10s" % ("σ 状态", "段", "样本", "净收益", "t"))
    print("     " + "-" * 70)
    for lab, cond in (("低 σ（<0.5）", lambda r: r < 0.5), ("高 σ（≥0.5）", lambda r: r >= 0.5)):
        for nm, lo_d, hi_d in (("训练", "2016", "2022"), ("OOS", "2023", "2024"),
                               ("近期", "2025", "2026")):
            ys = []
            for d, gap, seg, r in raw:
                if not cond(r) or not (lo_d <= d[:4] <= hi_d):
                    continue
                side = -1.0 if gap > 0 else 1.0        # ⚠ 只看反转方向
                ys.append(side * seg - COST)
            mu, t, n = tstat(ys)
            print("     %-14s %-22s %7d %+11.4f%% %+9.2f" % (lab, nm, n, mu * 100, t))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 三关全过（训练有效 · OOS 同号 · 近期有效）⇒ ⭐ **可用**")
    print("     ⚠ 否则 ⇒ ⭐ **仅供研究**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **阈值与规则是我事后选的**（⚠ 非预注册）")
    print("     ② ⚠ 未剔换月日")
    print("     ③ ⚠ 成本用 rb 实测（⚠ 换品种会变）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
