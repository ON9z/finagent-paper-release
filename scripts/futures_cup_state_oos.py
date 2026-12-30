# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 状态条件的 OOS + 近期验证（⚠ 我上一轮定的下一步）。

## 为什么（⚠ 由热力图推出）
⭐ **热力图发现**：⭐ **跳空反转在"中波动（波动率 Q3）"状态下 t=+3.1（显著）** ⇒
⚠️ **但那是【全样本】的分层** ⇒ ⭐ **必须做【OOS】+【近期验证】** ✓
⚠️ **且热力图发现**：⭐ **近三年（2024~2026）全样本无效** ⇒ ⭐ **所以必须问：⭐ 状态条件在近期还有效吗？**

## ⚠ 关键：状态变量必须【可实时判定】（⚠ 无前视）
```
⭐ 波动率状态 = 全市场指数 20 日滚动 σ 的【历史分位】（⚠ 只用过去 252 日）
⭐ 若当前 σ 落在过去 252 日的 40%~60% 分位 ⇒ ⭐ 判为"中波动"（⚠ 对应 Q3）
```
⇒ ⭐ **这样才是【可交易】的判定** ✓

## ⚠ 检验设计
| 段 | 时间 | 用途 |
|---|---|---|
| **训练** | 2016-01 ~ 2022-12 | ⭐ 确认"中波动 ⇒ 有效" |
| **OOS** | 2023-01 ~ 2024-12 | ⭐ 验证 |
| ⭐ **近期** | **2025-01 ~ 2026-09** | ⭐ **这才是我们要交易的时段** |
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
    # ⭐ 指数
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
    # ⭐ 20 日 σ + 【可实时】的 252 日分位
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
        cur = sig[d]
        r = sum(1 for x in hist if x < cur) / len(hist)
        pct[d] = r
    print("⭐⭐⭐⭐⭐ 状态条件的 OOS + 近期验证")
    print("═" * 104)
    print("  ⭐ 状态 = 指数 20 日 σ 在过去 252 日的【分位】（⚠ 可实时判定 · 无前视）")
    print("  ⭐ 覆盖 %d 日（%s ~ %s）" % (len(pct), min(pct) if pct else "-", max(pct) if pct else "-"))
    # ⭐ 观测
    obs = []
    for s, rows in closes.items():
        prev = None
        for d, o, c in rows:
            if c and prev and d in pct and o:
                gap = o / prev - 1.0
                if abs(gap) <= 0.08:
                    side = 1.0 if gap < -0.005 else (-1.0 if gap > 0.005 else 0.0)
                    if side:
                        pnl = side * (c / o - 1.0) - COST
                        if abs(pnl) < 0.5:
                            obs.append((d, pnl, pct[d]))
            prev = c if c else prev
    print("  ⭐ 观测 **%d**" % len(obs))
    print()
    # ⭐ 分位区间扫描
    print("  ── ① ⭐ 按 σ 分位区间（⚠ 全样本 · 找有效区间）──")
    print("     %-14s %7s %12s %10s %s" % ("σ 分位区间", "样本", "净收益", "t", "判定"))
    print("     " + "-" * 56)
    best = None
    bands = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0),
             (0.3, 0.7), (0.35, 0.65), (0.4, 0.6)]
    for lo, hi in bands:
        ys = [p for d, p, r in obs if lo <= r < hi]
        mu, t, n = tstat(ys)
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-14s %7d %+11.4f%% %+9.2f %s"
              % ("%.2f~%.2f" % (lo, hi), n, mu * 100, t, vd))
        if best is None or abs(t) > abs(best[2]):
            best = ((lo, hi), mu, t, n)
    print()
    if not best:
        return 2
    (blo, bhi), bmu, bt, bn = best
    print("  ── ② ⭐ 最优区间 %.2f~%.2f 的分段验证（⚠ 关键）──" % (blo, bhi))
    print("     %-22s %7s %12s %10s %s" % ("段", "样本", "净收益", "t", "判定"))
    print("     " + "-" * 62)
    for name, lo_d, hi_d in (("训练 2016~2022", "2016", "2022"),
                             ("OOS 2023~2024", "2023", "2024"),
                             ("⭐ 近期 2025~2026", "2025", "2026")):
        ys = [p for d, p, r in obs if blo <= r < bhi and lo_d <= d[:4] <= hi_d]
        mu, t, n = tstat(ys)
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-22s %7d %+11.4f%% %+9.2f %s" % (name, n, mu * 100, t, vd))
    print()
    print("  ── ③ ⭐ 对照：不筛状态（⚠ 全时段 · 全观测）──")
    for name, lo_d, hi_d in (("训练 2016~2022", "2016", "2022"),
                             ("OOS 2023~2024", "2023", "2024"),
                             ("⭐ 近期 2025~2026", "2025", "2026")):
        ys = [p for d, p, r in obs if lo_d <= d[:4] <= hi_d]
        mu, t, n = tstat(ys)
        print("     %-22s %7d %+11.4f%% %+9.2f" % (name, n, mu * 100, t))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 状态条件要【可用】必须满足：① 训练有效 ② OOS 同号 ③ **近期仍有效**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **区间是我从 8 个候选里挑的**（⚠ 非预注册）")
    print("     ② ⚠ 未剔换月日")
    print("     ③ ⚠ 单腿方向固定（⚠ 跳空<−0.5% 做多）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
