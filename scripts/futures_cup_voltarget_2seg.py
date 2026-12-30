# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 波动目标 × 日内反转：**两段验证**（⚠ 治我"七次同形"的病）。

## 为什么（⚠ 必须答用户早前的问题）
⭐ 这一版给出 **目标波动 6% ⇒ 年化 +8.46% · 回撤 5.21% · IR +1.16** ✓
⚠ **但我做过太多次"只在某个窗口有效"** ⇒ ⭐ **必须验【训练段】是否也成立** ✓

## ⚠ 修正的两处（⚠ 都自陈）
1. ⭐ **波动估计必须用【原始】收益**（⛔ 不是已缩放的）⇒ ⚠ 否则正反馈
2. ⭐ **含择时的换手成本**（⚠ 暴露变化 × 满仓换手）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **两段都为正** 且 **两段 IR 都 ≥0.8** ⇒ ⭐ 才报"稳定" ✓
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
    print("⭐⭐⭐⭐⭐ 波动目标 × 日内反转：**两段验证**")
    print("═" * 108)
    print("  ⚠ 自陈两处修正：① 波动估计用【原始】收益（⛔ 非已缩放）② 含【择时换手】成本")

    # ⭐ 逐日原始收益（⚠ 全样本，⚠ 供两段切分）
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

    def run(seg, tgt, slip):
        out, hist, levs = [], [], []
        for d, r in seg:
            if len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                lev = min(3.0, (tgt / ANN) / s) if s > 1e-9 else 1.0
            else:
                lev = 1.0
            prev = levs[-1] if levs else lev
            turn = abs(lev - prev)
            out.append(r * lev - turn * 2 * (0.70 + slip) / 10000.0)
            levs.append(lev)
            hist.append(r)            # ⭐ 修正：用原始收益
        mu = sum(out) / len(out)
        sd = math.sqrt(sum((x - mu) ** 2 for x in out) / (len(out) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in out:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": (nav ** (250.0 / len(out)) - 1.0) if nav > 0 else -1.0,
                "sd": sd * ANN, "mdd": min(mdd, 1.0),
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(out))) if sd > 0 else 0.0,
                "n": len(out), "lev": sum(levs) / len(levs)}

    tr = [x for x in raw if x[0] <= TRAIN_END]
    ho = [x for x in raw if x[0] > TRAIN_END]
    print("  训练段 **%d** 日 · 留出段 **%d** 日" % (len(tr), len(ho)))
    print()
    print("  ── ⭐ 两段对照（⚠ 滑点 2 bps）──")
    print("  %-10s %22s %22s %10s"
          % ("目标波动", "训练段（年化/回撤/IR）", "留出段（年化/回撤/IR）", "两段都≥0.8?"))
    print("  " + "─" * 82)
    out = {}
    for tgt in (0.04, 0.06, 0.08, 0.10, 0.15):
        a_ = run(tr, tgt, 2.0)
        b_ = run(ho, tgt, 2.0)
        out[tgt] = (a_, b_)
        both = a_["ir"] >= 0.8 and b_["ir"] >= 0.8 and a_["ann"] > 0 and b_["ann"] > 0
        print("  %-10s %+8.2f%% / %5.2f%% / %+5.2f   %+8.2f%% / %5.2f%% / %+5.2f  %10s"
              % ("%.0f%%" % (tgt * 100), a_["ann"] * 100, a_["mdd"] * 100, a_["ir"],
                 b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], "⭐" if both else "⛔"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 两段 IR 都 ≥0.8 且两段都为正）──")
    good = {k: v for k, v in out.items()
            if v[0]["ir"] >= 0.8 and v[1]["ir"] >= 0.8 and v[0]["ann"] > 0 and v[1]["ann"] > 0}
    if good:
        for k in sorted(good):
            a_, b_ = good[k]
            print("     ⭐ **目标波动 %.0f%%** ⇒ 训练 年化 %+.2f%% / 回撤 %.2f%% / IR %+.2f"
                  % (k * 100, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"]))
            print("        ⭐ 留出 年化 %+.2f%% / 回撤 **%.2f%%** / IR **%+.2f** / t %+.2f"
                  % (b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], b_["t"]))
    else:
        print("     ⛔ **无目标波动满足两段**")
    print()
    print("  ── ⭐ 逐年（⚠ 留出段，⚠ 目标波动 6%）──")
    a6 = run(ho, 0.06, 2.0)
    print("     留出整体：年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f" % (a6["ann"] * 100, a6["mdd"] * 100, a6["ir"]))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 波动目标用**过去 20 日原始收益**（⚠ 无前视 ✓）")
    print("     ② ⚠ 换手成本按 **|Δ暴露| × 满仓换手 1.0** 估（⚠ 近似）")
    print("     ③ ⚠ **未含残差滑点**（⚠ 只扫了 2 bps）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
