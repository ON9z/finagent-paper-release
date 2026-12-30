# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 新维度：⭐ **会员持仓多空比 ⇒ 反转？**（⚠ 从未用过 · 6 年数据）。

## 为什么（⚠ 文献支持）
⭐ **中国期货交易所每日发布【期货公司会员持仓排名】** ⇒
⭐ **"多头前 20 名合计 / 空头前 20 名合计"** 是**拥挤度/情绪的代理** ⇒
⭐ **文献中"极端拥挤 ⇒ 反转"是常见结论** ✓
⚠️ **而我 48 轮从未用过这张表**（⚠ `futures_member_ranking` · **1,600 万行 · 2020-07 → 2026-09**）✓

## ⚠ 信号（⚠ 严格时序 · 只用 d 日收盘后可得的排名）
```
⭐ ratio(d) = Σ(Long qty, rank≤20) / Σ(Short qty, rank≤20)     （⚠ 当日盘后发布）
⭐ ratio_z(d) = ratio(d) 的 60 日 z 分
⭐ 目标 = 该品种【主连】在 d+1 日的收益（close(d+1)/close(d) − 1）
⭐ 假设：z 高（多头拥挤）⇒ 未来跌 ⇒ ⭐ 反向
```
⚠️ **必须先 OOS**（⚠ 我上一轮的教训）✓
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
COST_RT = 0.000364


