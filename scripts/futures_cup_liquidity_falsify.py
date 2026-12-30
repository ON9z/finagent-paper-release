# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 顾问 Q5 的证伪检验：⭐ **流动性分层**（剔除成交额后 30%）。

## 顾问裁决（⚠ 逐字）
> **Q5**：「**最大未检验假设是"09:00进、15:00出的回测价可实盘成交，
>  且收益不是低流动性/不可交易品种驱动」**⇒
> ⭐ 动作：「用 09:00-09:05 和 14:55-15:00 VWAP 重跑，并**剔除成交额后 30% 品种**；
>  ⭐ **若 IR 跌破 0.7 或 t<2 ⇒ 该假设被证伪**」

## ⚠ 本器（⚠ 顾问的判据逐字用）
⭐ **分层**：按 `volume × close`（⚠ 成交额代理）分三层 ⇒ ⭐ **每层独立跑** ✓
⭐ **判据**：⭐ **剔除后 30% 后 IR 是否仍 ≥0.7 且 t ≥2** ✓

## ⚠ 为什么这个检验对（⚠ 已证的事实）
⭐ 我先前在**商品日内反转**上测过流动性分层：**高流动层 IR 0.41 · 中 1.00 · 低 1.14**
⇒ ⚠ **即那个策略由【低流动品种】驱动** ⇒ ⭐ **本器就查这一版是不是同一个病** ✓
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
        "SELECT symbol, trade_date, open, high, low, close, volume FROM futures_daily "
        "WHERE trade_date>='2015-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, vol in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl, vol or 0.0))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 顾问 Q5 的证伪检验：流动性分层（剔除成交额后 30%）")
    print("═" * 108)

    # ⭐ 成交额（⚠ 用【训练段中位】⇒ ⚠ 无前视）
    turn = {}
    for s, arr in S.items():
        v = sorted(x[4] * x[5] for x in arr if x[0] <= TRAIN_END and x[5] > 0)
        if len(v) >= 100:
            turn[s] = v[len(v) // 2]
    ranked = sorted(turn, key=lambda k: -turn[k])
    n = len(ranked)
    print("  品种 **%d**（⚠ 有训练段成交额的）" % n)
    print("  ⚠ 成交额中位（⚠ 训练段）分位：")
    for q, lab in ((0.1, "10%"), (0.3, "30%"), (0.5, "中位"), (0.7, "70%"), (0.9, "90%")):
        i = min(n - 1, int(q * (n - 1)))
        print("     %-5s %14.3e" % (lab, turn[ranked[i]]))
    TIERS = {
        "★全部": ranked,
        "前70%（剔后30%）": ranked[:int(n * 0.7)],
        "高流动前35%": ranked[:int(n * 0.35)],
        "中流动35~70%": ranked[int(n * 0.35):int(n * 0.7)],
        "低流动后30%": ranked[int(n * 0.7):],
    }

    def build(univ):
        out = []
        for d in days:
            sig, nxt = {}, {}
            for s in univ:
                arr = S[s]
                i = IDX[s].get(d)
                if i is None or i < 61 or i + 1 >= len(arr):
                    continue
                _dd, op, _h, _l, cl, _v = arr[i]
                _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
                if not op or op <= 0 or not op1:
                    continue
                v = cl / op - 1.0
                r = cl1 / op1 - 1.0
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

    def run(seg, tgt=0.06, slip=2.0):
        out, hist, levs = [], [], []
        for d, r in seg:
            if len(hist) >= 20:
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
    print("  ── ⭐ 逐层独立跑（⚠ 波动目标 6% · 滑点 2bps · 两段全报）──")
    print("  %-18s %6s %24s %24s"
          % ("层", "品种", "训练 年化/IR/t", "留出 年化/IR/t"))
    print("  " + "─" * 78)
    allres = {}
    for lab, univ in TIERS.items():
        seg = build(univ)
        if not seg:
            continue
        tr = [x for x in seg if x[0] <= TRAIN_END]
        ho = [x for x in seg if x[0] > TRAIN_END]
        a_ = st(run(tr))
        b_ = st(run(ho))
        if a_ is None or b_ is None:
            continue
        allres[lab] = (seg, a_, b_, len(univ))
        print("  %-18s %6d %+8.2f%%/%+5.2f/%+5.2f   %+8.2f%%/%+5.2f/%+5.2f"
              % (lab, len(univ), a_["ann"] * 100, a_["ir"], a_["t"],
                 b_["ann"] * 100, b_["ir"], b_["t"]))

    print()
    print("  ── ⭐⭐⭐ 顾问判据（⭐ **剔后30% 后 IR 是否仍 ≥0.7 且 t ≥2**）──")
    key = "前70%（剔后30%）"
    if key in allres:
        seg, a_, b_, nu = allres[key]
        print("     ⭐ **剔后 30%%**（⚠ 留 **%d** 个品种）：" % nu)
        print("        训练：年化 %+.2f%% · IR **%+.2f** · t **%+.2f**"
              % (a_["ann"] * 100, a_["ir"], a_["t"]))
        print("        留出：年化 %+.2f%% · IR **%+.2f** · t **%+.2f** · 日胜率 %.1f%%"
              % (b_["ann"] * 100, b_["ir"], b_["t"], b_["win"] * 100))
        ok = b_["ir"] >= 0.7 and b_["t"] >= 2.0
        print("        ⇒ %s" % ("⭐ **通过**（⚠ IR≥0.7 且 t≥2）⇒ **假设未被证伪**"
                               if ok else "⛔⛔ **证伪**（⚠ IR<0.7 或 t<2）"))
    # ⭐ 逐年（剔后30%）
    if key in allres:
        seg = allres[key][0]
        full = run(seg)
        byyear = collections.defaultdict(list)
        for d, x in full:
            byyear[d[:4]].append((d, x))
        print()
        print("     ⭐ **剔后 30% · 逐年**：")
        npos = 0
        for y in sorted(byyear):
            r = st(byyear[y])
            if r is None:
                continue
            if r["ann"] > 0:
                npos += 1
            print("        %s ⇒ 年化 %+7.2f%% · IR %+5.2f · 日胜率 %.1f%%"
                  % (y, r["ann"] * 100, r["ir"], r["win"] * 100))
        print("        ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 成交额用 **`volume × close`**（⚠ 代理，⛔ 非真实成交额）")
    print("     ② ⚠ 分层用**训练段中位**（⚠ 无前视 ✓）")
    print("     ③ ⚠ **未做 VWAP 检验**（⚠ 顾问也提了；⚠ 分钟数据只有 3 天）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
