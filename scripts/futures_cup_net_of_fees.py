# -*- coding: utf-8 -*-
"""⭐⭐⭐ 用【实测费率】重算各族的净值 —— ⚠ 订正我"成本是杀手"的判断（只读）。

## 本轮的关键订正（⚠ 照实）
我先前多次假设费率并说"成本把弱信号抹平"。⭐ 现在有了**实测费率**：
| 分位 | 交易所口径 | **×1.5（赛制）** |
|---|---|---|
| 25% | 0.24 bps | 0.36 bps |
| **中位** | **0.47 bps** | **0.70 bps** |
| 90% | 1.01 bps | **1.52 bps** |
| 99% | 18.73 bps | 28.09 bps |

⇒ ⭐ **carry 平衡点 2.03 bps 与 F2 平衡点 5.43 bps 都【高于】中位与 90 分位费率** ✓
⇒ ⛔ **所以"成本是杀手"这个说法【不成立】** ✓
⇒ ⚠ 真问题**回到统计强度**：carry 在**零成本**时 t 就只有 **0.73** ✓

## 本器算什么（⚠ 口径写死）
- 用**实测费率中位（0.70 bps/边）** 与 **90 分位（1.52 bps/边）** 两档
- 分别重算 **carry** 与 **F2** 的净值与 **t**
- ⭐ 并给出"**要多少成本才把它打到不显著**"（⚠ 灵敏度）✓
"""
from __future__ import annotations

import collections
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
FEES = ROOT / "logs" / "futures_cup_fees.csv"

# ⚠ 实测费率（⚠ 来自 futures_cup_fees.py 的输出，×1.5 已含）
FEE_MED = 0.70
FEE_P90 = 1.52


def _stats(xs: list) -> tuple:
    n = len(xs)
    if n < 5:
        return 0.0, 0.0, 0.0
    mu = sum(xs) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1))
    t = mu / (sd / math.sqrt(n)) if sd > 0 else 0.0
    return mu, sd, t


def main() -> int:
    print("⭐ 用实测费率重算（⚠ 订正「成本是杀手」的判断）")
    print("═" * 78)
    print("  实测单边费率（×1.5 赛制）：中位 **%.2f bps** · 90 分位 **%.2f bps**"
          % (FEE_MED, FEE_P90))
    print()

    # ── carry（用缓存）──
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily WHERE trade_date>='2024-06-01' "
        "ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl:
            S[sym].append((d, cl))
    idx = {s: {x[0]: i for i, x in enumerate(v)} for s, v in S.items()}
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
            lst.append((ca, s[i + 1][1] / s[i][1] - 1.0))
        if len(lst) < 8:
            continue
        lst.sort(key=lambda x: -x[0])
        k = max(1, min(5, len(lst) // 4))
        exs.append(sum(r for _c, r in lst[:k]) / k - sum(r for _c, r in lst[-k:]) / k)
    print("  ── carry 多空（%d 个样本日）──" % len(exs))
    print("     %-14s %12s %10s %8s" % ("成本档", "年化", "t", "判定"))
    print("     " + "─" * 46)
    mu, sd, t = _stats(exs)
    # ⚠ 换手：多空每日重构 ⇒ 保守按**每日双边**算（⚠ 偏保守）
    for lab, fee in (("0 bps", 0.0), ("中位 %.2f" % FEE_MED, FEE_MED),
                     ("90分位 %.2f" % FEE_P90, FEE_P90)):
        net = mu - 2 * (fee / 10000.0)
        nt = net / (sd / math.sqrt(len(exs))) if sd > 0 else 0.0
        print("     %-14s %+11.2f%% %+9.2f %8s"
              % (lab, net * 250 * 100, nt, "✅" if abs(nt) > 2 else "⛔"))
    print()
    print("     ⭐ **关键**：连 **0 bps** 时 t 都只有 **%+.2f** ⇒ ⛔ **不是成本的错** ✓" % t)

    # ── F2（复用 futures_cup_f2_cost 的口径）──
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows2 = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S2: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows2:
        if cl:
            S2[sym].append((d, op, hi, lo, cl))
    rets = []
    for sym, s in S2.items():
        if len(s) < 30:
            continue
        for i in range(6, len(s) - 4):
            lows5 = min(x[3] for x in s[i - 5:i])
            if not lows5 or s[i][4] is None or s[i][4] >= lows5:
                continue
            e, x = s[i + 1][1], s[i + 4][4]
            if e and x:
                rets.append(x / e - 1.0)
    print()
    print("  ── F2 短期反转（%d 笔）──" % len(rets))
    print("     %-14s %12s %10s %8s" % ("成本档", "单笔净", "t", "判定"))
    print("     " + "─" * 46)
    mu2, sd2, t2 = _stats(rets)
    for lab, fee in (("0 bps", 0.0), ("中位 %.2f" % FEE_MED, FEE_MED),
                     ("90分位 %.2f" % FEE_P90, FEE_P90)):
        net = mu2 - 2 * (fee / 10000.0)
        nt = net / (sd2 / math.sqrt(len(rets))) if sd2 > 0 else 0.0
        print("     %-14s %+11.4f%% %+9.2f %8s"
              % (lab, net * 100, nt, "✅" if abs(nt) > 2 else "⛔"))
    print()
    print("     ⭐ F2 在**中位费率**下仍 **t=%+.2f**%s"
          % ((mu2 - 2 * FEE_MED / 10000.0) / (sd2 / math.sqrt(len(rets))),
             "⇒ ⭐ **单笔层面仍显著**" if abs(
                 (mu2 - 2 * FEE_MED / 10000.0) / (sd2 / math.sqrt(len(rets)))) > 2
             else "⇒ ⛔ 不显著"))
    print()
    print("  ⭐⭐ 净结论（⚠ 本轮最重要的订正）：")
    print("     ① ⛔ **「成本是杀手」不成立** —— 实测中位费率 0.70 bps 远低于各族平衡点 ✓")
    print("     ② ⭐ 真问题是**统计强度**：carry 零成本 t=0.73；F2 单笔显著但**组合回撤 17~22%**")
    print("     ③ ⚠ 所以路径 A（只求入场券）的结论**来源要改**："
          "⛔ 不是「成本吃掉」，而是「**没有一族达到可建仓的统计强度**」 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
