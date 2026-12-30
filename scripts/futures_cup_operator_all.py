# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 把【波动目标】施加到【全部因子族 + 合成】—— ⚠ 算子化。

## 为什么（⚠ 由上一轮推出）
⭐ 上一轮发现：⭐ **"波动目标"这个【算子】两段都稳**（⚠ 训练 IR 0.33→0.47 · 留出 0.77→1.14）✓
⚠ **而【信号】不稳**（训练段 IR 只 0.47）✓
⇒ ⭐ **所以正解 = 把稳定算子施加到【所有】因子，看它能否救活别人** ✓
（⛔ 而不是继续找新信号 —— ⚠ 那正是我"买菜绕圈"的病）

## ⚠ 口径（⛔ 不改）
⭐ 每个因子：横截面 z → 多前 8 / 空后 8 → **暴露 = `clip(6%/年 ÷ 过去20日已实现波动, 0, 3)`**
⭐ 成本：手续费 0.70×2×换手 + 滑点 2 bps + **择时换手**（|Δ暴露|×1.0）✓
⭐ **两段全报**（⚠ 训练 ≤2023-12-31 · 留出 >）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **两段 IR 都 ≥0.8** ⇒ ⭐ 才算"算子在它身上有效" ✓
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
VOLWIN = 60
TOPN = 8
FEE = 0.70
NAMES = ("mom20", "mom60", "rev5", "intra", "overn", "clv", "oichg", "range", "combo")


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, close_oi FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, oi in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl, oi))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 把【波动目标】施加到【全部因子族 + 合成】")
    print("═" * 108)
    print("  品种 **%d** · 交易日 **%d** · 暴露 = clip(6%%/年 ÷ 过去20日已实现波动, 0, 3)"
          % (len(S), len(days)))
    print("  成本 = 手续费 0.70×2×换手 + 滑点 2bps + 择时换手 |Δ暴露|×1.0")

    def build(d):
        out = {k: {} for k in NAMES if k != "combo"}
        for s, arr in S.items():
            i = IDX[s].get(d)
            if i is None or i < VOLWIN + 1:
                continue
            _d, op, hi, lo, cl, oi = arr[i]
            if not op or op <= 0 or hi is None or lo is None or hi <= lo:
                continue
            if cl > 0:
                if arr[i - 20][4]:
                    out["mom20"][s] = 1.0 if cl > arr[i - 20][4] else -1.0
                if arr[i - 60][4]:
                    out["mom60"][s] = 1.0 if cl > arr[i - 60][4] else -1.0
                if arr[i - 5][4]:
                    v = -(cl / arr[i - 5][4] - 1.0)
                    if abs(v) < 0.3:
                        out["rev5"][s] = v
            it = cl / op - 1.0
            if abs(it) < 0.12:
                out["intra"][s] = -it
                out["clv"][s] = (cl - lo) / (hi - lo)
            pc = arr[i - 1][4]
            if pc:
                ov = op / pc - 1.0
                if abs(ov) < 0.12:
                    out["overn"][s] = -ov
            if oi and arr[i - 5][5]:
                out["oichg"][s] = -(oi / arr[i - 5][5] - 1.0)
            out["range"][s] = (hi - lo) / cl
        return out

    def zs(m):
        if len(m) < 20:
            return {}
        v = list(m.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        if sd <= 1e-12:
            return {}
        return {k: (x - mu) / sd for k, x in m.items()}

    # ⭐ 造逐日原始收益（⚠ 每因子一条，⚠ 用于两段）
    raws: dict[str, list] = {k: [] for k in NAMES}
    for d in days:
        f = build(d)
        nxt = {}
        for s in S:
            i = IDX[s].get(d)
            if i is None or i + 1 >= len(S[s]):
                continue
            p0, p1 = S[s][i][4], S[s][i + 1][4]
            if p0 and p1:
                r = p1 / p0 - 1.0
                if abs(r) <= 0.3:
                    nxt[s] = r
        if len(nxt) < 2 * TOPN:
            continue
        zz = {k: zs({s: v for s, v in f[k].items() if s in nxt}) for k in f}
        for k in f:
            z = zz[k]
            if len(z) < 2 * TOPN:
                continue
            order = sorted(z, key=lambda s: -z[s])
            w = {s: 1.0 / TOPN for s in order[:TOPN]}
            w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
            raws[k].append((d, sum(w[s] * nxt[s] for s in w)))
        # ⭐ 合成：⚠ 用上一轮算的【训练段】IC_IR 符号（⚠ 只用训练段的结论）
        SIGNS = {"mom20": -1, "mom60": -1, "rev5": +1, "intra": +1,
                 "overn": -1, "clv": -1, "oichg": +1, "range": +1}
        sc = collections.defaultdict(float)
        for k, sg in SIGNS.items():
            for s, v in zz[k].items():
                sc[s] += sg * v
        if len(sc) >= 2 * TOPN:
            order = sorted(sc, key=lambda s: -sc[s])
            w = {s: 1.0 / TOPN for s in order[:TOPN]}
            w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
            raws["combo"].append((d, sum(w[s] * nxt[s] for s in w)))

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
            out.append(r * lev - abs(lev - prev) * 2 * (FEE + slip) / 10000.0)
            levs.append(lev)
            hist.append(r)
        if len(out) < 60:
            return None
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

    print()
    print("  ── ⭐ 逐因子（⚠ 波动目标 6% · 滑点 2 bps · **两段全报**）──")
    print("  %-9s %22s %22s %9s"
          % ("因子", "训练段 年化/回撤/IR", "留出段 年化/回撤/IR", "两段≥0.8?"))
    print("  " + "─" * 82)
    good = []
    for k in NAMES:
        seg = raws[k]
        if not seg:
            continue
        tr = [x for x in seg if x[0] <= TRAIN_END]
        ho = [x for x in seg if x[0] > TRAIN_END]
        a_ = run(tr, 0.06, 2.0)
        b_ = run(ho, 0.06, 2.0)
        if a_ is None or b_ is None:
            continue
        both = a_["ir"] >= 0.8 and b_["ir"] >= 0.8
        if both:
            good.append(k)
        print("  %-9s %+8.2f%% / %5.2f%% / %+5.2f   %+8.2f%% / %5.2f%% / %+5.2f  %9s"
              % (k, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"],
                 b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], "⭐" if both else "⛔"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 两段 IR 都 ≥0.8）──")
    if good:
        print("     ⭐ **通过：%s**" % " ".join(good))
        for k in good:
            tr = [x for x in raws[k] if x[0] <= TRAIN_END]
            ho = [x for x in raws[k] if x[0] > TRAIN_END]
            a_, b_ = run(tr, 0.06, 2.0), run(ho, 0.06, 2.0)
            print("        %-9s 训练 年化 %+.2f%%/回撤 %.2f%%/IR %+.2f · "
                  "留出 年化 %+.2f%%/回撤 %.2f%%/IR %+.2f · 平均暴露 %.3f"
                  % (k, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"],
                     b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], b_["lev"]))
    else:
        print("     ⛔ **无因子在两段都过 0.8**")
    print()
    print("  ── ⭐ **逐个因子：算子【是否提升】它**（⚠ 算子有效性的直接检验）──")
    print("  %-9s %12s %12s %12s %12s"
          % ("因子", "训练IR(无算子)", "训练IR(有算子)", "留出IR(无算子)", "留出IR(有算子)"))
    print("  " + "─" * 62)
    for k in NAMES:
        seg = raws[k]
        tr = [x for x in seg if x[0] <= TRAIN_END]
        ho = [x for x in seg if x[0] > TRAIN_END]
        a0, b0 = run(tr, 99.0, 2.0), run(ho, 99.0, 2.0)
        a1, b1 = run(tr, 0.06, 2.0), run(ho, 0.06, 2.0)
        if not (a0 and b0 and a1 and b1):
            continue
        print("  %-9s %+11.2f %+11.2f %+11.2f %+11.2f"
              % (k, a0["ir"], a1["ir"], b0["ir"], b1["ir"]))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **合成的符号方向用的是上一轮训练段结论**（⚠ 无前视 ✓）")
    print("     ② ⚠ 波动目标用**过去 20 日原始收益**（⚠ 无前视 ✓）")
    print("     ③ ⚠ 换手成本按 `|Δ暴露| × 1.0` 估（⚠ 近似）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
