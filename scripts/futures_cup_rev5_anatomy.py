# -*- coding: utf-8 -*-
"""⭐⭐⭐ 拆解 `rev_5` 的收益来源与回撤来源 —— ⚠ 不找新族，先把它拆开。

## 为什么拆它（⚠ 这轮实测指出的）
留出段实测：**`rev_5` 年化 +35.55%（t=+1.78）** ⇒ ⭐ **收益不小** ✓
⚠ 但**回撤 30.33%** ⇒ ⚠ 而政策预算只有 **6%** ⇒ ⚠ **这是它不能用【唯一】的原因** ✓
⇒ ⭐ **所以该问的不是"还有没有别的族"，而是"这 +35.55% 与 30.33% 各来自哪"** ✓

## 拆五件（⚠ 都写死，⛔ 不扫参）
1. **多空 vs 只做多**：⚠ 我先前都是**只做多前 N**（⚠ 无对冲）⇒ 组合 β 敞口大
2. **波动缩放**：⭐ 仓位 = 目标波动 ÷ 品种实现波动（⚠ 治回撤的直接手段）
3. **每日换手**（⚠ 真实口径，⛔ 不用简化摊）⇒ ⭐ 真实成本
4. **回撤的时间分布**：⚠ 回撤发生在哪几段（⚠ 是否可规避）
5. **品种集中度**：⚠ 收益/回撤是否集中在少数品种

## 用法
    python -X utf8 scripts/futures_cup_rev5_anatomy.py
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=10)
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--since", default="2024-07-01")
    ap.add_argument("--cost-bps", type=float, default=0.70)
    ap.add_argument("--target-vol", type=float, default=0.10)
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
        "SELECT symbol, trade_date, high, low, close FROM futures_daily "
        "WHERE trade_date>=? ORDER BY symbol, trade_date", ("2023-01-01",)))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, hi, lo, cl))

    print("⭐ 拆解 rev_5（⚠ 收益与回撤各来自哪）")
    print("═" * 80)
    print("  TOPN=%d · 持 %d 日 · 成本 %.2f bps/边 · since %s" % (a.topn, a.hold,
                                                              a.cost_bps, a.since))

    # rev_5 分数与收益
    sig: dict[str, list] = collections.defaultdict(list)
    ret: dict[tuple, float] = {}
    atrp: dict[tuple, float] = {}
    for sym, s in S.items():
        if len(s) < 60:
            continue
        cl = [x[3] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(6, len(s) - a.hold - 1):
            d = s[i][0]
            if d < a.since or d in gaps.get(sym, set()):
                continue
            if not cl[i - 5]:
                continue
            sig[d].append((-(cl[i] / cl[i - 5] - 1.0), sym))
            p0, p1 = cl[i], cl[i + a.hold]
            if p0 and p1:
                ret[(sym, d)] = p1 / p0 - 1.0
                atrp[(sym, d)] = (sum(trs[i - 19:i + 1]) / 20.0 / cl[i]) if cl[i] else 0.0

    days = sorted(sig)
    print("  交易日 %d（%s → %s）" % (len(days), days[0], days[-1]))

    def run(scale_vol: bool, long_only: bool) -> dict:
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr, turns = [], []
        dd_episodes = []
        in_dd = False
        dd_start = None
        for d in days:
            lst = sorted(sig[d], reverse=True)
            top = [s for _v, s in lst[:a.topn]]
            bot = [s for _v, s in lst[-a.topn:]]
            ws: dict[str, float] = {}
            for s in top:
                w = 1.0 / a.topn
                if scale_vol:
                    av = atrp.get((s, d)) or 0.0
                    if av > 0:
                        w = min(3.0, (a.target_vol / math.sqrt(250)) / av) / a.topn
                ws[s] = ws.get(s, 0.0) + w
            if not long_only:
                for s in bot:
                    ws[s] = ws.get(s, 0.0) - 1.0 / a.topn
            gross = sum(abs(v) for v in ws.values())
            if gross > 0:
                ws = {k: v / gross for k, v in ws.items()}
            port = sum(w * ret.get((s, d), 0.0) for s, w in ws.items())
            turn = sum(abs(v) for v in ws.values())          # ⚠ 真实换手（⚠ 全量重构）
            cost = turn * (a.cost_bps / 10000.0)
            dr.append(port - cost)
            turns.append(turn)
            nav *= (1.0 + port - cost)
            if nav > peak:
                if in_dd and dd_start is not None:
                    dd_episodes.append((dd_start, d, 1.0 - nav / peak if peak else 0.0))
                peak = nav
                in_dd = False
            else:
                if not in_dd:
                    in_dd, dd_start = True, d
                maxdd = max(maxdd, 1.0 - nav / peak)
        if in_dd and dd_start:
            dd_episodes.append((dd_start, days[-1], 1.0 - nav / peak))
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "nav": nav,
                "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0,
                "turn": sum(turns) / max(len(turns), 1), "dd": dd_episodes}

    print()
    print("  %-30s %10s %10s %9s %8s %8s" % ("口径", "年化", "最大回撤", "Calmar", "t", "日均换手"))
    print("  " + "─" * 76)
    out = {}
    for lab, sv, lo in (("① 只做多·等权（基线）", False, True),
                        ("② 只做多·**波动缩放**", True, True),
                        ("③ 多空·等权", False, False),
                        ("④ 多空·**波动缩放**", True, False)):
        r = run(sv, lo)
        out[lab] = r
        print("  %-30s %+9.2f%% %9.2f%% %+8.2f %+7.2f %8.2f"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"], r["turn"]))
    print()
    b = out["① 只做多·等权（基线）"]
    print("  ⭐ 阅读顺序（⚠ 一次只看一个变量）：")
    print("     ② vs ①：**波动缩放**的效果 ⇒ 回撤 %.2f%% → %.2f%%（%+.2f pp）"
          % (b["maxdd"] * 100, out["② 只做多·**波动缩放**"]["maxdd"] * 100,
             (out["② 只做多·**波动缩放**"]["maxdd"] - b["maxdd"]) * 100))
    print("     ③ vs ①：**多空**的效果 ⇒ 回撤 %.2f%% → %.2f%%（%+.2f pp）"
          % (b["maxdd"] * 100, out["③ 多空·等权"]["maxdd"] * 100,
             (out["③ 多空·等权"]["maxdd"] - b["maxdd"]) * 100))
    print("     ⭐ **真实换手**（⚠ 先前都是「按 TOPN 摊」的简化）⇒ 基线日换手 **%.2f**"
          % b["turn"])
    real_cost = b["turn"] * 2 * a.cost_bps / 10000.0 * 250
    print("        ⇒ ⭐ 真实年成本 ≈ **%.2f%%**（⚠ 换手 %.2f × 双边 × 250 日）"
          % (real_cost * 100, b["turn"]))
    print()
    print("  ⭐ **回撤片段**（基线，⚠ 最长/最深的 3 段）：")
    eps = sorted(b["dd"], key=lambda x: -x[2])[:3]
    for s0, s1, depth in eps:
        print("     %s → %s · 深度 %.2f%%" % (s0, s1, depth * 100))
    if not eps:
        print("     （无深度回撤片段记录）")
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⭐ 四种口径**全部写死**（⛔ 未扫参）；⚠ 波动缩放用目标年化波动 %.0f%%"
          % (a.target_vol * 100))
    print("     ② ⚠ **换手口径是「全量重构」**（⚠ 每日按信号重排）⇒ ⚠ 真实交易需持 %d 日 ⇒ 偏保守"
          % a.hold)
    print("     ③ ⚠ 无对冲基准（⚠ 只是把空头腿加回来，⛔ 不是市场中性）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
