# -*- coding: utf-8 -*-
"""⭐⭐⭐ 自适应组合【成本敏感版】—— ⚠ 决定它到底是真信号还是被成本吃掉的假象。

## 为什么必须马上做（⚠ 不然上面的正数就是误导）
`futures_cup_adaptive.py` 实测（**未计成本**）：
| 模式 | 留出段年化 | Calmar |
|---|---|---|
| `perf` | +1.80% | +0.07 |
| **`invvol`** | **+6.34%** | **+0.43** |
| **`regime`** | **+8.17%** | **+0.40** |
⚠ 而赛制逐字：**手续费 = 交易所标准 × 1.5**
⇒ ⭐ **日频换仓**下，成本可能把 +6~8% 全部吃掉（⚠ 本仓已有一次教训：
   动量策略加 30bps/边 ⇒ **直接转负**）✓

## 成本口径（⚠ 我**没有**费率表 ⇒ 扫一个区间，找平衡点）
- `cost_bps` **单边**（⚠ 每个换仓品种算一次买或卖）
- ⭐ 关键量：**日均换手**（⚠ 本器直接报出来，才能判成本量级）
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import sqlite3
import sys
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
BASE_FAMS = ["mom_12_1", "mom_3_1", "rev_5", "oi_chg", "vol_z", "atr_pct", "brk_20"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebal", type=int, default=20)
    ap.add_argument("--look", type=int, default=120)
    ap.add_argument("--topk", type=int, default=3)
    ap.add_argument("--topn", type=int, default=5)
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
        "SELECT symbol, trade_date, high, low, close, volume, close_oi "
        "FROM futures_daily WHERE trade_date>='2019-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))

    fwd: dict[tuple, float] = {}
    for sym, s in S.items():
        for i in range(len(s) - 1):
            c0, c1 = s[i][3], s[i + 1][3]
            if c0 and c1:
                fwd[(sym, s[i][0])] = c1 / c0 - 1.0

    fams = BASE_FAMS + ["inv_" + f for f in BASE_FAMS]
    # ⭐ 记下每日持仓集合 ⇒ 才能算真实换手
    picks_by: dict[str, dict[str, list]] = {f: defaultdict(list) for f in fams}
    for sym, s in S.items():
        if len(s) < 260:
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
        for i in range(260, len(s) - 1):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            base = {
                "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                "mom_3_1": cl[i - 21] / cl[i - 63] - 1.0 if cl[i - 63] else 0.0,
                "rev_5": -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                "oi_chg": (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
                "vol_z": vz,
                "atr_pct": -atr,
                "brk_20": 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
            }
            for f, v in base.items():
                picks_by[f][d].append((v, sym))
                picks_by["inv_" + f][d].append((-v, sym))

    fam_ret: dict[str, dict[str, float]] = {f: {} for f in fams}
    fam_pick: dict[str, dict[str, tuple]] = {f: {} for f in fams}
    for f in fams:
        for d, lst in picks_by[f].items():
            if len(lst) < 8:
                continue
            lst = sorted(lst, reverse=True)
            sel = tuple(sy for _v, sy in lst[:a.topn])
            rs = [fwd[(sy, d)] for sy in sel if (sy, d) in fwd]
            if rs:
                fam_ret[f][d] = sum(rs) / len(rs)
                fam_pick[f][d] = sel

    days = sorted({d for f in fams for d in fam_ret[f]})
    byd: dict[str, list] = defaultdict(list)
    for (sy, d), r in fwd.items():
        byd[d].append(r)
    bench = {d: sum(rs) / len(rs) for d, rs in byd.items()}
    i_tr = next((i for i, d in enumerate(days) if d > a.train_end), len(days))

    def stats(f, upto):
        ds = days[max(0, upto - a.look):upto]
        rs = [fam_ret[f][d] for d in ds if d in fam_ret[f]]
        if len(rs) < 30:
            return 0.0, 0.0
        mu = sum(rs) / len(rs)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rs) / (len(rs) - 1))
        return mu, sd

    def weights(mode, upto):
        if mode == "perf":
            sc = sorted(((stats(f, upto)[0] / stats(f, upto)[1] if stats(f, upto)[1] > 0 else 0.0, f)
                         for f in fams), reverse=True)
            top = [f for s, f in sc[:a.topk] if s > 0]
            return {f: 1.0 / len(top) for f in top} if top else {}
        if mode == "invvol":
            iv = {f: 1.0 / stats(f, upto)[1] for f in fams if stats(f, upto)[1] > 0}
            tot = sum(iv.values()) or 1.0
            return {f: v / tot for f, v in iv.items()}
        ds = days[max(0, upto - 60):upto]
        bv = [bench[d] for d in ds if d in bench]
        if len(bv) < 20:
            return weights("invvol", upto)
        mu = sum(bv) / len(bv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in bv) / (len(bv) - 1)) or 1.0
        allsd = []
        for k in range(max(0, upto - 500), upto, 60):
            seg = [bench[d] for d in days[k:k + 60] if d in bench]
            if len(seg) > 10:
                m2 = sum(seg) / len(seg)
                allsd.append(math.sqrt(sum((x - m2) ** 2 for x in seg) / (len(seg) - 1)))
        med = sorted(allsd)[len(allsd) // 2] if allsd else sd
        return weights("invvol" if sd > med else "perf", upto)

    def run(mode, lo, hi, cost_bps):
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr, turns = [], []
        w, prev_hold = {}, set()
        for k in range(lo, hi):
            if (k - lo) % a.rebal == 0:
                w = weights(mode, k)
            if not w:
                dr.append(0.0)
                continue
            d = days[k]
            r = sum(wt * fam_ret[f].get(d, 0.0) for f, wt in w.items())
            # ⭐ 换手：各族当日选的品种集合的并集（按权重缩放）
            hold = set()
            for f in w:
                hold |= set(fam_pick[f].get(d, ()))
            turn = len(hold ^ prev_hold) / max(a.topn, 1)
            cost = turn * (cost_bps / 10000.0)
            dr.append(r - cost)
            turns.append(turn)
            prev_hold = hold
            nav *= (1.0 + r - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0,
                "turn": sum(turns) / max(len(turns), 1)}

    print("⭐ 自适应组合【成本敏感版】—— ⚠ 留出段，扫成本")
    print("═" * 82)
    tr = run("perf", 0, i_tr, 0.0)
    print("  日均换手（perf 模式）：%.2f 单位/日 ⇒ ⚠ 每单位 = 一次买或卖" % tr["turn"])
    print()
    print("  %-10s %8s %11s %10s %9s %8s" % ("模式", "成本bps", "留出年化", "最大回撤", "Calmar", "t"))
    print("  " + "─" * 62)
    for mode in ("perf", "invvol", "regime"):
        for cb in (0.0, 0.5, 1.0, 2.0, 3.0):
            r = run(mode, i_tr, len(days), cb)
            print("  %-10s %8.1f %+10.2f%% %9.2f%% %+8.2f %+7.2f"
                  % (mode, cb, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"]))
        print()
    print("  ⭐ 判据（⚠ 先写下来，⛔ 不事后编）：")
    print("     · 若 **1 bp/边** 下 Calmar 仍 > 0 ⇒ ⭐ **自适应是真的**（⚠ 但仍须过实盘形状）")
    print("     · 若 **0.5 bp/边** 下就转负 ⇒ ⚠ 成本吃掉全部 ⇒ ⛔ **不能上场**")
    print()
    print("  ⚠ 三条边界：① 成本口径是**扫的**（⛔ 我无费率表）")
    print("     ② 换手用「品种集合对称差 / topn」近似（⚠ 简化）")
    print("     ③ 仍是**机械式**动态 —— ⛔ 没有 LLM/新闻/基本面参与 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
