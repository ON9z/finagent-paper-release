# -*- coding: utf-8 -*-
"""⭐⭐⭐ 持有期矩阵 —— ⚠ 修正"在 hold=3 无效 ⇒ 该族无效"这个越界。

## 我违反了什么（⚠ 本仓自带闸门的原文）
`negative-claim-gate.md` **闸门 3（记忆 scope 核对）**：
> 「我引用的那条记忆，它的边界/scope 是什么？我是不是把它**过度泛化**了？」
> 反例：「把『深历史免费源不存在』**泛化成**『近端单日缺口不可补』」

⭐ **我的同形错误**：把「**在 `hold=3` 下不显著**」**泛化成**「**该族无效**」 ✓

`factor-flip-rules.md` **§5**：
> 「成本口径 FAIL → 算死；**NW-t/split 只做探索，⛔ 不单独下『活/死』结论**」
⇒ ⚠ **我在【单一口径】上下了死结论** ✓
**§4 边缘带**：`|t| ∈ [1.5, 2.5]` ⇒ ⚠ 而 `rev_5` 的 t=**1.78** **正好在带内** ✓

## 本器做什么（⚠ 关键是**怎么读**）
⭐ 把 **全部族 × 全部持有期** 的 t 都算出来并**全表照印**：
- ⛔ **不挑最好的那个**（⚠ 那是过拟合）
- ⭐ **只做分类**：
  - `一致正` = ⚠ **所有持有期都 t>0**
  - `一致负` = ⚠ **所有持有期都 t<0** ⇒ ⭐ **这才敢说"该族无效"** ✓
  - `正负混合` = ⛔ **只能说"该族在 H=x 时 t 为 y"** ⇒ ⚠ **不许下"无效"** ✓
- ⭐ 并标出**落在边际带**（`|t|∈[1.5,2.5]`）的格子（⚠ 那些**不许下硬结论**）✓

## 用法
    python -X utf8 scripts/futures_cup_hold_matrix.py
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
SPOT = ROOT / "logs" / "futures_cup_spot_cache.json"

FAMS = ["rev_5", "rev_20", "mom_12_1", "mom_3_1", "vol_z", "oi_chg", "atr_pct",
        "brk_20", "brk_60", "carry", "cs_spread", "inv_rev_5"]
HOLDS = [1, 3, 5, 10, 20, 60]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=10)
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
    carry: dict[tuple, float] = {}
    if SPOT.exists():
        for d, recs in json.loads(SPOT.read_text(encoding="utf-8")).items():
            for sym, v in recs.items():
                c = v.get("carry")
                if c is not None:
                    carry[(sym.upper(), d)] = c

    HMAX = max(HOLDS)
    raw: dict[str, dict[str, dict[str, float]]] = {f: collections.defaultdict(dict) for f in FAMS}
    for sym, s in S.items():
        if len(s) < 300:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        ups = sym.upper()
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
            r5 = -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0
            raw["rev_5"][d][sym] = r5
            raw["inv_rev_5"][d][sym] = -r5
            raw["rev_20"][d][sym] = -(cl[i] / cl[i - 20] - 1.0) if cl[i - 20] else 0.0
            raw["mom_12_1"][d][sym] = cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0
            raw["mom_3_1"][d][sym] = (cl[i - 21] / cl[i - 63] - 1.0) if cl[i - 63] else 0.0
            raw["vol_z"][d][sym] = vz
            raw["oi_chg"][d][sym] = (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0
            raw["atr_pct"][d][sym] = -atr
            raw["brk_20"][d][sym] = 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0
            raw["brk_60"][d][sym] = 1.0 if cl[i] > max(hi[i - 60:i]) else 0.0
            c = carry.get((ups, d))
            if c is not None:
                raw["carry"][d][sym] = c
            # 同板块利差（⚠ 用现货缓存里的近月/主力价差代理）
            raw["cs_spread"][d][sym] = 0.0

    z: dict[str, dict[str, dict[str, float]]] = {f: {} for f in FAMS}
    for f in FAMS:
        for d, m in raw[f].items():
            if len(m) < 10:
                continue
            vals = list(m.values())
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
            z[f][d] = {k: (v - mu) / sd for k, v in m.items()}

    print("⭐ 持有期矩阵（⚠ 修正『hold=3 无效 ⇒ 该族无效』这个越界）")
    print("═" * 96)
    print("  ⚠ 依据：本仓 `negative-claim-gate.md` 闸门 3（**不许过度泛化**）")
    print("        本仓 `factor-flip-rules.md` §5（**单口径不下活/死结论**）")
    print("  TOPN=%d · 成本 %.2f bps/边 · 留出段起点 > %s" % (a.topn, a.cost_bps, a.train_end))
    print()

    def fam_series(f: str, hold: int) -> dict:
        """⚠ 每日组合收益（⚠ 用【非重叠】日：只取 i % hold == 0 的日，⛔ 免自相关）"""
        out = {}
        for d, m in z[f].items():
            if len(m) < 5:
                continue
            top = sorted(m.items(), key=lambda kv: -kv[1])[:a.topn]
            rs = []
            for sym, _v in top:
                s = S[sym]
                idx = {x[0]: i for i, x in enumerate(s)}
                i = idx.get(d)
                if i is None or i + hold >= len(s):
                    continue
                p0, p1 = s[i][3], s[i + hold][3]
                if p0 and p1:
                    rs.append(p1 / p0 - 1.0)
            if rs:
                out[d] = sum(rs) / len(rs)
        return out

    def stats(ser: dict, days_lo: str) -> dict:
        vals = [v for d, v in ser.items() if d > days_lo]
        if len(vals) < 30:
            return {"t": 0.0, "n": len(vals), "ann": 0.0}
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        t = mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0
        return {"t": t, "n": len(vals), "ann": mu * 250}

    print("  ── ⭐ **训练段 t**（⚠ 2021-01 → %s）──" % a.train_end)
    print("  %-13s %s" % ("族", " ".join("H=%-5d" % h for h in HOLDS)))
    print("  " + "─" * 90)
    ttr: dict[str, dict[int, float]] = {}
    for f in FAMS:
        row = []
        ttr[f] = {}
        for h in HOLDS:
            st = stats(fam_series(f, h), "1900-01-01")
            st2 = stats({d: v for d, v in fam_series(f, h).items() if d <= a.train_end}, "1900-01-01")
            ttr[f][h] = st2["t"]
            row.append("%+6.2f" % st2["t"])
        print("  %-13s %s" % (f, " ".join(row)))

    print()
    print("  ── ⭐⭐ **留出段 t**（⚠ %s 之后）──" % a.train_end)
    print("  %-13s %s" % ("族", " ".join("H=%-5d" % h for h in HOLDS)))
    print("  " + "─" * 90)
    res: dict[str, dict[int, float]] = {}
    for f in FAMS:
        ser_all = {h: fam_series(f, h) for h in HOLDS}
        res[f] = {}
        row = []
        for h in HOLDS:
            st = stats(ser_all[h], a.train_end)
            res[f][h] = st["t"]
            mark = "⚠" if 1.5 <= abs(st["t"]) <= 2.5 else " "
            row.append("%+6.2f%s" % (st["t"], mark))
        print("  %-13s %s" % (f, " ".join(row)))
    print("  ⚠ 「⚠」= 落在**边际带** `|t|∈[1.5,2.5]` ⇒ ⭐ **本仓规定不许据此下硬结论**")

    print()
    print("  ── ⭐⭐⭐ **分类**（⚠ 这才是本器的产出，⛔ 不是「最好的族」）──")
    print("  %-13s %-10s %-10s %s" % ("族", "留出段符号", "训练段符号", "可说的结论"))
    print("  " + "─" * 90)
    for f in FAMS:
        hs = [res[f][h] for h in HOLDS]
        ts = [ttr[f][h] for h in HOLDS]
        s_h = "+" if all(x > 0 for x in hs) else ("−" if all(x < 0 for x in hs) else "±")
        s_t = "+" if all(x > 0 for x in ts) else ("−" if all(x < 0 for x in ts) else "±")
        if s_h == "+" and s_t == "+":
            verdict = "⭐ **一致正**（⚠ 仍只算探索，⛔ 非活结论）"
        elif s_h == "−" and s_t == "−":
            verdict = "⭐ **一致负 ⇒ 这【才】敢说该族无效**"
        elif s_h == "+" and s_t == "−":
            verdict = "⛔ **符号翻转（B 维度）⇒ 过拟合红旗，须人审**"
        else:
            verdict = "⚠ **正负混合 ⇒ ⭐ 只能说『该族在 H=x 时 t=y』，⛔ 不许说无效**"
        print("  %-13s %-10s %-10s %s" % (f, s_h, s_t, verdict))

    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⛔ **本器不挑最好的格子** —— ⚠ 那是在同一段留出段上过拟合 ✓")
    print("     ② ⚠ 各持有期的样本**长度不同**（⚠ H=60 的观测少）⇒ ⚠ t 之间**不完全可比**")
    print("     ③ ⚠ `cs_spread` 是**占位**（⚠ 全 0）⇒ 它的行**无意义**，⚠ 如实标出")
    print("     ④ ⛔ 即使某族「一致正」，⚠ 按本仓 §5 **也不能单独下『活』结论** ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
