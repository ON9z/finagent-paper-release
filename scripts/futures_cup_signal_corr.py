# -*- coding: utf-8 -*-
"""⭐⭐ 多信号【相关性矩阵】—— ⚠ 先看它们是不是同一个信号的两件马甲。

## 为什么第一步是相关性（⛔ 不是先做组合）
⚠ 用户点名要「非单一策略、排列组合权重」。⭐ 但组合的**前提**是各成分**彼此不同**：
- 若两族相关性 **> 0.7** ⇒ ⚠ 它们**不是两个信号**，而是**同一个信号的两件马甲**
  ⇒ 组合它们**不会降低风险**，只会**放大同一个风险**（⚠ 本仓在因子侧为此付过代价）✓
- ⇒ ⭐ **先量相关，再谈权重** ✓

## 被测的族（⚠ 只用手上真有的：OHLC + volume + 持仓量）
⚠ 每族的取值 = **横截面可比的标准化分数**（⇒ 才能算相关性）
- `mom_12_1` / `mom_3_1`：动量
- `rev_5` / `rev_20`：短期反转（⚠ 取负号 ⇒ 与其他族同向：**分数高 = 看多**）
- `oi_chg`：持仓量变化（⚠ 增仓 = 看多）
- `vol_z`：成交量 z 分数
- `atr_pct`：波动率（⚠ 取负号 ⇒ 低波动 = 看多）
- `brk_20`：是否突破 20 日高
- `ma_gap`：偏离 MA20

## 用法
    python -X utf8 scripts/futures_cup_signal_corr.py
    python -X utf8 scripts/futures_cup_signal_corr.py --since 2021-01-01
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
GAPS = ROOT / "logs" / "futures_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"

FAMS = ["mom_12_1", "mom_3_1", "rev_5", "rev_20", "oi_chg", "vol_z", "atr_pct",
        "brk_20", "ma_gap"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2021-01-01")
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

    # ⭐ 逐日：算每族在【横截面】上的排序分（0~1）⇒ 才能跨族比相关性
    by_date: dict[str, dict[str, float]] = {f: {} for f in FAMS}     # fam -> date -> {sym: rank}
    daily_raw: dict[str, dict[str, list]] = {}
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
            def ret(n):
                return cl[i] / cl[i - n] - 1.0 if cl[i - n] else 0.0
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            oi5 = (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0
            ma20 = sum(cl[i - 19:i + 1]) / 20.0
            vals = {
                "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                "mom_3_1": cl[i - 21] / cl[i - 63] - 1.0 if cl[i - 63] else 0.0,
                "rev_5": -ret(5),                       # ⚠ 取负 ⇒ 跌得多 = 看多
                "rev_20": -ret(20),
                "oi_chg": oi5,
                "vol_z": vz,
                "atr_pct": -atr,                        # ⚠ 取负 ⇒ 低波动 = 看多
                "brk_20": (1.0 if cl[i] > max(hi[i - 20:i]) else 0.0),
                "ma_gap": (cl[i] - ma20) / ma20 if ma20 else 0.0,
            }
            for f, v in vals.items():
                daily_raw.setdefault(f, {}).setdefault(d, {})[sym] = v

    # 转成横截面百分位（0~1）
    for f, byd in daily_raw.items():
        for d, m in byd.items():
            if len(m) < 10:
                continue
            order = sorted(m.items(), key=lambda kv: kv[1])
            n = len(order)
            for r, (sym, _v) in enumerate(order):
                by_date[f].setdefault(d, {})[sym] = r / (n - 1.0)

    # ── 相关性矩阵（按 (date, sym) 配对）──
    print("⭐ 信号族【相关性矩阵】（⚠ 横截面百分位口径 · since=%s · 品种 %d）"
          % (a.since, len(S)))
    print("═" * 78)
    common_days = sorted(set.intersection(*[set(by_date[f]) for f in FAMS])) if all(
        by_date[f] for f in FAMS) else []
    print("  可比交易日 = %d" % len(common_days))
    pair: dict[tuple, list] = {}
    for d in common_days:
        syms = set.intersection(*[set(by_date[f].get(d, {})) for f in FAMS])
        for f in FAMS:
            for g in FAMS:
                if f < g:
                    for s_ in syms:
                        pair.setdefault((f, g), []).append(
                            (by_date[f][d][s_], by_date[g][d][s_]))

    def corr(xs, ys):
        n = len(xs)
        if n < 10:
            return 0.0
        mx, my = sum(xs) / n, sum(ys) / n
        sx = math.sqrt(sum((x - mx) ** 2 for x in xs) / n)
        sy = math.sqrt(sum((y - my) ** 2 for y in ys) / n)
        if sx == 0 or sy == 0:
            return 0.0
        return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (n * sx * sy)

    print("\n  高相关对（|ρ| > 0.30）—— ⚠ 这些是「可能的马甲」：")
    hot = []
    for (f, g), ps in pair.items():
        if len(ps) < 100:
            continue
        rho = corr([p[0] for p in ps], [p[1] for p in ps])
        hot.append((abs(rho), rho, f, g, len(ps)))
    hot.sort(reverse=True)
    for a_, rho, f, g, n in hot[:14]:
        flag = "⛔ 马甲嫌疑" if a_ > 0.7 else ("⚠ 偏高" if a_ > 0.5 else "")
        print("     %-10s ~ %-10s  ρ = %+.3f  (n=%d)  %s" % (f, g, rho, n, flag))
    print()
    print("  ⭐ 判据（⚠ 先写下来，⛔ 不事后编）：")
    print("     · ρ > 0.7 ⇒ ⛔ **不要当两个信号**（组合它们只放大同一风险）")
    print("     · 0.3 < ρ < 0.7 ⇒ ⚠ 可组合，但**增益有限**")
    print("     · |ρ| < 0.3 ⇒ ⭐ **真正的分散来源**（组合价值最高）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