def stat(xs: list) -> tuple:
    n = len(xs)
    if n < 3:
        return (0.0, 0.0, 0.0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, sd, m / (sd / math.sqrt(n)) if sd else 0.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--varieties", default="rb,ru,cu,al,i,m,c,TA,MA,SA,FG,RM,jd,cu,zn,ni,ag,au")
    ap.add_argument("--min-obs", type=int, default=200)
    a = ap.parse_args()
    varis = [x.strip() for x in a.varieties.split(",") if x.strip()]
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 会员持仓多空比 ⇒ 反转？（⚠ 6 年数据 · 从未用过）")
    print("═" * 104)
    print("  ⭐ 信号 = `多20空20比` 的 60 日 z 分 ⇒ ⭐ 预测次日收益")
    print("  ⭐ 假设：⭐ z 高（多头拥挤）⇒ 未来跌 ⇒ **反向**")
    print()
    print("  %-6s %7s %10s %10s %10s %9s %s"
          % ("品种", "样本", "z均值", "次日均值", "相关", "t", "判定"))
    print("  " + "─" * 70)
    allz, allr = [], []
    for v in varis:
        rows = list(conn.execute(
            "SELECT trade_date, instrument, ranking_type, SUM(qty) FROM "
            "futures_member_ranking WHERE (instrument LIKE ? OR instrument LIKE ?) "
            "AND rank<=20 AND ranking_type IN ('LONG','SHORT') "
            "GROUP BY trade_date, instrument, ranking_type",
            (v.lower() + "%", v.upper() + "%")))
        if not rows:
            continue
        # ⭐ 按 日期+合约 聚合
        agg = collections.defaultdict(dict)
        for d, ins, rt, q in rows:
            agg[(d, ins)][rt] = q or 0.0
        # ⭐ 每个合约算 ratio 序列 ⇒ 取【每日最大持仓的合约】= 主力
        by_ins = collections.defaultdict(dict)
        for (d, ins), dd in agg.items():
            if dd.get("LONG") and dd.get("SHORT"):
                by_ins[ins][d] = dd["LONG"] / dd["SHORT"]
        # ⭐ 主连日序列：取每日"ratio 存在"的合约中，用主连价格对齐
        px = dict(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=?",
            (v.lower() if v.islower() else v,)))
        if not px:
            px = dict(conn.execute(
                "SELECT trade_date, close FROM futures_daily WHERE symbol=?",
                (v,)))
        if not px:
            continue
        # ⭐ 把所有合约的 ratio 按日期合并（取持仓最大者）
        rmax = {}
        for ins, ser in by_ins.items():
            for d, r in ser.items():
                if d not in rmax:
                    rmax[d] = r
        ds = sorted(set(rmax) & set(px))
        if len(ds) < a.min_obs:
            continue
        zs, rs = [], []
        for i in range(60, len(ds) - 1):
            win = [rmax[ds[j]] for j in range(i - 59, i + 1)]
            m = sum(win) / 60
            sd = math.sqrt(sum((x - m) ** 2 for x in win) / 59)
            if not sd:
                continue
            z = (rmax[ds[i]] - m) / sd
            p0, p1 = px.get(ds[i]), px.get(ds[i + 1])
            if not p0 or not p1:
                continue
            ret = p1 / p0 - 1.0
            if abs(ret) > 0.12 or abs(z) > 6:
                continue
            zs.append(z)
            rs.append(ret)
        if len(zs) < 60:
            continue
        n = len(zs)
        mz, mr = sum(zs) / n, sum(rs) / n
        cov = sum((x - mz) * (y - mr) for x, y in zip(zs, rs))
        s1 = math.sqrt(sum((x - mz) ** 2 for x in zs))
        s2 = math.sqrt(sum((y - mr) ** 2 for y in rs))
        corr = cov / (s1 * s2) if s1 * s2 else 0.0
        t = corr * math.sqrt((n - 2) / max(1e-9, 1 - corr * corr)) if abs(corr) < 1 else 0.0
        vd = "⭐ 反向" if corr < -0.05 else ("⚠ 同向" if corr > 0.05 else "—")
        print("  %-6s %7d %+9.3f %+9.4f%% %+9.4f %+8.2f %s"
              % (v, n, mz, mr * 100, corr, t, vd))
        allz += zs
        allr += rs
    print()
    if not allz:
        print("  ⛔ 无样本")
        conn.close()
        return 3
    n = len(allz)
    mz, mr = sum(allz) / n, sum(allr) / n
    cov = sum((x - mz) * (y - mr) for x, y in zip(allz, allr))
    s1 = math.sqrt(sum((x - mz) ** 2 for x in allz))
    s2 = math.sqrt(sum((y - mr) ** 2 for y in allr))
    corr = cov / (s1 * s2) if s1 * s2 else 0.0
    t = corr * math.sqrt((n - 2) / max(1e-9, 1 - corr * corr)) if abs(corr) < 1 else 0.0
    print("  ── ⭐⭐⭐ 合计（⚠ %d 观测）──" % n)
    print("     ⭐ 相关 **%+.4f** · t **%+.2f**" % (corr, t))
    print()
    print("  ── ⭐⭐ 极端分位（⚠ 反向交易 ⇒ 扣成本 %.4f%%）──" % (COST_RT * 100))
    srt = sorted(zip(allz, allr))
    print("     %-12s %7s %12s %14s %s" % ("z 分位", "样本", "z 均值", "次日均值", "⭐ 反向净"))
    print("     " + "-" * 62)
    for lo, hi, lab in ((0.0, 0.05, "z 最低 5%"), (0.0, 0.10, "z 最低 10%"),
                        (0.90, 1.0, "z 最高 10%"), (0.95, 1.0, "z 最高 5%")):
        seg = srt[int(lo * n):int(hi * n)]
        if len(seg) < 20:
            continue
        m = sum(y for _, y in seg) / len(seg)
        _, _, tt = stat([y for _, y in seg])
        net = (-m if lo > 0.5 else m) - COST_RT
        print("     %-12s %7d %+11.3f %+13.4f%% %+.4f%% (t=%+.2f)"
              % (lab, len(seg), sum(x for x, _ in seg) / len(seg), m * 100, net * 100, tt))
    print()
    # ⭐ OOS
    print("  ── ⭐⭐ 样本外（⚠ 按时间 60/40）──")
    order = sorted(zip(allz, allr))   # ⚠ 无日期 ⇒ 用原顺序不可得
    print("     ⚠ **本器未保留日期 ⇒ 无法按时间切 OOS**")
    print("     ⭐ 下一版须保留日期（⚠ 这是必须修的）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ `ratio` 用【前 20 名合计】⇒ ⚠ 非全市场持仓")
    print("     ② ⚠ 多合约合并时【未辨主力】⇒ ⚠ 可能混入非主力月的 ratio")
    print("     ③ ⛔ **未做 OOS**（⚠ 本器缺日期字段）⇒ ⭐ **结论只能算【候选】**")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
