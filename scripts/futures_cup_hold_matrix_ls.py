# -*- coding: utf-8 -*-
"""⭐⭐⭐ 持有期矩阵【市场中性版】—— ⚠ 区分 α 与 β 的**唯一**做法。

## 为什么必须做（⚠ 上一步矩阵暴露的致命混淆）
`futures_cup_hold_matrix.py` 实测留出段 `H=60`：
| 族 | t（H=60） |
|---|---|
| `rev_5` | **+5.48** |
| `atr_pct` | **+7.66** |
| `cs_spread` | **+8.00** |
| `brk_60` | **+7.31** |
⇒ ⚠ **几乎每一族都是正的** —— ⭐ **这不可能是 alpha** ✓
⭐ **成因**：我的检验是**只做多、无对冲** ⇒
⚠ 只要**留出段商品整体上涨**，**所有只做多族都会"显著"** ⇒ ⛔ **那是 β，不是 α** ✓

## 本器做什么
⭐ **同样的持有期矩阵，但组合改为【多空对冲】**：
- 做多**分数前 N**、做空**分数后 N** ⇒ ⭐ **市场敞口 ≈ 0** ✓
- ⚠ 成本**双减**（⚠ 两条腿都换手）⇒ ⚠ 如实加进去 ✓
- ⭐ 若某族在**对冲后**仍显著 ⇒ ⭐ **那才是 α** ✓
- ⛔ 若对冲后**普遍归零** ⇒ ⭐ **说明我先前测到的"信号"基本是 β** ✓

## ⚠ 与 `rev5_anatomy` 那次的矛盾（⚠ 必须解释）
⚠ 我先前实测「**多空反而更差**」（−8.62%）——
⭐ 但那次是**持 3 日、全量重构、按信号强弱排名** ⇒ ⚠ 与本次**同族同口径**吗？
⇒ ⭐ **本次是同一族的系统性矩阵** ⇒ 若结论不同，⭐ **要以矩阵为准**（⚠ 覆盖更全）✓
"""
from __future__ import annotations

import argparse
import collections
import csv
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
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"

FAMS = ["rev_5", "rev_20", "mom_12_1", "mom_3_1", "vol_z", "oi_chg", "atr_pct",
        "brk_20", "brk_60"]
