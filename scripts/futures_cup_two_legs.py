# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 两条腿：日盘段反转（09:00→15:00）× 隔夜段反转（15:00→09:00）组合。

## 为什么（⚠ 由前几轮推出）
| 腿 | 训练 年化/回撤/IR | 留出 年化/回撤/IR |
|---|---|---|
| ⛔ **夜盘段**（15:00→09:00） | −11.12% / 56.09% / −0.88 | −3.94% / 26.20% / −0.20 |
| ⭐ **日盘段**（09:00→15:00） | +15.73% / 13.12% / +1.00 | +36.67% / 24.45% / +1.63 |
⇒ ⭐ **两条腿【方向相反】** ⇒ ⭐ **信息独立（⚠ 负相关）** ⇒
⭐ **组合可能【两者都优于】** ✓（⚠ 而组合两个不相关的东西能提 IR 是数学事实，
⚠ 我先前在"商品×国债"上验证过：1.23/0.76 → 1.39）

## ⚠ 纪律（⚠ 治我"七次同形"的病）
⭐ 组合权重 **只用训练段选** ⇒ **留出段只看一次** ✓
⭐ 并报**逐年**与**去掉最好的年后**的读法（⚠ 治"靠某一年"）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **两段年化都为正** · **留出 IR ≥0.8** · **去掉最好的年后年化仍为正** ✓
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
        "WHERE trade_date>='2015-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 两条腿组合：日盘段反转 × 隔夜段反转")
    print("═" * 108)

    def leg(which):
        """⭐ 返回逐日 (日期, 组合原始收益)（⚠ which='day' 用 close/open；'night' 用 open/close_{t−1}）"""
        out = []
        for d in days:
            sig, nxt = {}, {}
            for s, arr in S.items():
                i = IDX[s].get(d)
                if i is None or i < 61 or i + 1 >= len(arr):
                    continue
                _dd, op, _h, _l, cl = arr[i]
                pc = arr[i - 1][4]
                _d2, op1, _h1, _l1, cl1 = arr[i + 1]
                if not op or op <= 0 or not pc or not op1:
                    continue
                if which == "day":
                    v = cl / op - 1.0
                    r = cl1 / op1 - 1.0
                else:
                    v = op / pc - 1.0
                    r = op1 / cl - 1.0
                if abs(v) > 0.15 or abs(r) > 0.3:
                    continue
                sig[s] = -v
                nxt[s] = r
            if len(sig) < 2 * TOPN:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {s: (x - mu) / sd for s, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            w = {s: 1.0 / TOPN for s in order[:TOPN]}
            w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
            out.append((d, sum(w[s] * nxt[s] for s in w)))
        return out

    DAY = leg("day")
    NIGHT = leg("night")
    common = sorted(set(d for d, _ in DAY) & set(d for d, _ in NIGHT))
    dm = dict(DAY)
    nm = dict(NIGHT)
    print("  日盘腿 **%d** 日 · 隔夜腿 **%d** 日 · 共同 **%d** 日（%s → %s）"
          % (len(DAY), len(NIGHT), len(common), common[0], common[-1]))

    def cc(xs, ys):
        n = len(xs)
        mx, my = sum(xs) / n, sum(ys) / n
        sx = math.sqrt(sum((x - mx) ** 2 for x in xs) / (n - 1))
        sy = math.sqrt(sum((y - my) ** 2 for y in ys) / (n - 1))
        return (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (n - 1) / (sx * sy)
                if sx * sy > 0 else 0.0)
    print("  ⭐ **ρ(日盘腿, 隔夜腿) = %+.3f**"
          % cc([dm[d] for d in common], [nm[d] for d in common]))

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
                "mdd": min(mdd, 1.0), "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v),
                "win": sum(1 for x in v if x > 0) / len(v)}

    print()
    print("  ── ① ⭐ **只用训练段选 α**（⚠ α = 隔夜腿权重）──")
    print("  %-8s %24s" % ("α(隔夜)", "训练 年化/回撤/IR"))
    print("  " + "─" * 36)
    trs = {}
    for al in (0.0, 0.15, 0.3, 0.4, 0.5, 0.6, 0.7, 0.85, 1.0):
        seg = [(d, (1 - al) * dm[d] + al * nm[d]) for d in common]
        tr = [x for x in seg if x[0] <= TRAIN_END]
        r = st(run(tr, 0.06, 2.0))
        if r is None:
            continue
        trs[al] = r
        print("  %-8.2f %+9.2f%% / %5.2f%% / %+5.2f" % (al, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
    a_best = max(trs, key=lambda k: trs[k]["ir"])
    print("     ⭐ **训练段最佳 α = %.2f**（⚠ 训练 IR %+.2f）" % (a_best, trs[a_best]["ir"]))

    print()
    print("  ── ② ⭐⭐ **留出段（⚠ 只看一次）** ──")
    print("  %-22s %26s %9s" % ("规格", "留出 年化/回撤/IR", "两段≥0.8?"))
    print("  " + "─" * 60)
    results = {}
    for lab, al in (("纯日盘腿 α=0", 0.0), ("纯隔夜腿 α=1", 1.0),
                    ("⭐ 训练最优 α=%.2f" % a_best, a_best),
                    ("等风险 α=0.5", 0.5)):
        seg = [(d, (1 - al) * dm[d] + al * nm[d]) for d in common]
        tr = [x for x in seg if x[0] <= TRAIN_END]
        ho = [x for x in seg if x[0] > TRAIN_END]
        a_ = st(run(tr, 0.06, 2.0))
        b_ = st(run(ho, 0.06, 2.0))
        if a_ is None or b_ is None:
            continue
        results[lab] = (seg, a_, b_)
        both = a_["ir"] >= 0.8 and b_["ir"] >= 0.8
        print("  %-22s %+8.2f%% / %5.2f%% / %+5.2f %9s"
              % (lab, b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], "⭐" if both else "⛔"))
    print()
    print("  ── ③ ⭐ **逐年**（⚠ 训练最优 α）──")
    seg, a_, b_ = results["⭐ 训练最优 α=%.2f" % a_best]
    full = run(seg, 0.06, 2.0)
    byyear = collections.defaultdict(list)
    for d, x in full:
        byyear[d[:4]].append((d, x))
    print("  %-6s %8s %12s %9s %9s %9s" % ("年", "观测", "年化", "**IR**", "日胜率", "段"))
    print("  " + "─" * 60)
    npos = 0
    anns = {}
    for y in sorted(byyear):
        r = st(byyear[y])
        if r is None:
            continue
        if r["ann"] > 0:
            npos += 1
        anns[y] = r["ann"]
        print("  %-6s %8d %11.2f%% %+8.2f %8.1f%% %9s"
              % (y, r["n"], r["ann"] * 100, r["ir"], r["win"] * 100,
                 "训练" if y <= TRAIN_END[:4] else "留出"))
    r_all = st(full)
    print("  %-6s %8d %11.2f%% %+8.2f %8.1f%%"
          % ("全部", r_all["n"], r_all["ann"] * 100, r_all["ir"], r_all["win"] * 100))
    print("     ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))
    # ⭐ 去掉最好的年
    if anns:
        best_y = max(anns, key=lambda k: anns[k])
        rest = [x for d, x in full if d[:4] != best_y]
        rr = st([(d, x) for d, x in full if d[:4] != best_y])
        print("     ⭐ **去掉最好的一年（%s）后**：年化 %+.2f%% · IR %+.2f · 日胜率 %.1f%%"
              % (best_y, rr["ann"] * 100, rr["ir"], rr["win"] * 100))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 两段正 + 留出 IR≥0.8 + 去掉最好的年仍为正）──")
    seg, a_, b_ = results["⭐ 训练最优 α=%.2f" % a_best]
    best_y = max(anns, key=lambda k: anns[k]) if anns else None
    rr = st([(d, x) for d, x in full if d[:4] != best_y]) if best_y else None
    ok = (a_["ann"] > 0 and b_["ann"] > 0 and b_["ir"] >= 0.8
          and rr is not None and rr["ann"] > 0)
    if ok:
        print("     ⭐⭐ **通过**：α = %.2f" % a_best)
        print("        训练 年化 %+.2f%% / 回撤 %.2f%% / IR %+.2f"
              % (a_["ann"] * 100, a_["mdd"] * 100, a_["ir"]))
        print("        留出 年化 %+.2f%% / 回撤 %.2f%% / IR %+.2f / t %+.2f"
              % (b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], b_["t"]))
        print("        去掉 %s 年后 年化 %+.2f%% / IR %+.2f" % (best_y, rr["ann"] * 100, rr["ir"]))
    else:
        print("     ⛔ **未通过**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 隔夜腿用 `open/close_{t−1}`（⚠ 含 15:00→21:00 空档）")
    print("     ② ⚠ 两腿**共同日**才组合（⚠ 已报 n）")
    print("     ③ ⚠ 等权 TOPN（⛔ 未做风险平价）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
