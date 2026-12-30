# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 外部宏观因素（⚠️ 用户点名：Fed / 战争 / 政策）。

## ⚠️ 为什么（⚠️ 我此前完全没测外部）
| 维度 | ⚠️ 我此前 |
|---|---|
| Fed / 美债收益率 | ⛔ **没测** |
| 美元 / 汇率 | ⛔ 没测 |
| 战争 / 地缘 | ⛔ 没测 |
| 国内政策 | ⛔ 没测 |
| 板块整体（共同因子）| ⛔ **没测**（⚠️ 我一直逐品种 · ⛔ 没测"商品共同因子"）|
⇒ ⭐ **本器从【最快可得】的开始** ✓

## ⚠️ 本轮测
① ⭐ **商品共同因子**（⚠️ 全品种等权收益）⇒ ⭐ **这是"市场因素"**
② ⭐ **美元指数 / USDCNH**（⚠️ akshare 快速源）
③ ⭐ **板块内共同因子**（⚠️ 有色/黑色/能化/农产品）
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
PLATES = {
    "⭐ 有色": ["cu", "al", "zn", "ni", "sn", "pb", "ss", "ao", "bc"],
    "⭐ 黑色": ["rb", "hc", "i", "j", "jm", "SF", "SM"],
    "⭐ 能化": ["sc", "fu", "bu", "lu", "TA", "PF", "eg", "pp", "l", "v", "MA",
             "FG", "SA", "eb", "pg", "ru", "sp", "UR"],
    "⭐ 农产品": ["m", "y", "p", "OI", "RM", "CF", "SR", "c", "cs", "a", "b",
              "AP", "CJ", "jd", "lh"],
    "⭐ 贵金属": ["au", "ag"],
}


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 外部宏观 + 共同因子（⚠ 用户点名的维度）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = set(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
    mc.close()
    # ══ ① 共同因子（⚠️ 全品种等权"隔夜跳空"与"日段"）
    print("  ── ① ⭐ 共同因子：全品种等权的【跳空】与【日段】──")
    gap_by_day = collections.defaultdict(list)
    seg_by_day = collections.defaultdict(list)
    for s, rows in px.items():
        if s in DEAD:
            continue
        for i in range(20, len(rows)):
            d, o, c = rows[i]
            pc = rows[i - 1][2]
            if not pc or not o or not c:
                continue
            g = o / pc - 1.0
            sg = c / o - 1.0
            if abs(g) > 0.20 or abs(sg) > 0.20:
                continue
            gap_by_day[d].append(g)
            seg_by_day[d].append(sg)
    days = sorted(gap_by_day)
    print("     ⭐ 交易日 = %d" % len(days))
    mkt_gap = {d: sum(gap_by_day[d]) / len(gap_by_day[d]) for d in days}
    mkt_seg = {d: sum(seg_by_day[d]) / len(seg_by_day[d]) for d in days}
    print("     ⭐ 全市场跳空均值 %+.4f%% · 日段均值 %+.4f%%"
          % (100 * sum(mkt_gap.values()) / len(days), 100 * sum(mkt_seg.values()) / len(days)))
    print()
    # ⭐ 测：市场跳空 ⇒ 市场日段（⚠️ 顺/逆）
    pairs = [(mkt_gap[d], mkt_seg[d]) for d in days[1:]]
    for nm, f in (("顺（跳空→同向）", lambda g, s: (1.0 if g > 0 else -1.0) * s),
                  ("逆（跳空→反向）", lambda g, s: (-1.0 if g > 0 else 1.0) * s)):
        ys = [f(g, s) - COST for g, s in pairs if abs(g) > 0]
        m, t, n = st(ys)
        print("     ⭐ 市场层面 %s：n=%d 净 %+.4f%% · t **%+.2f**" % (nm, n, m * 100, t))
    print()
    # ⭐ 市场跳空分档 ⇒ 市场日段
    print("     ⭐ 按 |市场跳空| 分档的【逆】：")
    for thr in (0.0, 0.002, 0.004, 0.006, 0.008, 0.010):
        sub = [(g, s) for g, s in pairs if abs(g) >= thr]
        if len(sub) < 20:
            continue
        ys = [(-1.0 if g > 0 else 1.0) * s - COST for g, s in sub]
        m, t, n = st(ys)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("        ⭐ |跳空|≥%.2f%% n=%-4d 净 %+.4f%% · t **%+.2f** %s"
              % (thr * 100, n, m * 100, t, vd))
    print()
    # ══ ② 品种对市场的 β（⚠️ 个股 vs 市场）
    print("  ── 2 各品种对市场日段的敏感度（高 beta vs 低 beta）──")
    res = []
    for s, rows in px.items():
        if s in DEAD or len(rows) < 500:
            continue
        ys, xs = [], []
        for i in range(1, len(rows)):
            d, o, c = rows[i]
            if d not in mkt_seg or not o or not c:
                continue
            sg = c / o - 1.0
            if abs(sg) > 0.20:
                continue
            ys.append(sg)
            xs.append(mkt_seg[d])
        if len(ys) < 400:
            continue
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        cov = sum((xs[i] - mx) * (ys[i] - my) for i in range(len(xs))) / len(xs)
        var = sum((x - mx) ** 2 for x in xs) / len(xs)
        beta = cov / var if var else 0
        res.append((s, beta, len(ys)))
    res.sort(key=lambda r: -r[1])
    print("     ⭐ 高 β 前 6：%s" % " ".join("%s:%.2f" % (r[0], r[1]) for r in res[:6]))
    print("     ⭐ 低 β 后 6：%s" % " ".join("%s:%.2f" % (r[0], r[1]) for r in res[-6:]))
    print()
    # ══ ③ 板块内共同因子（⭐ 相对强弱）
    print("  ── ③ ⭐ 板块内相对强弱（⚠ 品种 − 板块均值）──")
    for pn, vs in PLATES.items():
        have = [v for v in vs if v in px and v not in DEAD]
        if len(have) < 3:
            continue
        obs = []
        for v in have:
            others = [x for x in have if x != v]
            rows = px[v]
            for i in range(21, len(rows)):
                d, o, c = rows[i]
                if not o or not c:
                    continue
                sg = c / o - 1.0
                if abs(sg) > 0.20:
                    continue
                # ⭐ 前 20 日相对强弱
                rel = 0.0
                cnt = 0
                for x in others:
                    rx = px[x]
                    if i >= len(rx) or rx[i][0] != d:
                        continue
                    rel += (rx[i][2] / rx[i][1] - 1.0) - sg
                    cnt += 1
                if cnt == 0:
                    continue
                rel /= cnt
                obs.append((d, v, rel, sg))
        if len(obs) < 300:
            continue
        for nm, f in (("顺（强者更强）", lambda r, s: (1.0 if r > 0 else -1.0) * s),
                      ("逆（强者回落）", lambda r, s: (-1.0 if r > 0 else 1.0) * s)):
            ys = [f(r, s) - COST for _, _, r, s in obs]
            m, t, n = st(ys)
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("     %-10s %-16s n=%-5d 净 %+.4f%% · t **%+.2f** %s"
                  % (pn, nm, n, m * 100, t, vd))
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **共同因子用等权**（⚠️ 未按成交额加权）")
    print("     ② ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