HOLDS = [1, 3, 5, 10, 20, 60]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=8)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--cost-bps", type=float, default=0.70)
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
    idx: dict[str, dict] = {sym: {x[0]: i for i, x in enumerate(s)} for sym, s in S.items()}

    HMAX = max(HOLDS)
    raw: dict[str, dict[str, dict[str, float]]] = {f: collections.defaultdict(dict) for f in FAMS}
    for sym, s in S.items():
        if len(s) < 300:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(300, len(s) - HMAX - 1):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            raw["rev_5"][d][sym] = -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0
            raw["rev_20"][d][sym] = -(cl[i] / cl[i - 20] - 1.0) if cl[i - 20] else 0.0
            raw["mom_12_1"][d][sym] = cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0
            raw["mom_3_1"][d][sym] = (cl[i - 21] / cl[i - 63] - 1.0) if cl[i - 63] else 0.0
            raw["vol_z"][d][sym] = vz
            raw["oi_chg"][d][sym] = (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0
            raw["atr_pct"][d][sym] = -atr
            raw["brk_20"][d][sym] = 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0
            raw["brk_60"][d][sym] = 1.0 if cl[i] > max(hi[i - 60:i]) else 0.0

    z: dict[str, dict[str, dict[str, float]]] = {f: {} for f in FAMS}
    for f in FAMS:
        for d, m in raw[f].items():
            if len(m) < 16:
                continue
            vals = list(m.values())
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
            z[f][d] = {k: (v - mu) / sd for k, v in m.items()}

    print("⭐ 持有期矩阵【**市场中性版**】—— ⚠ 区分 α 与 β")
    print("═" * 92)
    print("  ⚠ 只做多版在 H=60 上**每族都正**（rev_5 +5.48 · atr_pct +7.66 · cs_spread +8.00）")
    print("  ⇒ ⭐ 那更像 **β**（⚠ 留出段商品普涨）⇒ ⛔ **本器做多空对冲把它剥掉** ✓")
    print("  TOPN=%d（每腿）· 成本 %.2f bps/边 × **两条腿** · 留出段 > %s"
          % (a.topn, a.cost_bps, a.train_end))
    print()

    def leg_ret(sym, d, hold):
        i = idx.get(sym, {}).get(d)
        if i is None or i + hold >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][3], S[sym][i + hold][3]
        return (p1 / p0 - 1.0) if p0 and p1 else None

    def series(f: str, hold: int) -> dict:
        out = {}
        for d, m in z[f].items():
            if len(m) < 2 * a.topn:
                continue
            order = sorted(m.items(), key=lambda kv: -kv[1])
            longs = [s for s, _v in order[:a.topn]]
            shorts = [s for s, _v in order[-a.topn:]]
            rl = [r for s in longs for r in [leg_ret(s, d, hold)] if r is not None]
            rs = [r for s in shorts for r in [leg_ret(s, d, hold)] if r is not None]
            if not rl or not rs:
                continue
            gross = sum(rl) / len(rl) - sum(rs) / len(rs)
            # ⚠ 成本：⚠ 两条腿各换一次 ⇒ 双边 × 2
            cost = 2 * 2 * a.cost_bps / 10000.0
            out[d] = gross - cost
        return out

    def stats(ser: dict, lo: str, hi: str | None = None) -> dict:
        vals = [v for d, v in ser.items() if d > lo and (hi is None or d <= hi)]
        if len(vals) < 25:
            return {"t": 0.0, "n": len(vals)}
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        return {"t": mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0, "n": len(vals)}

    ser = {f: {h: series(f, h) for h in HOLDS} for f in FAMS}
    print("  ── 训练段 t（市场中性）──")
    print("  %-11s %s" % ("族", " ".join("H=%-5d" % h for h in HOLDS)))
    print("  " + "─" * 86)
    ttr = {}
    for f in FAMS:
        ttr[f] = {}
        row = []
        for h in HOLDS:
            st = stats(ser[f][h], "1900-01-01", a.train_end)
            ttr[f][h] = st["t"]
            row.append("%+6.2f" % st["t"])
        print("  %-11s %s" % (f, " ".join(row)))
    print()
    print("  ── ⭐ 留出段 t（市场中性）──")
    print("  %-11s %s" % ("族", " ".join("H=%-5d" % h for h in HOLDS)))
    print("  " + "─" * 86)
    tho = {}
    for f in FAMS:
        tho[f] = {}
        row = []
        for h in HOLDS:
            st = stats(ser[f][h], a.train_end)
            tho[f][h] = st["t"]
            mark = "⚠" if 1.5 <= abs(st["t"]) <= 2.5 else " "
            row.append("%+6.2f%s" % (st["t"], mark))
        print("  %-11s %s" % (f, " ".join(row)))
    print("  ⚠ 「⚠」= 边际带 `|t|∈[1.5,2.5]` ⇒ ⭐ 不许下硬结论")
    print()
    print("  ── ⭐⭐⭐ 判读（⚠ 本器的核心产出）──")
    n_pos = sum(1 for f in FAMS for h in HOLDS if tho[f][h] > 0)
    n_neg = sum(1 for f in FAMS for h in HOLDS if tho[f][h] < 0)
    n_sig = sum(1 for f in FAMS for h in HOLDS if abs(tho[f][h]) > 2 and
                not (1.5 <= abs(tho[f][h]) <= 2.5))
    tot = len(FAMS) * len(HOLDS)
    print("     正 t 格子 **%d/%d** · 负 t 格子 **%d/%d** · |t|>2.5 的格子 **%d/%d**"
          % (n_pos, tot, n_neg, tot, n_sig, tot))
    print("     ⭐ 若正负格子**接近各半** ⇒ ⭐ **对冲后方向没了 ⇒ 先前测到的多是 β** ✓")
    print()
    print("     一致正（训练段与留出段**全为正**）的族：")
    found = False
    for f in FAMS:
        if all(ttr[f][h] > 0 for h in HOLDS) and all(tho[f][h] > 0 for h in HOLDS):
            print("       ⭐ **%s**" % f)
            found = True
    if not found:
        print("       （⛔ 一个都没有）")
    print()
    print("     一致负（两段**全为负**）的族：")
    found = False
    for f in FAMS:
        if all(ttr[f][h] < 0 for h in HOLDS) and all(tho[f][h] < 0 for h in HOLDS):
            print("       ⛔ **%s** ⇒ ⭐ 这个才敢说无效" % f)
            found = True
    if not found:
        print("       （无）")
    print()
    print("  ⚠ 四条边界：")
    print("     ① ⚠ 对冲后**市场敞口≈0 但不严格中性**（⚠ 各品种 β 不同）")
    print("     ② ⚠ 成本按**双边×两腿**算（⚠ 保守）")
    print("     ③ ⚠ 各持有期样本长度不同 ⇒ t **不完全可比**")
    print("     ④ ⛔ 本器**不挑最好格子**；⚠ 且按本仓 §5 **单口径不下活/死结论** ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
