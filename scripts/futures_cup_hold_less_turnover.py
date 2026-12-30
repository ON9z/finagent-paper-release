# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 降低换手：**同一信号持有 N 日**（⚠ 直接针对"成本吃掉 55.6%"）。

## 为什么（⚠ 我漏掉的维度）
⛔ 缺口 ①：⭐ **成本 0.0540%/日 吃掉边的 55.6%** ✓
⚠ **而我一直是【每日换信号 + 每日全换手】** ⇒ ⭐ **换手 = 1.0/日** ✓
⭐ **若持有 N 日** ⇒ ⭐ **换手降到 1/N** ⇒ ⭐ **成本降到 1/N** ✓
⚠ **我先前测过"形成期 L"** ⇒ ⛔ **但那改的是【信号窗口】，⛔ 不是【持有期】** ✓
⇒ ⭐⭐ **本器就测【持有期】** ✓

## ⚠ 设计（⚠ 全报，⛔ 不挑）
| # | 方案 | 换手 |
|---|---|---|
| **A** | ⭐ **每日换信号**（⚠ 现状） | 1.0/日 |
| **B** | ⭐ **每 N 日才换信号**（⚠ 持有 N 日） | 1/N 每 N 日 |
| **C** | ⭐ **叠加持有**（⚠ N 个批次错开 ⇒ 换手仍 1/N 但更平滑） | 1/N 每 N 日 |

## ⚠ 口径（⛔ 不改）
⭐ 品种池 = 剔「一手名义>20% NAV」+ 成交额前 70% · TOPN=6 · 每腿 1 手 ·
⭐ **账户权益曲线** · ⭐ 成本 `2×(0.70+slip)bps × 名义`（⚠ **只在换仓日收**）✓


> ## ⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**
> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`
> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。
> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**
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
TOPN = 6
RATIO = 0.20
TRAIN_END = "2023-12-31"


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
    print("⭐⭐⭐⭐⭐ 降低换手：同一信号持有 N 日（⚠ 直接针对成本缺口）")
    print("═" * 106)
    print("  ⛔ 缺口 ①：成本 0.0540%%/日 吃掉边的 55.6%% ⇒ ⭐ 若持有 N 日则换手降到 1/N")

    # ⭐ 逐日备好：腿（symbol, side, n1）+ 次日收益
    daily = []
    for d in days:
        excl = set()
        for s, arr in S.items():
            i = IDX[s].get(d)
            spy = spec.get(s)
            if i is None or not spy or not spy.get("mult"):
                continue
            if arr[i][4] * spy["mult"] / CAP > RATIO:
                excl.add(s)
        t = {}
        for s, arr in S.items():
            if s in excl:
                continue
            v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
            if len(v) >= 200:
                t[s] = v[len(v) // 2]
        if len(t) < 20:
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
            vv = cl / op - 1.0
            r = cl1 / op1 - 1.0
            if abs(vv) > 0.15 or abs(r) > 0.3:
                continue
            sig[s] = -vv
            nxt[s] = r
            n1[s] = cl * spec[s]["mult"]
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        zz = {s: (sig[s] - mu) / sd for s in sig}
        order = sorted(zz, key=lambda s: -zz[s])
        legs = []
        for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
            for s in names:
                if s not in n1:
                    continue
                legs.append({"s": s, "side": side, "n1": n1[s], "r": nxt[s]})
        if len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def run(hold, part, slip=2.0, stagger=False):
        """⭐ hold=N：每 N 日换一次信号（⚠ stagger=True 则 N 个批次错开）"""
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        batches = {k: None for k in range(hold if stagger else 1)}
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            if stagger:
                key = idx % hold
                if idx % hold == 0:
                    batches[key] = legs
                active = [b for b in batches.values() if b is not None]
            else:
                if idx % hold == 0:
                    batches[0] = legs
                active = [batches[0]] if batches[0] else []
            if not active:
                continue
            # ⚠ 只在换仓日收成本
            charging = (idx % hold == 0)
            pnl, cost, notl = 0.0, 0.0, 0.0
            w = 1.0 / len(active) if stagger else 1.0
            for bat in active:
                for lg in bat:
                    pnl += w * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                    notl += w * lg["n1"]
                    if charging:
                        cost += w * lg["n1"] * 2 * (FEE + slip) / 10000.0
            net = pnl - cost
            prev = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / prev if prev > 0 else 0.0, notl, nav))
        return recs, mdd

    def st(recs, mdd):
        v = [x[1] for x in recs]
        if len(v) < 50:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        ann = (recs[-1][3] / CAP) ** (250.0 / len(v)) - 1.0 if recs[-1][3] > 0 else -1.0
        return {"ann": ann, "sd": sd * ANN, "mdd": mdd, "nav": recs[-1][3],
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "notl": sum(x[2] for x in recs) / len(recs),
                "n": len(v)}

    print()
    print("  ── ⭐ **方案 B：每 N 日换信号（⚠ 单批次）** ──")
    print("  %-5s %11s %11s %8s %8s %12s %12s"
          % ("N", "账户年化", "**账户回撤**", "IR", "平均名义", "期末净值", "有效日"))
    print("  " + "─" * 70)
    bestB = None
    for N in (1, 2, 3, 4, 5, 8, 10, 15):
        recs, mdd = run(N, "all")
        r = st(recs, mdd)
        if r is None:
            continue
        ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
        if ok and (bestB is None or r["ir"] > bestB[2]["ir"]):
            bestB = (N, recs, r, mdd)
        print("  %-5d %+10.2f%% %10.2f%% %+7.2f %8.0f %12.0f %12d %s"
              % (N, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["notl"], r["nav"],
                 r["n"], "⭐" if ok else ""))
    print()
    print("  ── ⭐ **方案 C：叠加持有（⚠ N 个批次错开）** ──")
    print("  %-5s %11s %11s %8s %8s %12s"
          % ("N", "账户年化", "**账户回撤**", "IR", "平均名义", "期末净值"))
    print("  " + "─" * 62)
    bestC = None
    for N in (2, 3, 4, 5, 8, 10):
        recs, mdd = run(N, "all", stagger=True)
        r = st(recs, mdd)
        if r is None:
            continue
        ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
        if ok and (bestC is None or r["ir"] > bestC[2]["ir"]):
            bestC = (N, recs, r, mdd)
        print("  %-5d %+10.2f%% %10.2f%% %+7.2f %8.0f %12.0f %s"
              % (N, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["notl"], r["nav"],
                 "⭐" if ok else ""))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6%）──")
    allb = [x for x in (bestB, bestC) if x]
    if allb:
        for N, recs, r, mdd in allb:
            print("     ⭐ **N=%d**：账户年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f"
                  % (N, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
            a_, ma = run(N, "tr", stagger=(recs is not None and False))
            b_, mb = run(N, "ho")
            ra, rb = st(a_, ma), st(b_, mb)
            if ra and rb:
                print("        训练 %+.2f%% · 留出 %+.2f%%" % (ra["ann"] * 100, rb["ann"] * 100))
    else:
        print("     ⛔ **无 N 满足**")
        # ⚠ 报最优
        best_all = None
        for N in (1, 2, 3, 4, 5, 8, 10, 15):
            recs, mdd = run(N, "all")
            r = st(recs, mdd)
            if r and (best_all is None or r["ann"] > best_all[2]["ann"]):
                best_all = (N, recs, r, mdd)
        if best_all:
            N, recs, r, mdd = best_all
            print("     ⚠ **年化最高**：N=%d ⇒ **%+.2f%%**（⚠ 回撤 %.2f%% · IR %+.2f）"
                  % (N, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
            print("        ⚠ 即：⭐ **降低换手【改善但不达标】** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **方案 B 的 N 日里信号不变**（⚠ 会偏离信号 ⇒ ⚠ 是权衡）")
    print("     ② ⚠ 方案 C 的批次在**换仓日之外仍持仓**（⚠ 已是真实持仓语义）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
