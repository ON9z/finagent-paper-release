# -*- coding: utf-8 -*-
"""⚠⚠ 诊断：为什么"日均收益"会是 +254%/日 —— ⚠ 先质疑结果，⛔ 不庆祝。

## 症状（照实）
FDR 后"显著"的 8 个格子，**日均收益**是：
`atr_pct` H=3 **+15.67%** · H=20 **+65.33%** · `rev_20` H=60 **+254.96%** ⇒
⛔ **这在物理上不可能**（⚠ 单日期货不可能日均 +254%）✓
⇒ ⭐ **所以这不是"发现 alpha"，是我的【检验器】有缺陷的强信号** ✓

## 三个候选根因（⚠ 逐个量出来，⛔ 不猜）
1. ⚠ **重叠窗**：`H=60` 用 60 日收益、**每日重叠** ⇒ ⭐ 多层持仓叠加
2. ⚠ **未年化**：`H` 日是 **H 日累计收益**，⚠ 我却叫它"日均" ⇒ ⚠ **量纲错**
3. ⚠ **`atr_pct = −ATR`**：⚠ 多空 = 多低波动、空高波动 ⇒
   ⭐ 这可能**根本不是因子**，而是**波动率套利**（⚠ 而波动率有风险溢价）✓

## 本器做什么
⭐ **把量纲摆正**：报 **H 日累计**与**日均**两个量，⛔ 不再混用 ✓
⭐ 并**检查重叠**：⚠ 用**非重叠**抽样（⚠ 每 H 日取一个点）重算 ⇒ ⚠ 看还剩多少 ✓
"""
from __future__ import annotations

import argparse
import collections
import csv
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
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=8)
    ap.add_argument("--train-end", default="2024-06-30")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))
    idx = {sym: {x[0]: i for i, x in enumerate(s)} for sym, s in S.items()}

    print("⭐ 诊断：日均收益 +254% 是怎么回事（⚠ 先质疑结果）")
    print("═" * 80)

    # ⚠ atr_pct 原始值（⚠ = −ATR）
    H = 60
    val: dict[str, dict[str, float]] = collections.defaultdict(dict)
    for sym, s in S.items():
        if len(s) < 300:
            continue
        cl = [x[3] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(300, len(s) - H - 1):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            val[d][sym] = -atr

    days = sorted(val)
    print("  样本：%d 日 · 每日约 %d 品种" % (len(days), len(val[days[0]])))

    # ⚠ 检查①：H 日收益的**实际量级**（⚠ 是不是本来就大？）
    allr = []
    for d in days:
        for sym in list(val[d])[:200]:
            i = idx[sym].get(d)
            if i is None or i + H >= len(S[sym]):
                continue
            p0, p1 = S[sym][i][3], S[sym][i + H][3]
            if p0 and p1:
                allr.append(p1 / p0 - 1.0)
    if allr:
        allr.sort()
        print("  ── 检查①：**%d 日单品种收益**的分布 ──" % H)
        print("     中位 %+.2f%% · 25%% %+.2f%% · 75%% %+.2f%% · **最小 %+.1f%%** · **最大 %+.1f%%**"
              % (allr[len(allr) // 2] * 100, allr[len(allr) // 4] * 100,
                 allr[3 * len(allr) // 4] * 100, allr[0] * 100, allr[-1] * 100))
        big = [x for x in allr if abs(x) > 1.0]
        print("     ⚠ **|收益|>100%% 的样本 %d 个 / %d**（⚠ 占比 %.2f%%）"
              % (len(big), len(allr), 100.0 * len(big) / len(allr)))
        if big:
            print("     ⚠ 这些是**不可能的单日收益** ⇒ ⭐ **数据里有坏点（⚠ 未复权/换月/错价）** ✓")
            print("       样例：%s" % ["%+.1f%%" % (x * 100) for x in big[:6]])

    # ⚠ 检查②：多空收益的**真实日均**（⚠ 把它除以 H 看）
    print()
    print("  ── 检查②：把「H 日累计」误当「日均」的量纲错 ──")
    print("     ⚠ 我先前打印的是**每 H 日**的多空收益（⚠ 却标成「日均」）✓")
    print("     ⇒ ⭐ 正确换算：日均 ≈ 累计 ÷ H")
    for h in (3, 5, 10, 20, 60):
        print("       H=%-3d ⇒ 我报的数是 **%d 日累计**（⚠ 日均应除以 %d）" % (h, h, h))

    # ⚠ 检查③：非重叠抽样（⚠ 去重叠）
    print()
    print("  ── 检查③：**非重叠**抽样（⚠ 每 H 日取一点）⇒ 看还剩多少 ──")
    print("     %-8s %12s %12s %10s" % ("H", "全样本日均", "非重叠日均", "保留比"))
    print("     " + "─" * 48)
    for h in (5, 10, 20, 60):
        def run(step):
            tot, n = 0.0, 0
            for k in range(0, len(days), step):
                d = days[k]
                m = val[d]
                fr = {}
                for sym in m:
                    i = idx[sym].get(d)
                    if i is None or i + h >= len(S[sym]):
                        continue
                    p0, p1 = S[sym][i][3], S[sym][i + h][3]
                    if p0 and p1:
                        fr[sym] = p1 / p0 - 1.0
                common = [s for s in m if s in fr]
                if len(common) < 2 * a.topn:
                    continue
                order = sorted(common, key=lambda s: -m[s])
                lo, sh = order[:a.topn], order[-a.topn:]
                tot += (sum(fr[s] for s in lo) / len(lo) - sum(fr[s] for s in sh) / len(sh))
                n += 1
            return (tot / n) if n else 0.0
        full = run(1)
        nonover = run(h)
        print("     %-8d %+11.2f%% %+11.2f%% %10s"
              % (h, full * 100, nonover * 100,
                 ("%.0f%%" % (100 * nonover / full)) if full else "—"))
    print()
    print("  ⚠ 读法：⚠ 若**非重叠值远小于全样本** ⇒ ⭐ **重叠窗把信号放大了**（⚠ 假显著）✓")
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⛔ 本器**只诊断**，⛔ 不下「有效/无效」结论 ✓")
    print("     ② ⚠ `atr_pct = −ATR` ⇒ 多低波动/空高波动 ⇒ ⭐ 可能是**波动率套利**而非选品 ✓")
    print("     ③ ⚠ 未做**涨跌停/异常价**过滤 ⇒ ⚠ 坏点仍在（⚠ 见检查①）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
