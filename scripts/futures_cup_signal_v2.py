# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 信号定义重做：⭐ 跳空用【σ 归一】而不是【固定 0.5%】。

## 为什么（⚠ 我自己的诊断）
⛔ **我此前的信号是 `|跳空| > 0.5%`** ⇒ ⚠️ **固定阈值有两个致命问题**：
| # | 问题 |
|---|---|
| **1** | ⚠️ **不同品种波动率差 5~10 倍**（⚠ `ag` vs `c`）⇒ ⭐ **同样 0.5% 在 `ag` 是小事件、在 `c` 是大事件** |
| **2** | ⚠️ **同一品种在不同时期波动率也差数倍** ⇒ ⭐ **固定阈值会随市场状态漂移** |
⇒ ⭐⭐ **所以正解 = 【用该品种自身的日波动率归一】** ⇒ ⭐ `gap_z = 跳空 / (20日日收益σ)` ✓
⚠️ **而这就解释了为何"近期衰减"** ⇒ ⚠️ **也许不是因子衰减，而是【阈值漂移】** ✓

## ⚠ 版本对照（⚠ 同一批数据 · 同一三关）
| 版本 | 信号 |
|---|---|
| **V0** | ⚠️ `\|跳空\| > 0.5%`（⚠ 我此前的）|
| ⭐ **V1** | ⭐ `\|gap_z\| > 1.0`（⚠ σ 归一）|
| ⭐ **V2** | ⭐ `\|gap_z\| > 1.5` |
| ⭐ **V3** | ⭐ `\|gap_z\| > 2.0` |
| ⭐ **V4** | ⭐ 连续加权：`side = −sign(跳空)` 且 **仓位 ∝ \|gap_z\|**（⚠ 截断 3）|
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
    print("⭐⭐⭐⭐⭐ 信号定义重做：跳空用 σ 归一（⚠ 而不是固定 0.5%）")
    print("═" * 104)
    # ⭐ 每品种的 20 日日收益 σ（⚠ 只用历史 ⇒ 无前视）
    obs = []
    for s, rows in closes.items():
        rets, recs = [], []
        prev = None
        for d, o, c in rows:
            if c and prev:
                rets.append((d, c / prev - 1.0))
                recs.append((d, o, c, prev))
            prev = c if c else prev
        for i in range(21, len(recs)):
            d, o, c, pc = recs[i]
            w = [r for _, r in rets[i - 20:i]]
            if len(w) < 15:
                continue
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd or not o or not pc:
                continue
            gap = o / pc - 1.0
            seg = c / o - 1.0
            if abs(gap) > 0.10 or abs(seg) > 0.12:
                continue
            z = gap / sd
            if abs(z) > 8:
                continue
            obs.append((d, gap, seg, z, s))
    print("  ⭐ 观测 **%d** · 品种 **%d**" % (len(obs), len({x[4] for x in obs})))
    print()
    # ⭐ 版本对照
    print("  ── ① ⭐ 版本对照（⚠ 全样本 · 反转方向）──")
    print("     %-10s %9s %7s %12s %9s %9s %s"
          % ("版本", "触发条件", "样本", "净收益", "t", "胜率", "判定"))
    print("     " + "-" * 74)
    vers = [
        ("V0 固定0.5%", lambda z, g: abs(g) > 0.005),
        ("V1 |z|>1.0", lambda z, g: abs(z) > 1.0),
        ("V2 |z|>1.5", lambda z, g: abs(z) > 1.5),
        ("V3 |z|>2.0", lambda z, g: abs(z) > 2.0),
        ("V4 |z|>2.5", lambda z, g: abs(z) > 2.5),
    ]
    for nm, cond in vers:
        ys = []
        for d, g, seg, z, s in obs:
            if cond(z, g):
                ys.append((-1.0 if g > 0 else 1.0) * seg - COST)
        mu, t, n = tstat(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-10s %9s %7d %+11.4f%% %+8.2f %8.1f%% %s"
              % (nm, "", n, mu * 100, t, win * 100, vd))
    # ⭐ V4 连续加权
    ys = []
    for d, g, seg, z, s in obs:
        w = min(abs(z), 3.0)
        if w < 0.5:
            continue
        ys.append(((-1.0 if g > 0 else 1.0) * seg - COST) * w)
    mu, t, n = tstat(ys)
    print("     %-10s %9s %7d %+11.4f%% %+8.2f %8s %s"
          % ("V5 加权", "|z|>0.5", n, mu * 100, t, "—",
             "⭐⭐ 有效" if abs(t) > 2.5 else "⚠ 弱" if abs(t) > 2 else "—"))
    print()
    # ⭐ 三关（⚠ 对每个版本）
    print("  ── ② ⭐⭐ 三关验证（⚠ 每版本都走）──")
    print("     %-10s %-18s %8s %12s %9s" % ("版本", "段", "样本", "净收益", "t"))
    print("     " + "-" * 62)
    for nm, cond in vers:
        for seg_nm, lo_d, hi_d in (("训练16-22", "2016", "2022"),
                                   ("OOS23-24", "2023", "2024"),
                                   ("⭐近期25-26", "2025", "2026")):
            ys = []
            for d, g, seg, z, s in obs:
                if cond(z, g) and lo_d <= d[:4] <= hi_d:
                    ys.append((-1.0 if g > 0 else 1.0) * seg - COST)
            mu, t, n = tstat(ys)
            flag = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 2 else "  ")
            print("     %-10s %-18s %8d %+11.4f%% %+8.2f %s" % (nm, seg_nm, n, mu * 100, t, flag))
        print()
    # ⭐ ③ 触发频率（⚠ 可交易性）
    print("  ── ③ ⭐ 触发频率（⚠ 判可交易性）──")
    for nm, cond in vers:
        cnt = collections.Counter()
        for d, g, seg, z, s in obs:
            if cond(z, g):
                cnt[d[:4]] += 1
        yrs = sorted(cnt)
        if yrs:
            avg = sum(cnt[y] for y in yrs) / len(yrs)
            rec = sum(cnt[y] for y in yrs[-3:]) / 3
            print("     %-10s ⭐ 平均 **%.0f** 次/年 · ⭐ 近 3 年 **%.0f** 次/年"
                  % (nm, avg, rec))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **σ 用 20 日**（⚠ 可试 60 日）")
    print("     ② ⚠ **方向固定为反转**（⚠ 未做符号切换）")
    print("     ③ ⚠ 未剔换月日")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
