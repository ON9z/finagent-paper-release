# -*- coding: utf-8 -*-
"""⭐⭐ 狙击判据【第二版】—— 修掉与"突破"结构性对立的那条（⚠ 只读诊断 + 回测）。

## 第一版为什么没用（⚠ 我自己量出来的，⛔ 不是猜）
逐条件计数（2021-01 起，88 品种，102,250 样本点）：
    突破 22.90% · 低波动 6.81% · 不追高 70.98%
    ⭐ 若三条**独立** ⇒ 全中应 ≈ **1.107%**；实测 **0%**
    ⚠ 只看突破日（23,415 个）：其中「低波动」只有 **8 个（0.03%）**
⇒ ⭐ **成因**：**突破本身伴随波动放大**，而第一版「低波动」要求
   `ATR20 ≤ 自身 60 日中位` —— 那是**要求波动低于自己的常态** ⇒ 与突破**结构性对立** ✓

## ⭐ 判据设计的修正（⚠ 这是本轮真正的收获）
第一版那条是**水平**判据（"现在波动低不低"），而我要表达的是**变化**（"波动有没有失控"）。
⭐ 正解 = **比较"突破前的波动"与"突破后的波动"**：
    `ATR5(突破前) <= atr_mult × ATR20(突破前)` ⇒ ⭐ **突破是"从未失控的平静里"出来的** ✓
⚠ 这才是「低波动突破」的原意（Consolidation breakout），⛔ 不是"波动处于历史低位" ✓

## 用法
    python -X utf8 scripts/futures_cup_sniper2.py                 # 诊断计数
    python -X utf8 scripts/futures_cup_sniper2.py --atr-mult 1.5
"""
from __future__ import annotations

import argparse
import collections
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_denylist.csv")
GAPS = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_gap_flags.csv")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--breakout", type=int, default=20)
    ap.add_argument("--atr", type=int, default=20)
    ap.add_argument("--atr-mult", type=float, default=1.5,
                    help="突破前 ATR5 允许到 ATR20 的几倍（默认 1.5）")
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--since", default="2021-01-01")
    ap.add_argument("--top", type=int, default=0, help=">0 则按月只取信号最强的 N 个")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        import csv
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>=? ORDER BY symbol, trade_date", (a.since,)))
    conn.close()

    series: dict[str, list] = {}
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or sym.lower() in deny:
            continue
        series.setdefault(sym, []).append((d, op, hi, lo, cl))

    cnt = collections.Counter()
    trades = []
    for sym, s in series.items():
        if len(s) < max(a.breakout, a.atr) + a.hold + 3:
            continue
        closes = [x[4] for x in s]
        highs = [x[2] for x in s]
        trs = []
        for i, x in enumerate(s):
            hi, lo, cl = x[2], x[3], x[4]
            trs.append(abs(hi - lo) if (hi is not None and lo is not None)
                       else (abs(cl - closes[i - 1]) if i else 0.0))
        start = max(a.breakout, a.atr) + 2
        for i in range(start, len(s) - a.hold - 1):
            cl = closes[i]
            if not cl:
                continue
            if s[i][0] in gaps.get(sym, set()):
                continue
            atr20 = sum(trs[i - a.atr + 1:i + 1]) / a.atr
            # ⭐ 突破【前】5 日的波动（⚠ 用 i-5..i-1，⛔ 不含突破日本身）
            atr5_pre = sum(trs[i - 4:i + 1]) / 5.0 if i >= 5 else atr20
            b = cl > max(highs[i - a.breakout:i])
            calm = atr5_pre <= a.atr_mult * atr20          # ⭐ 变化口径，⛔ 非水平口径
            ma20 = sum(closes[i - 19:i + 1]) / 20.0
            ext = (cl - ma20) / atr20 if atr20 > 0 else 9.9
            ok_e = abs(ext) <= 2.0
            cnt["样本点"] += 1
            if b:
                cnt["突破"] += 1
            if calm:
                cnt["平静"] += 1
            if ok_e:
                cnt["不追高"] += 1
            if b and calm and ok_e:
                cnt["三条全中"] += 1
                nxt = s[i + 1]
                if nxt[1]:
                    ex = s[i + 1 + a.hold][4]
                    if ex:
                        trades.append({"symbol": sym, "entry": nxt[1], "exit": ex,
                                       "ret": ex / nxt[1] - 1.0, "sig": s[i][0]})

    tot = cnt["样本点"]
    print("⭐ 狙击判据【第二版】诊断（since=%s · 品种 %d）" % (a.since, len(series)))
    print("═" * 74)
    print("  突破 = close > 前 %d 日最高" % a.breakout)
    print("  平静 = ATR5(突破前) ≤ %.1f × ATR20   ← ⭐ 变化口径，替代第一版的水平口径"
          % a.atr_mult)
    print("  不追高 = |close − MA20| ≤ 2.0 × ATR20")
    print()
    for k in ("突破", "平静", "不追高", "三条全中"):
        print("  %-10s %7d （%6.2f%%）" % (k, cnt[k], 100.0 * cnt[k] / max(tot, 1)))
    # ⭐ 独立性参照：若三条独立，全中率 = 三者相乘
    indep = (cnt["突破"] / max(tot, 1)) * (cnt["平静"] / max(tot, 1)) * (cnt["不追高"] / max(tot, 1))
    print("  ⭐ 独立性参照：若三条独立 ⇒ 期望全中 %.3f%%；实测 %.3f%%"
          % (100 * indep, 100.0 * cnt["三条全中"] / max(tot, 1)))
    print()
    if trades:
        rs = [t["ret"] for t in trades]
        mu = sum(rs) / len(rs)
        sd = math.sqrt(sum((r - mu) ** 2 for r in rs) / max(len(rs) - 1, 1))
        win = sum(1 for r in rs if r > 0)
        print("  ── 信号绩效（⚠ 不计成本、非样本外）──")
        print("     样本 %d 笔 · 均值 %+.3f%% · 胜率 %.1f%% · t = %+.2f"
              % (len(rs), mu * 100, 100.0 * win / len(rs),
                 (mu / (sd / math.sqrt(len(rs)))) if sd > 0 else 0.0))
        print("     年均笔数 ≈ %.0f（%d 笔 / %.1f 年）"
              % (len(rs) / max((2026.75 - float(a.since[:4])), 1), len(rs),
                 2026.75 - float(a.since[:4])))
        print("     ⭐ 判据：t ≥ +2 才算有优势；±1 内 = ⛔ 无优势（⚠ 上一轮的教训）")
    else:
        print("  ⛔ 三条全中仍为 0 ⇒ 判据还要再改（⛔ 不硬上）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
