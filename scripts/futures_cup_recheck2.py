# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 二次重审：⭐ 按【四条新纪律】重审我判负的因子。

## 为什么（⚠ 用户的反复提醒）
⛔ **我的老毛病：⭐ 全样本平均 ⇒ 判负；⭐ 频率低 ⇒ 丢弃** ⇒
⭐ **而 σ 归一的翻案证明这两条都是错的** ✓

## ⚠ 四条新纪律（⚠ 每个因子都要过）
| # | 纪律 |
|---|---|
| **1** | ⭐ **逐品种 + 逐段时间**（⛔ 不看全样本平均就判）|
| **2** | ⭐ **毛/净对照**（⚠ 毛不显著才叫"无效"）|
| **3** | ⭐ **效应量 / 成本** 比（⚠ >10 才经济显著）|
| **4** | ⭐ **反向也测**（⚠ 若反向显著负 ⇒ 正向有效）|

## ⚠ 重审清单（⚠ 我此前"判负"里最可疑的几个）
| # | 因子 | 我此前的判决 | ⚠️ 可疑点 |
|---|---|---|---|
| **1** | ⭐ **长假跳空** | ⛔ "t=−0.16 + 频率太低" | ⚠️ **"频率低"不是无效的理由** |
| **2** | ⭐ **会员持仓多空比** | ⛔ "t=+2.02 + 未 OOS" | ⚠️ **只看全样本 + 未分方向** |
| **3** | ⭐ **跨市场（北向/两融/广度/涨停）** | ⛔ "无一过门坎" | ⚠️ **只看了单方向** |
| **4** | ⭐ **期限结构 carry** | ⛔ "样本不足 152" | ⚠️ **样本不足 ≠ 无效** |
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
    print("⭐⭐⭐⭐⭐ 二次重审（按四条新纪律）")
    print("═" * 104)

    # ══════ 因子 1：⭐ 长假跳空（⚠ 这次【逐次列出】+ 逐年 + 毛净 + 反向）
    print("  ══ ① 长假跳空（我此前因频率低丢弃）══")
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 2000 "
        "ORDER BY c DESC LIMIT 20")]
    print("     ⭐ 用 %d 个长历史品种" % len(syms))
    events = []
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        recs, prev = [], None
        for d, o, c in rows:
            if c and prev:
                recs.append((d, o, c, prev))
            prev = c if c else prev
        for i in range(1, len(recs)):
            d, o, c, pc = recs[i]
            pd = recs[i - 1][0]
            # ⭐ 长假判据：前一日与今日间隔 ≥ 4 个自然日
            try:
                import datetime as dt
                gap_days = (dt.date.fromisoformat(d) - dt.date.fromisoformat(pd)).days
            except Exception:
                continue
            if gap_days < 4 or not o or not pc:
                continue
            gap = o / pc - 1.0
            if abs(gap) > 0.15:
                continue
            seg = c / o - 1.0
            events.append((d, s, gap, seg, gap_days))
    print("     ⭐ 长假事件 = **%d** 个" % len(events))
    for nm, side_fn in (("顺跳空（延续）", lambda g: (1.0 if g > 0 else -1.0)),
                        ("逆跳空（反转）", lambda g: (-1.0 if g > 0 else 1.0))):
        ys = [side_fn(g) * seg for _, _, g, seg, _ in events]
        mu, t, n = st(ys)
        print("     ⭐ %s：毛 %+.4f%% · t **%+.2f** · n=%d" % (nm, mu * 100, t, n))
        # ⭐ 分档（⚠ 按 |跳空|）
        for lo, hi in ((0.0, 0.01), (0.01, 0.03), (0.03, 0.15)):
            sub = [side_fn(g) * seg for _, _, g, seg, _ in events if lo <= abs(g) < hi]
            if len(sub) < 10:
                continue
            m2, t2, n2 = st(sub)
            print("        ⭐ |跳空| %.0f~%.0f%%：毛 %+.4f%% · t **%+.2f** · n=%d"
                  % (lo * 100, hi * 100, m2 * 100, t2, n2))
        # ⭐ 逐年
        byy = collections.defaultdict(list)
        for d, _, g, seg, _ in events:
            byy[d[:4]].append(side_fn(g) * seg)
        yy = [(y, *st(v)) for y, v in byy.items() if len(v) >= 8]
        print("        ⭐ 逐年：%s" % " ".join("%s:%+.2f%%(t=%+.1f,n=%d)" % r for r in yy))
    print()

    # ══════ 因子 2：⭐ 会员持仓多空比（⚠ 分方向 + 分段）
    print("  ══ ② ⭐ 会员多空比（⚠ 我此前只测一个方向 + 全样本）══")
    rows = list(conn.execute(
        "SELECT trade_date, instrument, SUM(qty) FROM futures_member_ranking "
        "WHERE rank<=20 AND ranking_type='LONG' GROUP BY trade_date, instrument"))
    lng = collections.defaultdict(dict)
    for d, ins, q in rows:
        lng[ins][d] = q or 0.0
    rows = list(conn.execute(
        "SELECT trade_date, instrument, SUM(qty) FROM futures_member_ranking "
        "WHERE rank<=20 AND ranking_type='SHORT' GROUP BY trade_date, instrument"))
    sht = collections.defaultdict(dict)
    for d, ins, q in rows:
        sht[ins][d] = q or 0.0
    obs = []
    for ins in lng:
        if ins not in sht:
            continue
        v = "".join(ch for ch in ins if ch.isalpha()).lower()
        px = dict(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=?", (v,)))
        if len(px) < 300:
            continue
        ds = sorted(set(lng[ins]) & set(sht[ins]) & set(px))
        for i in range(61, len(ds) - 1):
            a1 = lng[ins][ds[i]]
            b1 = sht[ins][ds[i]]
            if not b1:
                continue
            ratio = a1 / b1
            hist = [lng[ins][ds[j]] / sht[ins][ds[j]] for j in range(i - 60, i)
                    if sht[ins][ds[j]]]
            if len(hist) < 40:
                continue
            mu0 = sum(hist) / len(hist)
            sd0 = math.sqrt(sum((x - mu0) ** 2 for x in hist) / (len(hist) - 1))
            if not sd0:
                continue
            z = (ratio - mu0) / sd0
            p0, p1 = px.get(ds[i]), px.get(ds[i + 1])
            if not p0 or not p1:
                continue
            r = p1 / p0 - 1.0
            if abs(r) > 0.12:
                continue
            obs.append((ds[i], v, z, r))
    print("     ⭐ 观测 = **%d**" % len(obs))
    for nm, sg in (("⭐ 反向（z 高 ⇒ 做空）", -1.0), ("⚠ 顺向（z 高 ⇒ 做多）", 1.0)):
        ys = [sg * (1.0 if z > 0 else -1.0) * r for _, _, z, r in obs]
        mu, t, n = st(ys)
        print("     ⭐ %s：毛 %+.4f%% · t **%+.2f**" % (nm, mu * 100, t))
    # ⭐ 按 |z| 分档（⚠ 反向）
    for lo, hi in ((0.5, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 99)):
        sub = [-1.0 * (1.0 if z > 0 else -1.0) * r for _, _, z, r in obs if lo <= abs(z) < hi]
        if len(sub) < 50:
            continue
        m2, t2, n2 = st(sub)
        print("        ⭐ |z| %.1f~%.1f（反向）：毛 %+.4f%% · t **%+.2f** · n=%d"
              % (lo, hi, m2 * 100, t2, n2))
    # ⭐ 分段
    for nm, lo, hi in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                       ("⭐ 2024~2026", "2024", "2026")):
        sub = [-1.0 * (1.0 if z > 0 else -1.0) * r for d, _, z, r in obs if lo <= d[:4] <= hi]
        if len(sub) < 50:
            continue
        m2, t2, n2 = st(sub)
        print("     ⭐ %s（反向）：毛 %+.4f%% · t **%+.2f** · n=%d" % (nm, m2 * 100, t2, n2))
    # ⭐ 逐品种
    byv = collections.defaultdict(list)
    for d, v, z, r in obs:
        byv[v].append(-1.0 * (1.0 if z > 0 else -1.0) * r)
    rws = [(v, *st(x)) for v, x in byv.items() if len(x) >= 100]
    pos = sum(1 for _, m2, _, _ in rws if m2 > 0)
    print("     ⭐ 逐品种：%d 个 · ⭐ **正 %d（%.0f%%）**" % (len(rws), pos, 100.0 * pos / len(rws) if rws else 0))
    conn.close()
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **长假判据（间隔 ≥4 日）是我自定**")
    print("     ② ⚠ **会员比用前 20 名合计**（⚠ 非全市场持仓）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
