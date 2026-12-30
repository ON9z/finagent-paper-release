# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A1 + A10：层3 的【换月污染占比】+【涨跌停不可执行】（⚠️ LLM 批评）。

## ⚠️ LLM 的批评（⚠️ 原文要点）
| # | 批评 | ⭐ 检验 |
|---|---|---|
| **A1** | ⚠️ "KQ.m@ 未复权，换月日主连跳空会被算进当日收益，而跳空日恰好可能与 CL 大动日重合。用单合约或后复权重算。对比换月日 vs 非换月日。若换月日贡献占比 >30% 或去掉换月日后 t 掉到 <2，结论不成立" | ⭐ **剔换月日重算 + 报占比** |
| **A10** | ⚠️ "CL 大动后国内品种次日可能一字板，你无法在开盘价成交。标记建仓日开盘触及涨跌停的样本，剔除后重算" | ⭐ **标记涨跌停日 + 剔除重算** |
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


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ A1 换月污染占比 + A10 涨跌停不可执行")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol, oi = {}, {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
        o = [r[6] for r in px[s] if r[6]]
        if o:
            o.sort()
            oi[s] = o[len(o) // 2]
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
    print("  ⭐ 品种 %d · CL %d 日" % (len(keep), len(cds)))
    print()
    # ⭐ 建全样本观测（⚠️ 标记换月 + 涨跌停）
    obs = []
    n_roll = 0
    for s in keep:
        rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
        for i in range(1, len(rows)):
            d, o, h, l, c, v, o_ = rows[i]
            prev = rows[i - 1]
            cand = [x for x in cds if x <= prev[0]]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            # ⭐ 换月标记（⚠️ OI 跳 >20% 或 |跳空|>4%）
            isroll = False
            if prev[6] and o_ and abs(o_ - prev[6]) / prev[6] > 0.20:
                isroll = True
            elif prev[4] and abs(o / prev[4] - 1.0) > 0.04:
                isroll = True
            if isroll:
                n_roll += 1
            # ⭐ 涨跌停标记（⚠️ 开盘即接近当日高低 = 一字板特征）
            rng = h - l
            limit = False
            if rng > 0:
                # ⭐ 开盘在当日最高或最低的 0.5% 内 ⇒ 疑似无法反向成交
                if (o - l) / rng < 0.02 or (h - o) / rng < 0.02:
                    limit = True
            obs.append((d, s, seg, fr, isroll, limit))
    print("  ⭐ 观测 = **%d** · 其中换月日 %d（%.1f%%）· 疑似涨跌停 %d（%.1f%%）"
          % (len(obs), n_roll, 100.0 * n_roll / len(obs),
             sum(1 for x in obs if x[5]),
             100.0 * sum(1 for x in obs if x[5]) / len(obs)))
    print()
    # ══ A1：⭐ 剔换月
    print("  ── A1 ⭐ 换月污染占比（⚠ LLM 判据：贡献 >30% 或剔后 t<2 ⇒ 不成立）──")
    ys_all = [(1.0 if x[3] > 0 else -1.0) * x[2] - COST for x in obs]
    m0, t0, n0 = tstat(ys_all)
    ys_nr = [(1.0 if x[3] > 0 else -1.0) * x[2] - COST for x in obs if not x[4]]
    m1, t1, n1 = tstat(ys_nr)
    ys_r = [(1.0 if x[3] > 0 else -1.0) * x[2] - COST for x in obs if x[4]]
    m2, t2, n2 = tstat(ys_r)
    print("     ⭐ 全样本：n=%-6d 每笔 %+.4f%% · t=**%+.2f**" % (n0, m0 * 100, t0))
    print("     ⭐ **剔换月**：n=%-6d 每笔 %+.4f%% · t=**%+.2f**（⚠️ 变化 %+.2f）"
          % (n1, m1 * 100, t1, t1 - t0))
    print("     ⚠️ 只看换月日：n=%-6d 每笔 %+.4f%% · t=%+.2f" % (n2, m2 * 100, t2))
    contrib = (m2 * n2 - m1 * n1) / (m0 * n0) * 100 if m0 * n0 else 0
    print("     ⭐ 换月日对总收益的**贡献占比 = %.1f%%**（⚠️ 判据 >30%% ⇒ 可疑）" % contrib)
    if t1 > 2.5 and contrib < 30:
        print("     ⭐ **剔换月后仍 t=%.2f 且贡献 %.1f%% < 30%% ⇒ ⭐ 不是换月污染**" % (t1, contrib))
    else:
        print("     ⛔ **不满足判据 ⇒ ⚠️ 需重新审视**")
    print()
    # ══ A10：⭐ 剔涨跌停
    print("  ── A10 ⭐ 涨跌停不可执行（⚠ LLM 判据：剔除比例 >5% 且收益主要来自这些日 ⇒ 不可执行）──")
    ys_lf = [(1.0 if x[3] > 0 else -1.0) * x[2] - COST for x in obs if not x[5]]
    m3, t3, n3 = tstat(ys_lf)
    pct = 100.0 * sum(1 for x in obs if x[5]) / len(obs)
    print("     ⭐ **剔疑似涨跌停**：n=%-6d 每笔 %+.4f%% · t=**%+.2f**（⚠️ 变化 %+.2f）"
          % (n3, m3 * 100, t3, t3 - t0))
    print("     ⭐ 剔除比例 = **%.1f%%**" % pct)
    if t3 > 2.5:
        print("     ⭐ **剔后仍 t=%.2f ⇒ ⭐ 不是涨跌停驱动**" % t3)
    print()
    # ══ ⭐ 两个一起剔（⭐ 最严）
    print("  ── ⭐⭐ 同时剔换月 + 涨跌停（⭐ 最严）──")
    ys_both = [(1.0 if x[3] > 0 else -1.0) * x[2] - COST for x in obs
               if not x[4] and not x[5]]
    m4, t4, n4 = tstat(ys_both)
    win = sum(1 for y in ys_both if y > 0) / n4 if n4 else 0
    print("     ⭐ n=%-6d 每笔 %+.4f%% · t=**%+.2f** · 胜率 %.1f%%" % (n4, m4 * 100, t4, win * 100))
    # ⭐ 逐年（⭐ 最严）
    byy = collections.defaultdict(list)
    for x in obs:
        if not x[4] and not x[5]:
            byy[x[0][:4]].append((1.0 if x[3] > 0 else -1.0) * x[2] - COST)
    print("     ⭐ 逐年：")
    for y in sorted(byy):
        m, t, n = tstat(byy[y])
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("        %s n=%-5d 每笔 %+.4f%% · t=**%+.2f** %s" % (y, n, m * 100, t, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    if t4 > 2.5:
        print("     ⭐⭐ **最严口径仍 t=%.2f ⇒ ⭐ 层3 通过 A1 与 A10**" % t4)
    else:
        print("     ⛔ **最严口径 t=%.2f ⇒ ⚠️ 需重新审视**" % t4)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **换月判据用 OI 跳>20% 或 |跳空|>4%**（⚠️ 代理 · 非官方换月日）")
    print("     ② ⚠ **涨跌停用【开盘在当日区间极值 2% 内】代理**（⚠️ 非真涨跌停价）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
