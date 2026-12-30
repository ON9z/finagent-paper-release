# -*- coding: utf-8 -*-
"""⭐⭐ 防马甲：carry 与已测族的横截面相关性 + 成本平衡点（⚠ 只读）。

## 两问（⚠ 都决定 +15.38% 算不算新东西）
1. ⭐ **carry 与已测各族（动量/反转/波动/持仓/量能）的横截面相关有多高？**
   - 若 |ρ| > 0.7 ⇒ ⛔ **马甲** ⇒ ⭐ 那 +15.38% 只是**已有族的另一种写法** ✓
   - 若 |ρ| < 0.3 ⇒ ⭐ **真·新族** ⇒ 值得继续 ✓
2. ⭐ **成本平衡点**：多空 = **双边**手续费 ⇒ 单边多少 bps 时 +15.38% 归零？
   ⚠ 同 `futures_cup_f2_cost.py` 的形状 ✓
"""
from __future__ import annotations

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
CACHE = ROOT / "logs" / "futures_cup_spot_cache.json"
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"


def spearman(xs, ys):
    n = len(xs)
    if n < 20:
        return 0.0

    def rank(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = rank(xs), rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if sx == 0 or sy == 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / (sx * sy)


def main() -> int:
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi "
        "FROM futures_daily WHERE trade_date>='2024-06-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl:
            S[sym].append((d, hi, lo, cl, vol, oi))
    idx = {s: {x[0]: i for i, x in enumerate(v)} for s, v in S.items()}

    # ── 逐日算各族分数 + carry ──
    pairs: dict[str, list] = collections.defaultdict(list)     # 族名 -> [(族分, carry)]
    for d, recs in cache.items():
        for sym, v in recs.items():
            ca = v.get("carry")
            if ca is None:
                continue
            s = S.get(sym)
            if not s:
                continue
            i = idx[sym].get(d)
            if i is None or i < 260:
                continue
            cl = [x[3] for x in s]
            hi = [x[1] for x in s]
            vol = [x[4] for x in s]
            oi = [x[5] for x in s]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(abs(x[1] - x[2]) / x[3] for x in s[i - 19:i + 1] if x[3]) / 20.0
            v20 = [x for x in vol[i - 20:i] if x]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            fam = {
                "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                "rev_5": -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                "atr_pct": -atr,
                "brk_20": 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
                "vol_z": vz,
                "oi_chg": (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
            }
            for k, val in fam.items():
                pairs[k].append((val, ca))

    print("⭐ 防马甲：carry 与已测族的横截面相关（⚠ 只读）")
    print("═" * 74)
    print("  %-12s %9s %10s %s" % ("已测族", "ρ", "配对点", "判定"))
    print("  " + "─" * 62)
    for k, ps in sorted(pairs.items()):
        if len(ps) < 200:
            print("  %-12s %9s %10d 样本不足" % (k, "—", len(ps)))
            continue
        rho = spearman([p[0] for p in ps], [p[1] for p in ps])
        flag = ("⛔ 马甲嫌疑" if abs(rho) > 0.7
                else ("⚠ 偏高" if abs(rho) > 0.3 else "⭐ 真·新族"))
        print("  %-12s %+9.3f %10d %s" % (k, rho, len(ps), flag))
    print()
    print("  ⭐ 判据（⚠ 与 `futures_cup_signal_corr.py` 同一把尺子）：")
    print("     |ρ| > 0.7 ⇒ ⛔ 马甲 ｜ 0.3~0.7 ⇒ ⚠ 偏高 ｜ < 0.3 ⇒ ⭐ 新族")
    print()

    # ── 成本平衡点：复用 carry 多空日收益 ──
    exs = []
    for d in sorted(cache):
        lst = []
        for sym, v in cache[d].items():
            ca = v.get("carry")
            s = S.get(sym)
            if ca is None or not s:
                continue
            i = idx[sym].get(d)
            if i is None or i + 1 >= len(s):
                continue
            r = s[i + 1][3] / s[i][3] - 1.0
            lst.append((ca, r))
        if len(lst) < 8:
            continue
        lst.sort(key=lambda x: -x[0])
        k = max(1, min(5, len(lst) // 4))
        long_r = sum(r for _c, r in lst[:k]) / k
        short_r = sum(r for _c, r in lst[-k:]) / k
        exs.append(long_r - short_r)
    if len(exs) >= 30:
        mu = sum(exs) / len(exs)
        sd = math.sqrt(sum((x - mu) ** 2 for x in exs) / (len(exs) - 1))
        be = mu / 2 * 10000          # ⚠ 双边 ⇒ 除以 2
        print("  ⭐ 成本平衡点（⚠ 多空 = **双边**手续费）：")
        print("     日超额均值 = %+.4f%% · 年化 = %+.2f%% · t = %+.2f · n = %d"
              % (mu * 100, mu * 250 * 100, mu / (sd / math.sqrt(len(exs))), len(exs)))
        print("     ⇒ **单边 %.2f bps 时归零**（= 成交额的 %.4f%%）" % (be, be / 100))
        print()
        for bps in (0, 0.5, 1.0, 1.5, 2.0, 3.0, be):
            net = mu - 2 * (bps / 10000.0)
            t = net / (sd / math.sqrt(len(exs)))
            print("     单边 %5.2f bps ⇒ 年化 %+7.2f%% · t %+5.2f  %s"
                  % (bps, net * 250 * 100, t, "✅" if abs(t) > 2 else "⛔"))
    print()
    print("  ⚠ 两条边界：① 配对点跨日**不独立**（⚠ 同一品种多日重复）⇒ ρ 的显著性被高估")
    print("     ② 成本口径是**扫的**（⛔ 我无费率表）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
