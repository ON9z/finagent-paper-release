# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 正确的换月识别：⭐ 用【持仓量（OI）跳变】而不是成交量。

## 为什么（⚠ 我刚发现我此前的判据【方向错了】）
⭐ 实测 `eg` 的换月日（2026-09-29）：
| 日期 | close | oi | 判定 |
|---|---|---|---|
| 09-28 | 5763 | 89,475 | 旧主力 |
| ⭐ **09-29** | **5241** | **64,332** | ⭐ **换月日**（⚠ 价格 −9.06% · 持仓 −28%）|
| 09-30 | 5284 | **292,698** | ⭐ 新主力（⚠ 持仓暴增 4.5 倍）|
⇒ ⭐⭐ **即：主力切换的签名 = 【价格不连续 + 持仓量大幅变化】** ✓
⛔ **而我此前的判据"量比 < 80%"方向是错的** —— ⚠️ **换月日成交量【放大】而非缩小** ✓

## ⚠ 正确的判据（⚠ 多档，看哪个能保住信号又不失真）
| 判据 | 内容 |
|---|---|
| **R0** | ⭐ **无过滤**（⚠ 基准）|
| **R1** | `\|跳空\| > 10%`（⚠ 我最早的）|
| **R2** | ⭐ `\|OI 变化\| > 15%` |
| **R3** | ⭐ `\|OI 变化\| > 25%` |
| **R4** | ⭐ `\|跳空\| > 6%` **且** `\|OI 变化\| > 15%` |
| **R5** | ⭐ `\|跳空\| > 4%` **且** `\|OI 变化\| > 20%` |
⇒ ⭐ **判据：⭐ 找一个"剔掉假跳空但保住近 3 年显著性"的档** ✓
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
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
COST = 0.00020


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 5:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    data = {}
    for s in syms:
        data[s] = list(conn.execute(
            "SELECT trade_date, open, close, volume, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
    conn.close()
    print("⭐⭐⭐⭐⭐ 正确的换月识别：用【持仓量 OI 跳变】")
    print("═" * 104)

    def build(rule: str, thr: float = 2.5):
        out = []
        for s, rows in data.items():
            recs, prev = [], None
            for d, o, c, v, oi in rows:
                if c and prev:
                    recs.append((d, o, c, prev, v, oi))
                prev = c if c else prev
            for i in range(21, len(recs)):
                d, o, c, pc, v, oi = recs[i]
                if not o or not pc or not c:
                    continue
                gap = o / pc - 1.0
                # ⭐ OI 变化（⚠ 当日收盘持仓 vs 前日收盘持仓）
                oi_prev = recs[i - 1][5]
                oich = (abs(oi - oi_prev) / oi_prev) if (oi and oi_prev) else None
                # ⭐ 换月过滤（⚠ 多档）
                if rule == "R1" and abs(gap) > 0.10:
                    continue
                if rule == "R2" and oich is not None and oich > 0.15:
                    continue
                if rule == "R3" and oich is not None and oich > 0.25:
                    continue
                if rule == "R4":
                    if abs(gap) > 0.06 and (oich is not None and oich > 0.15):
                        continue
                    if abs(gap) > 0.10:
                        continue
                if rule == "R5":
                    if abs(gap) > 0.04 and (oich is not None and oich > 0.20):
                        continue
                    if abs(gap) > 0.10:
                        continue
                w = [recs[k][2] / recs[k][3] - 1.0 for k in range(i - 20, i)]
                mu = sum(w) / len(w)
                sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
                if not sd:
                    continue
                z = gap / sd
                if abs(z) <= thr or abs(z) > 8:
                    continue
                out.append((d, s, (-1.0 if z > 0 else 1.0) * (c / o - 1.0) - COST, z))
        return out

    print("  ── ① ⭐ 多档判据（⚠ 阈 2.5）──")
    print("     %-6s %8s %12s %9s %10s %s" % ("判据", "数量", "净收益", "t", "品种数", "正比例"))
    print("     " + "-" * 62)
    for rule, desc in (("R0", "无过滤"), ("R1", "|跳空|>10%"),
                       ("R2", "|OI 变化|>15%"), ("R3", "|OI 变化|>25%"),
                       ("R4", "gap>6% 且 OI>15%"), ("R5", "gap>4% 且 OI>20%")):
        o = build(rule)
        ys = [x[2] for x in o]
        mu, t, n = st(ys)
        bys = collections.defaultdict(list)
        for d, s, p, z in o:
            bys[s].append(p)
        rows = [(s, *st(v)) for s, v in bys.items() if len(v) >= 15]
        pos = sum(1 for _, m2, _, _ in rows if m2 > 0)
        print("     %-6s %8d %+11.4f%% %+8.2f %9d %8.0f%%  %s"
              % (rule, n, mu * 100, t, len(rows),
                 100.0 * pos / len(rows) if rows else 0, desc))
    print()
    # ⭐ ② 关键：分段（⚠ 用 R5 与 R1 对照）
    for rule in ("R1", "R5"):
        o = build(rule)
        print("  ── ② ⭐ 判据 %s 的分段 ──" % rule)
        for nm, lo, hi in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                           ("⭐ 2024~2026", "2024", "2026")):
            ys = [x[2] for x in o if lo <= x[0][:4] <= hi]
            mu, t, n = st(ys)
            print("     ⭐ %-14s n=%-5d 净 %+.4f%% · t **%+.2f**" % (nm, n, mu * 100, t))
        bys = collections.defaultdict(list)
        for d, s, p, z in o:
            bys[s].append(p)
        rows = [(s, *st(v)) for s, v in bys.items() if len(v) >= 15]
        print("     ⭐ 品种 %d · 正 %d（%.0f%%）"
              % (len(rows), sum(1 for _, m2, _, _ in rows if m2 > 0),
                 100.0 * sum(1 for _, m2, _, _ in rows if m2 > 0) / len(rows) if rows else 0))
        print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **OI 阈值是我自定的**（⚠ 无官方换月日）")
    print("     ② ⚠ **主连无合约信息** ⇒ ⛔ 无法 100% 精确剔换月")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
