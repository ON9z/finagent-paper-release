# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 主连换月跳空检验（⚠ 从未做过的数据完整性检查）。

## 为什么（⚠ 这是一个真实的假信号源）
⚠ **我用的价格是主连（`futures_daily` 的 `open/high/low/close`）** ⇒
⛔ **主连在【换月】时会有【跳空】** ⇒ ⚠ **那个跳空【不是真实收益】** ✓
⚠ **例如**：主力从 2610 换到 2612 ⇒ 若 2612 比 2610 贵 3% ⇒
⛔ **主连价会"跳"3%** ⇒ ⭐ **而我的策略会把它当成【日内收益】** → **假信号** ✓

## ⚠ 本器怎么查（⚠ 不需要换月日历）
⭐ **思路**：⭐ **换月的征兆 = 隔夜跳空异常** ⇒
| # | 检验 |
|---|---|
| **1** | ⭐ **夜盘段跳空 `open/prev_close − 1` 的分布**（⚠ 找异常尾部）|
| **2** | ⭐ **看盈亏是否集中在【跳空异常日】** |
| **3** | ⭐ **把跳空 > 阈值 的品种-日【剔除】后重算**（⚠ 敏感性）|

## ⚠ 判据（⛔ 不改）
⭐ 若剔除跳空异常后 ⭐ **年化掉一半以上** ⇒ ⛔ **说明收益来自数据缺陷** ✓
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
CAP_N1 = 400_000
TOPN = 8
N_HOLD = 6
LOTS = 3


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
    print("⭐⭐⭐⭐⭐ 主连换月跳空检验（⚠ 从未做过的数据完整性检查）")
    print("═" * 106)

    # ⭐ ① 夜盘段跳空的分布（⚠ open/prev_close − 1）
    gaps = []
    for s, arr in S.items():
        for i in range(1, len(arr)):
            _d, op, _h, _l, cl, _v = arr[i]
            pc = arr[i - 1][4]
            if not op or not pc or op <= 0 or pc <= 0:
                continue
            g = op / pc - 1.0
            if abs(g) < 0.60:
                gaps.append(g)
    gaps.sort()
    n = len(gaps)
    print("  ── ① ⭐ **隔夜跳空 `open/prev_close − 1` 的分布**（⚠ %d 个样本）──" % n)
    for q in (0.001, 0.01, 0.05, 0.25, 0.50, 0.75, 0.95, 0.99, 0.999):
        print("     %6.2f%% 分位 ⇒ **%+.3f%%**" % (q * 100, gaps[int(q * (n - 1))] * 100))
    big = [g for g in gaps if abs(g) > 0.05]
    print("     ⚠ **|跳空| > 5%% 的样本 = %d 个（%.3f%%）** ⇒ ⭐ 这些疑似换月或极端事件"
          % (len(big), 100.0 * len(big) / n))
    for thr in (0.03, 0.05, 0.08, 0.10):
        c = sum(1 for g in gaps if abs(g) > thr)
        print("     |跳空| > %4.0f%% ⇒ %6d 个（%.3f%%）" % (thr * 100, c, 100.0 * c / n))

    def run(max_gap):
        """⭐ max_gap：⚠ 若某腿在【换仓日】的跳空超此值 ⇒ 剔除该腿"""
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
            sig, nxt, n1 = {}, {}, {}
            for s in UNIV:
                arr = S[s]
                i = IDX[s].get(d)
                if i is None or i < 62 or i + 1 >= len(arr):
                    continue
                _dd, op, _h, _l, cl, _v = arr[i]
                _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
                if not op or op <= 0 or not op1:
                    continue
                # ⚠ 剔跳空异常（⚠ 用【当日与次日】两段）
                if max_gap is not None:
                    pc = arr[i - 1][4] if i >= 1 else cl
                    g1 = op / pc - 1.0 if pc else 0.0
                    g2 = op1 / cl - 1.0 if cl else 0.0
                    if abs(g1) > max_gap or abs(g2) > max_gap:
                        continue
                it = cl / op - 1.0
                r = cl1 / op1 - 1.0
                if abs(it) > 0.15 or abs(r) > 0.3:
                    continue
                sig[s] = -it
                nxt[s] = r
                n1[s] = cl * spec[s]["mult"]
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
                    legs.append({"side": side, "n1": n1[s], "r": nxt[s]})
                if not ok:
                    break
            if ok and len(legs) == 2 * TOPN:
                daily.append((d, legs))
        perday = []
        for idx, (d, legs) in enumerate(daily):
            ch = (idx % N_HOLD == 0)
            pnl, cost = 0.0, 0.0
            for lg in legs:
                nt = LOTS * lg["n1"]
                pnl += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                if ch:
                    cost += nt * 2 * (FEE + 2.0) / 10000.0
            perday.append(pnl - cost)
        if not perday:
            return None
        nav, peak, mdd = CAP, CAP, 0.0
        for x in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        m = sum(perday) / len(perday)
        sd = math.sqrt(sum((x - m) ** 2 for x in perday) / (len(perday) - 1))
        return {"ann": ann, "mdd": mdd, "ir": (m / sd) * ANN if sd > 1e-12 else 0.0,
                "n": len(perday), "nav": nav, "tot": sum(perday)}

    print()
    print("  ── ② ⭐ **剔除跳空异常后重算**（⚠ 逐腿剔）──")
    print("  %-14s %7s %12s %11s %9s %14s" % ("跳空上限", "有效日", "真实年化", "回撤", "IR", "总盈亏(元)"))
    print("  " + "─" * 74)
    base = run(None)
    print("  %-14s %7d %+11.2f%% %10.2f%% %+8.2f %14.0f"
          % ("无剔除", base["n"], base["ann"] * 100, base["mdd"] * 100, base["ir"], base["tot"]))
    res = {}
    for mg in (0.10, 0.08, 0.05, 0.04, 0.03, 0.02):
        r = run(mg)
        if r is None:
            continue
        res[mg] = r
        print("  %-14s %7d %+11.2f%% %10.2f%% %+8.2f %14.0f"
              % ("|跳空|>%.0f%%剔" % (mg * 100), r["n"], r["ann"] * 100,
                 r["mdd"] * 100, r["ir"], r["tot"]))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化是否掉一半以上）──")
    if res:
        worst = min(res.values(), key=lambda r: r["ann"])
        print("     ⭐ 基准年化 **%+.2f%%** ⇒ ⭐ 最严剔除后 **%+.2f%%**（= 基准的 **%.0f%%**）"
              % (base["ann"] * 100, worst["ann"] * 100,
                 100.0 * worst["ann"] / base["ann"] if base["ann"] else 0))
        if worst["ann"] < 0.5 * base["ann"]:
            print("     ⛔⛔ **掉了一半以上 ⇒ 收益可能来自数据缺陷**")
        else:
            print("     ⭐ **未掉一半 ⇒ 收益【不是】跳空假象** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 剔除的是**腿**（⚠ 不是整日）⇒ ⚠ 会改变腿数")
    print("     ② ⚠ **换月日历我拿不到** ⇒ ⭐ 用跳空作代理（⚠ 近似）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
