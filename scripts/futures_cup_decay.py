# -*- coding: utf-8 -*-
"""⭐⭐ 信号【逐年衰减】诊断 —— 回答「是信号死了，还是留出段只是倒霉？」

## 为什么先做这一件（⚠ 比网格搜更便宜、信息量更大）
留出段（2024-07 → 2026-09）等权组合 **年化 −2.99%**，而训练段 +1.79%。
⚠ 两种解释，**处置完全不同**：
- **① 信号随时间衰减**（⚠ 商品因子拥挤/失效）⇒ ⭐ **再搜组合也没用**，该换方向
- **② 只是那一段倒霉**（⚠ 商品整体走熊/震荡）⇒ ⭐ 组合与风控**仍有价值**
⇒ ⭐ 本器把**逐年**绩效摆出来（**含基准**），让这两者**可区分** ✓

## 口径（⚠ 写死，⛔ 不留隐含选择）
- 族 = 与 `futures_cup_combo.py` 同一组（⚠ 已剔马甲：`ma_gap`/`rev_20` 相关 −0.794）
- 每日：取该族横截面分数**最高**的 `N` 个品种，**等权**，吃**次日**收益
- **基准**：全品种**等权次日收益** ⇒ ⭐ 用来区分「族的 alpha 变了」还是「整个商品变了」
- ⚠ 这是**日频简化**（⛔ 不是组合那套多日持仓）⇒ 但**逐年可比**，足以判衰减 ✓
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
GAPS = ROOT / "logs" / "futures_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FAMS = ["mom_12_1", "mom_3_1", "rev_5", "oi_chg", "vol_z", "atr_pct", "brk_20"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=5)
    ap.add_argument("--since", default="2019-01-01")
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
        "FROM futures_daily WHERE trade_date>=? ORDER BY symbol, trade_date", (a.since,)))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))

    # ── ① 全局 (sym, date) -> 次日收益 ──
    fwd: dict[tuple, float] = {}
    for sym, s in S.items():
        for i in range(len(s) - 1):
            c0, c1 = s[i][3], s[i + 1][3]
            if c0 and c1:
                fwd[(sym, s[i][0])] = c1 / c0 - 1.0

    # ── ② 逐族逐日分数（⚠ 只留最高 N 个的 (date, sym)）──
    picks: dict[str, dict[str, list]] = {f: defaultdict(list) for f in FAMS}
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
            vals = {
                "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                "mom_3_1": cl[i - 21] / cl[i - 63] - 1.0 if cl[i - 63] else 0.0,
                "rev_5": -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                "oi_chg": (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
                "vol_z": vz,
                "atr_pct": -atr,
                "brk_20": 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
            }
            for f, v in vals.items():
                picks[f][d].append((v, sym))

    # ── ③ 逐族逐日组合收益（⚠ 横截面排序后取前 N）──
    fam_ret: dict[str, dict[str, float]] = {}
    for f in FAMS:
        for d, lst in picks[f].items():
            if len(lst) < 8:
                continue
            lst.sort(reverse=True)
            rs = [fwd[(sy, d)] for _v, sy in lst[:a.topn] if (sy, d) in fwd]
            if rs:
                fam_ret.setdefault(d, {})[f] = sum(rs) / len(rs)

    # ── ④ 基准：全品种等权 ──
    bench: dict[str, float] = {}
    byd: dict[str, list] = defaultdict(list)
    for (sy, d), r in fwd.items():
        byd[d].append(r)
    for d, rs in byd.items():
        bench[d] = sum(rs) / len(rs)

    # ── ⑤ 逐年汇总 ──
    years = sorted({d[:4] for d in bench})
    print("⭐ 信号【逐年衰减】诊断（⚠ 日频简化：取分数前 %d、等权、吃次日收益）" % a.topn)
    print("═" * 84)
    print("  品种 %d · 族 %d 个 · 基准 = 全品种等权次日收益" % (len(S), len(FAMS)))
    print()
    hdr = "  %-6s %9s" % ("年份", "基准") + "".join("%11s" % f[:10] for f in FAMS)
    print(hdr)
    print("  " + "─" * (len(hdr) - 2))
    for y in years:
        ds = [d for d in bench if d.startswith(y)]
        if len(ds) < 40:
            continue
        b = sum(bench[d] for d in ds) / len(ds) * 250
        row = "  %-6s %+8.2f%%" % (y, b * 100)
        for f in FAMS:
            vs = [fam_ret[d][f] for d in ds if f in fam_ret.get(d, {})]
            if len(vs) < 30:
                row += "%11s" % "—"
            else:
                # ⚠ 超额 = 族 - 基准
                row += "%+10.2f%%" % ((sum(vs) / len(vs) - sum(bench[d] for d in ds) / len(ds))
                                      * 250 * 100)
        print(row)
    print()
    print("  ⚠ 上表是**【年化超额】**（族 − 基准）⇒ ⭐ 看的是 **alpha 的符号**，⛔ 不是绝对收益")
    print("     ⭐ 注意：**基准那一列**才是「整个商品」的方向 —— 它变了说明是市场环境，")
    print("        ⛔ 不是信号本身 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
