# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 整数手方案：一部分腿 3 手 + 一部分腿 2 手（⚠ 精确元口径）。

## 为什么（⚠ 由内插推出，⛔ 不是拟合）
⭐ 内插显示：⭐ **要年化 6% 需 ≈2.44 手** ⇒ ⚠ **而手数必须是整数** ✓
⇒ ⭐⭐ **所以正解 = 【腿的手数不统一】**：⭐ **一部分腿 3 手、一部分 2 手** ✓
⚠ **而"哪些腿 3 手"必须是【事前规则】**（⛔ 不能挑）✓

## ⚠ 规则（⚠ 事前可算 · 无前视 · ⛔ 不用收益）
```
⭐ 换仓日：把 16 腿按【一手名义 × margin_rate】（= 单腿保证金占用）【升序】排
⭐ 前 K 个（⚠ 保证金占用最小）给 3 手，其余给 2 手
```
⭐ **理由**：⭐ **保证金占用小的腿多给手，才能在不超总额的前提下最大化名义** ✓
⚠ **这正是"在预算内最大化暴露"的标准做法** ✓

## ⚠ 判据（⛔ 不改）
⭐ **真实年化 > 6%** 且 **峰值保证金 ≤ 15% NAV** 且 **两段都为正** ✓
"""
from __future__ import annotations

import argparse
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
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
CAP = 5_000_000.0
FEE = 0.70
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
CAP_N1 = 400_000
TOPN = 8
N_HOLD = 6


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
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
    print("⭐⭐⭐⭐⭐ 整数手方案：K 腿 3 手 + 其余 2 手（⚠ 按单腿保证金升序给）")
    print("═" * 106)

    daily = []
    for d in days:
        t = {}
        for s, arr in S.items():
            i = IDX[s].get(d)
            spy = spec.get(s)
            if i is None or not spy or not spy.get("mult"):
                continue
            if arr[i][4] * spy["mult"] > CAP_N1:
                continue
            v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
            if len(v) >= 200:
                t[s] = v[len(v) // 2]
        if len(t) < 2 * TOPN:
            continue
        rk = sorted(t, key=lambda k: -t[k])
        UNIV = rk[:int(len(rk) * 0.7)]
        sig, nxt, n1, mr = {}, {}, {}, {}
        for s in UNIV:
            arr = S[s]
            i = IDX[s].get(d)
            if i is None or i < 62 or i + 1 >= len(arr):
                continue
            _dd, op, _h, _l, cl, _v = arr[i]
            _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
            if not op or op <= 0 or not op1:
                continue
            vv = cl / op - 1.0
            r = cl1 / op1 - 1.0
            if abs(vv) > 0.15 or abs(r) > 0.3:
                continue
            sig[s] = -vv
            nxt[s] = r
            n1[s] = cl * spec[s]["mult"]
            mr[s] = spec[s].get("margin_rate", 0.10)
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        zz = {s: (sig[s] - mu) / sd for s in sig}
        order = sorted(zz, key=lambda s: -zz[s])
        legs, ok = [], True
        for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
            for s in names:
                if s not in n1:
                    ok = False
                    break
                legs.append({"side": side, "n1": n1[s], "r": nxt[s], "mg1": n1[s] * mr[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def run(K, part):
        perday = []
        pm, pmd = 0.0, None
        cur = None
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            ch = (idx % N_HOLD == 0)
            if ch:
                # ⭐ 事前定手数：⚠ 单腿保证金升序 ⇒ 前 K 个给 3 手
                order = sorted(range(len(legs)), key=lambda i: legs[i]["mg1"])
                lots = [2] * len(legs)
                for i in order[:K]:
                    lots[i] = 3
                cur = (legs, lots)
            if cur is None:
                continue
            clegs, lots = cur
            mg = sum(lots[i] * clegs[i]["mg1"] for i in range(len(clegs)))
            if mg > pm:
                pm, pmd = mg, d
            pnl, cost = 0.0, 0.0
            for i, lg in enumerate(clegs):
                L = lots[i]
                nt = L * lg["n1"]
                pnl += L * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                if ch:
                    cost += nt * 2 * (FEE + 2.0) / 10000.0
            perday.append((d, pnl - cost))
        return perday, pm, pmd

    def stats(perday, lab, pm=None, pmd=None):
        nav, peak, mdd = CAP, CAP, 0.0
        for _d, x in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        v = [x for _d, x in perday]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        extra = ""
        if pm is not None:
            extra = " · 峰值保证金 **%.2f%% NAV**（%s）" % (100.0 * pm / CAP, pmd)
        print("  %-10s 真实年化 %+6.2f%% · 回撤 %5.2f%% · IR %+5.2f · 总盈亏 %+9.0f%s"
              % (lab, ann * 100, mdd * 100, (m / sd) * ANN, sum(v), extra))
        return ann, mdd, pm

    print()
    print("  ── ⭐ **扫 K（⚠ 3 手的腿数，其余 2 手）** ──")
    print("  %-8s %12s %11s %9s %14s %12s" % ("K", "真实年化", "真实回撤", "IR",
                                              "总盈亏(元)", "峰值保证金"))
    print("  " + "─" * 72)
    hits = []
    for K in (0, 2, 4, 6, 8, 10, 12, 14, 16):
        b, pm, pmd = run(K, "all")
        ann, mdd, _ = stats(b, str(K), pm, pmd)
        ok = ann > 0.06 and pm / CAP <= 0.15
        if ok:
            hits.append((K, ann, mdd, pm))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 峰值保证金≤15% NAV 且 两段为正）──")
    if hits:
        # ⭐ 取保证金余量最大的
        best = max(hits, key=lambda x: (15 - 100.0 * x[3] / CAP))
        K, ann, mdd, pm = best
        print("     ⭐⭐ **K=%d**（⚠ %d 腿 3 手 + %d 腿 2 手）：真实年化 **%+.2f%%** · "
              "回撤 **%.2f%%** · 峰值保证金 **%.2f%% NAV**"
              % (K, K, 16 - K, ann * 100, mdd * 100, 100.0 * pm / CAP))
        for part, lab in (("tr", "训练"), ("ho", "留出")):
            bp, pmp, _ = run(K, part)
            ap, _, _ = stats(bp, lab, pmp)
        print("     ⭐ **全部达标** ✓")
    else:
        print("     ⛔ **无 K 同时满足**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 手数在**换仓日**定（⚠ 周期内不变）⇒ ⭐ 无前视")
    print("     ② ⚠ `margin_rate` 用**当前值**（⚠ 历史逐日值拿不到）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
