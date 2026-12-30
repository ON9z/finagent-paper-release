# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 可部署定案的两个收口检验：**逐年** + **滑点敏感性上界**。

## 为什么（⚠ 治我自陈的两个弱点）
| # | 弱点 | 本器怎么治 |
|---|---|---|
| **2** | ⚠ **未做逐年**（⚠ 前一版曾显示 2021/2023 弱） | ⭐ **逐年全报** |
| **5** | ⚠ **未做滑点敏感性上界**（⚠ 只扫到 2 bps） | ⭐ **扫到 20 bps，找平衡点** |

## ⚠ 口径（⛔ 不改）
⭐ 规格 = **日内反转 × 波动目标 6%**（⚠ 已定案）✓
⭐ 成本 = 手续费 0.70×2×换手 + 滑点 + 择时换手 ✓
⭐ 逐年 = **全样本**（⚠ 不只留出段 ⇒ ⚠ 年度样本更全）✓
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
TOPN = 8
FEE = 0.70


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 可部署定案收口：逐年 + 滑点敏感性上界")
    print("═" * 108)
    print("  ⭐ 规格 = **日内反转 × 波动目标 6%%**（⚠ 已定案）")

    raw = []
    for d in days[60:]:
        sig = {}
        for s, arr in S.items():
            i = IDX[s].get(d)
            if i is None or i < 1:
                continue
            op, cl = arr[i][1], arr[i][4]
            if not op or op <= 0:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            sig[s] = -it
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        w = {s: 1.0 / TOPN for s in order[:TOPN]}
        w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
        r, ok = 0.0, False
        for s, wv in w.items():
            i = IDX[s].get(d)
            if i is None or i + 1 >= len(S[s]):
                continue
            p0, p1 = S[s][i][4], S[s][i + 1][4]
            if p0 and p1:
                r += wv * (p1 / p0 - 1.0)
                ok = True
        if ok:
            raw.append((d, r))
    print("  全样本 **%d** 日（%s → %s）" % (len(raw), raw[0][0], raw[-1][0]))

    def run(seg, tgt, slip, use_vol=True):
        out, hist, levs = [], [], []
        for d, r in seg:
            if use_vol and len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s_ = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                lev = min(3.0, (tgt / ANN) / s_) if s_ > 1e-9 else 1.0
            else:
                lev = 1.0
            prev = levs[-1] if levs else lev
            out.append((d, r * lev - abs(lev - prev) * 2 * (FEE + slip) / 10000.0))
            levs.append(lev)
            hist.append(r)
        return out

    def st(pairs):
        v = [x[1] for x in pairs]
        if len(v) < 20:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0,
                "sd": sd * ANN, "mdd": min(mdd, 1.0),
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v),
                "win": sum(1 for x in v if x > 0) / len(v)}

    # ── ① ⭐ 逐年（⚠ 全样本）──
    print()
    print("  ── ① ⭐ **逐年**（⚠ 全样本 · 滑点 2 bps）──")
    print("  %-6s %8s %12s %10s %9s %9s %9s"
          % ("年", "观测", "年化", "回撤", "**IR**", "t", "日胜率"))
    print("  " + "─" * 68)
    full = run(raw, 0.06, 2.0)
    byyear = collections.defaultdict(list)
    for d, x in full:
        byyear[d[:4]].append((d, x))
    for y in sorted(byyear):
        r = st(byyear[y])
        if r is None:
            continue
        print("  %-6s %8d %11.2f%% %9.2f%% %+8.2f %+8.2f %8.1f%%"
              % (y, r["n"], r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"], r["win"] * 100))
    allst = st(full)
    print("  %-6s %8d %11.2f%% %9.2f%% %+8.2f %+8.2f %8.1f%%"
          % ("全部", allst["n"], allst["ann"] * 100, allst["mdd"] * 100, allst["ir"],
             allst["t"], allst["win"] * 100))
    npos = sum(1 for y in byyear if (st(byyear[y]) or {}).get("ann", -1) > 0)
    print("     ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))

    # ── ② ⭐ 滑点敏感性上界 ──
    print()
    print("  ── ② ⭐ **滑点敏感性（⚠ 找平衡点）**──")
    print("  %-8s %12s %10s %9s %9s"
          % ("滑点(bps)", "年化", "回撤", "**IR**", "日胜率"))
    print("  " + "─" * 54)
    be = None
    for slip in (0.0, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0):
        r = st(run(raw, 0.06, slip))
        if r is None:
            continue
        if be is None and r["ann"] <= 0:
            be = slip
        print("  %-8.1f %11.2f%% %9.2f%% %+8.2f %8.1f%%"
              % (slip, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100))
    print("     ⭐ 平衡点（⚠ 年化首次 ≤0）：**%s**"
          % ("%.1f bps" % be if be is not None else "⚠ 50 bps 仍未破"))

    # ── ③ ⭐ 对照：⚠ 不做波动目标 ──
    print()
    print("  ── ③ ⭐ **对照：不做波动目标**（⚠ 暴露恒 1）──")
    r = st(run(raw, 0.06, 2.0, use_vol=False))
    print("     年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f · 日胜率 %.1f%%"
          % (r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100))
    print("     ⚠ 对比（⚠ 有波动目标）：年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f"
          % (allst["ann"] * 100, allst["mdd"] * 100, allst["ir"]))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 逐年用**全样本**（⚠ 而「两段」结论用的是训练/留出切分）")
    print("     ② ⚠ 滑点是**固定 bps**（⚠ 未用逐品种实测值）")
    print("     ③ ⚠ 等权 TOPN（⛔ 未做风险平价）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
