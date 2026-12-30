# -*- coding: utf-8 -*-
"""⭐⭐⭐ F2 组合：【滚动品种退化剔除】能否把 Calmar 从 0.69 提到 2.0？

## 为什么走这条（⚠ 三步实测推出来的，⛔ 不是猜的）
1. ⭐ **F2 单笔在【实测中位费率】下仍显著**（t=**+3.02**）⇒ ⛔ 成本不是拦路虎 ✓
2. ⛔ **扎堆不是病根**（按当日信号数分桶：少 0.178% / 中 −0.036% / 多 0.046% / 极多 0.026%）
   ⇒ ⭐ 信号密度闸**没用** ✓
3. ⭐⭐ **少数品种的退化是真病根**：
   - 训练段最差 8 个（`SF UR lh FG wr p RM lc`）训练段累计 **−243.42%**
   - ⭐ 它们在**留出段仍拖累 −49.93%**（占留出段亏损的 **35.5%**）
   ⇒ ⛔ **不是选择偏差** ⇒ ⭐ 值得据此做剔除 ✓

## 口径（⚠ 严格 walk-forward，⛔ 无前视）
- **每 `--recalib` 个交易日**重算一次"退化品种"：⭐ **只用该时点之前**的信号历史
- **退化判据**：过去 `--look` 日内，该品种的信号累计收益 < `--thresh`（⚠ 见参数）
- ⭐ **剔除**退化品种 ⇒ ⛔ 其余不变（⚠ 同一套 N、同一套权重）
- **对照**：不剔除（⚠ 就是先前 Calmar 0.69 那个）✓

## ⭐ 预注册判据（⛔ 测完不改）
**Calmar 从 0.69 提到 ≥ 2.0** 才算成功（⇒ 6% 预算内年化 ≈ 8%+）✓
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

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_denylist.csv")
GAPS = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_gap_flags.csv")
FEE_MED = 0.70          # ⚠ 实测单边费率中位（×1.5）bps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nmax", type=int, default=10, help="同时最多持几个")
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--look", type=int, default=250, help="判退化的回看交易日")
    ap.add_argument("--thresh", type=float, default=-0.10,
                    help="回看窗内累计收益低于它 ⇒ 判退化（默认 -10%%）")
    ap.add_argument("--recalib", type=int, default=60, help="每 N 日重算退化名单")
    ap.add_argument("--cost-bps", type=float, default=FEE_MED)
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
        "SELECT symbol, trade_date, close FROM futures_daily WHERE trade_date>='2021-01-01' "
        "ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl and sym.lower() not in deny:
            S[sym].append((d, cl))
    idx = {s: {x[0]: i for i, x in enumerate(v)} for s, v in S.items()}
    days = sorted({d for v in S.values() for d, _c in v})

    # ⚠ (sym, entry_date) -> 该笔收益（⭐ 一次算好）
    trade: dict[tuple, float] = {}
    for sym, s in S.items():
        for i in range(6, len(s) - 1):
            if s[i][0] in gaps.get(sym, set()):
                continue
            lows5 = min(c for _d, c in s[i - 5:i])
            if lows5 and s[i][1] < lows5:
                trade[(sym, s[i + 1][0])] = s[i + 2][1] / s[i + 1][1] - 1.0 \
                    if i + 2 < len(s) else 0.0
    print("⭐ F2 + 滚动退化剔除（⚠ walk-forward，⛔ 无前视）")
    print("═" * 80)
    print("  品种 %d · 交易日 %d · 信号点 %d · 成本 %.2f bps/边"
          % (len(S), len(days), len(trade), a.cost_bps))
    print("  ⚠ 退化判据：过去 %d 日内该品种信号累计 < %.0f%% ⇒ 剔除 ｜ 每 %d 日重算"
          % (a.look, a.thresh * 100, a.recalib))

    entries: dict[str, set] = collections.defaultdict(set)      # date -> {sym}
    for (sym, d) in trade:
        entries[d].add(sym)

    def run(use_veto: bool) -> dict:
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr, turns, veto_hist = [], [], []
        held: dict[str, int] = {}
        bad: set = set()
        hist: dict[str, list] = collections.defaultdict(list)   # sym -> [(date, ret)]
        for k, d in enumerate(days):
            if use_veto and k % a.recalib == 0:
                # ⭐ 只用**过去**的 (date, ret)
                cut = days[max(0, k - a.look)]
                bad = set()
                for sym, lst in hist.items():
                    cum = 0.0
                    n = 0
                    for dd, r in lst[-a.look:]:
                        if dd < cut:
                            continue
                        cum += r
                        n += 1
                    if n >= 15 and cum < a.thresh:
                        bad.add(sym)
                veto_hist.append(len(bad))
            cand = [s for s in entries.get(d, ()) if not (use_veto and s in bad)]
            new = [s for s in cand if s not in held]
            for s in new:
                if len(held) < a.nmax:
                    held[s] = a.hold
            w = 1.0 / a.nmax
            pnl = 0.0
            for s in list(held):
                r = trade.get((s, d))
                if r is not None:
                    pnl += w * r
                    hist[s].append((d, r))
            n_open = len([s for s in new if s in held])
            cost = (n_open * 2 * a.cost_bps / 10000.0) * w
            dr.append(pnl - cost)
            turns.append(n_open)
            nav *= (1.0 + pnl - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
            for s in list(held):
                held[s] -= 1
                if held[s] <= 0:
                    del held[s]
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0,
                "nav": nav, "n_days": len(dr)}

    base = run(False)
    veto = run(True)
    print()
    print("  %-22s %10s %10s %9s %8s" % ("判据", "年化", "最大回撤", "Calmar", "t"))
    print("  " + "─" * 62)
    for lab, r in (("不剔除（对照）", base), ("⭐ 滚动退化剔除", veto)):
        print("  %-22s %+9.2f%% %9.2f%% %+8.2f %+7.2f"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"]))
    print()
    print("  ⭐ 预注册判据：Calmar **0.69 → ≥2.0**")
    print("     实测：%.2f → **%.2f** ⇒ %s"
          % (base["calmar"], veto["calmar"],
             "✅ **达标**" if veto["calmar"] >= 2.0 else
             ("⚠ 有改善但未达标" if veto["calmar"] > base["calmar"] else "⛔ **反而更差**")))
    print()
    k = 0.06 / veto["maxdd"] if veto["maxdd"] > 0 else 0.0
    print("     ⭐ 缩到 **6%% 回撤预算**后年化 ≈ **%+.2f%%**" % (veto["ann"] * k * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 退化判据的**三个参数**（look/thresh/recalib）是**我选的** ⇒ ⛔ 未搜参")
    print("     ② ⚠ 成本用**实测中位** %.2f bps（⚠ 未含冲击，⚠ 那已另测 ≈0）" % a.cost_bps)
    print("     ③ ⚠ 仍是**简化**：入场用次日**收盘**而非开盘（⚠ 上游脚本用开盘）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
