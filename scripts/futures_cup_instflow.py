# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 迁移 A 股洞察：⭐ 期货"机构资金流"（会员持仓变化）。

## 为什么（⚠ 由 FinAgent 因子库推出）
⭐ FinAgent 因子库里 **`dt_inst_net`（龙虎榜机构净买入）· t=+20.89 · 累计 +8788%** ⇒
⭐ **说明"机构资金流"是 A 股最强因子** ⇒
⭐⭐ **而我在期货里有【会员持仓排名】** ⇒ ⭐ **可构造期货版"机构净流"** ✓
⚠️ **而我此前只测了【多空比的水平】（毛≈0）⇒ ⛔ 没测【变化】** ✓

## ⚠ 因子定义（⚠ 多个版本）
| 版本 | 定义 |
|---|---|
| **F1** | ⭐ `Δ(多头前20) − Δ(空头前20)`（⚠ 归一化）|
| **F2** | ⭐ `Δ(多头前20)`（⚠ 只多头）|
| **F3** | ⭐ `Δ(空头前20)`（⚠ 只空头 · 取负）|
| **F4** | ⭐ `(多−空)` 的【变化率】|
| **F5** | ⭐ 净流量的 **z 分**（⚠ 60 日）|
⚠️ **目标**：⭐ 次日夜盘段 `close(d)/open(d) − 1`（⚠ 与主策略同口径）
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
COST = 0.00020


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 迁移 A 股洞察：期货机构资金流（会员持仓变化）")
    print("═" * 104)
    # ⭐ 取 前 20 名 多/空 合计（⚠ 按品种代码与日期）
    agg = collections.defaultdict(dict)
    for rt, key in (("LONG", "L"), ("SHORT", "S")):
        for d, ins, q in conn.execute(
                "SELECT trade_date, instrument, SUM(qty) FROM futures_member_ranking "
                "WHERE rank<=20 AND ranking_type=? GROUP BY trade_date, instrument", (rt,)):
            v = "".join(ch for ch in ins if ch.isalpha()).lower()
            agg[(v, d)][key] = q or 0.0
    print("  ⭐ (品种,日期) 组合 = **%d**" % len(agg))
    # ⭐ 国内价格
    px = {}
    for s, in conn.execute("SELECT DISTINCT symbol FROM futures_daily"):
        px[s] = dict(conn.execute(
            "SELECT trade_date, open FROM futures_daily WHERE symbol=?", (s,)))
    cl = {}
    for s, in conn.execute("SELECT DISTINCT symbol FROM futures_daily"):
        cl[s] = dict(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=?", (s,)))
    conn.close()
    # ⭐ 建观测
    byv = collections.defaultdict(list)
    for (v, d), dd in agg.items():
        if "L" in dd and "S" in dd:
            byv[v].append((d, dd["L"], dd["S"]))
    obs = []
    for v, rows in byv.items():
        rows.sort()
        if v not in px or len(rows) < 100:
            continue
        for i in range(61, len(rows)):
            d, L, S = rows[i]
            dprev, Lp, Sp = rows[i - 1]
            if not Lp or not Sp:
                continue
            net = L - S
            netp = Lp - Sp
            dL = (L - Lp) / Lp
            dS = (S - Sp) / Sp
            dnet = net - netp
            # ⭐ z 分（⚠ 60 日）
            hist = [rows[j][1] - rows[j][2] for j in range(i - 60, i)]
            m0 = sum(hist) / len(hist)
            sd0 = math.sqrt(sum((x - m0) ** 2 for x in hist) / (len(hist) - 1))
            znet = (net - m0) / sd0 if sd0 else None
            histd = [(rows[j][1] - rows[j - 1][1]) - (rows[j][2] - rows[j - 1][2])
                     for j in range(i - 59, i)]
            m1 = sum(histd) / len(histd)
            sd1 = math.sqrt(sum((x - m1) ** 2 for x in histd) / (len(histd) - 1))
            zdnet = (dnet - m1) / sd1 if sd1 else None
            # ⭐ 目标：⚠ 次日夜盘段
            nds = [x for x in px[v] if x > d]
            if not nds:
                continue
            nd = min(nds)
            if nd not in cl[v] or not px[v].get(nd):
                continue
            seg = cl[v][nd] / px[v][nd] - 1.0
            if abs(seg) > 0.12:
                continue
            obs.append(dict(d=nd, v=v, dL=dL, dS=dS, dnet=dnet, znet=znet,
                            zdnet=zdnet, seg=seg))
    print("  ⭐ 观测 **%d** · 品种 **%d**" % (len(obs), len({x["v"] for x in obs})))
    print()
    print("  ── ⭐ 各版本（⚠ 全样本 · 顺/逆 都测）──")
    print("     %-22s %8s %12s %9s %10s" % ("因子", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 64)
    vers = [
        ("F1 Δ(多−空) 顺", lambda x: 1.0 if x["dnet"] > 0 else -1.0),
        ("F1 Δ(多−空) 逆", lambda x: -1.0 if x["dnet"] > 0 else 1.0),
        ("F2 Δ多头 顺", lambda x: 1.0 if x["dL"] > 0 else -1.0),
        ("F2 Δ多头 逆", lambda x: -1.0 if x["dL"] > 0 else 1.0),
        ("F3 Δ空头 顺(取负)", lambda x: -1.0 if x["dS"] > 0 else 1.0),
        ("F5 z(多−空) 逆", lambda x: (-1.0 if x["znet"] > 0 else 1.0) if x["znet"] is not None else 0.0),
        ("F5 z(多−空) 顺", lambda x: (1.0 if x["znet"] > 0 else -1.0) if x["znet"] is not None else 0.0),
    ]
    for nm, sf in vers:
        ys = [sf(x) * x["seg"] - COST for x in obs if sf(x) != 0]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.5 else "⛔")
        print("     %-22s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (nm, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ 分段
    print("  ── ⭐ F5 z(多−空) 逆 的分段（⚠ 最有希望的那个）──")
    for nm, lo, hi in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                       ("⭐ 2024~2026", "2024", "2026")):
        sub = [x for x in obs if lo <= x["d"][:4] <= hi
               and x["znet"] is not None and abs(x["znet"]) > 1.5]
        ys = [(-1.0 if x["znet"] > 0 else 1.0) * x["seg"] - COST for x in sub]
        mu, t, n = st(ys)
        print("     ⭐ %-14s n=%-5d 净 %+.4f%% · t **%+.2f**" % (nm, n, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **会员排名只覆盖部分品种**（⚠ 且非全市场持仓）")
    print("     ② ⚠ **排名数据发布【当日盘后】** ⇒ ⚠️ 已在无前视下使用")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
