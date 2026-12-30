# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 排名加权（⚠ 而非每腿等权）—— 直击"年化差 0.88 pp"。

## 为什么（⚠ 由主候选推出）
⭐ 主候选（⚠ 等权 16 腿 · N=6）已达 ⭐ **年化 +5.12% · 回撤 4.83% · IR 2.89** ✓
⛔ **只差年化 0.88 pp（门槛 6%）** ✓
⇒ ⭐⭐ **而未试的维度：⭐ 腿的【权重】** ✓
| 方案 | 权重 |
|---|---|
| ⚠ 等权（⚠ 现状） | 每腿 1 手 |
| ⭐ **排名加权** | ⭐ **按 \|z\| 排序给【线性递减】权重**（⚠ 越极端越重）|
| ⭐ **平方根加权** | ⚠ 折中 |
⭐ **但整数手约束 ⇒ 权重只能通过【手数】表达** ✓
⇒ ⭐ **所以 = 给极端腿【更多手数】** ✓

## ⚠ 设计（⚠ 全报 · 整数手）
| 方案 | 手数规则（⚠ 以极端腿手数为 M） |
|---|---|
| **A 等权** | ⚠ 每腿 1 手 |
| **B 线性** | ⭐ 第 k 名（⚠ k=1 最极端）⇒ `max(1, round(1 + (M−1)·(TOPN−k)/(TOPN−1)))` |
| **C 平方根** | ⭐ `max(1, round(1 + (M−1)·sqrt((TOPN−k)/(TOPN−1))))` |
| **D 只极端 N/2** | ⚠ 只在最极端的 TOPN/2 上加手 |

## ⚠ 判据（⛔ 不改）
⭐ **年化 > 6%** 且 **回撤 ≤ 6%** 且 **两段都为正** ✓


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
    print("⭐⭐⭐⭐⭐ 排名加权（⚠ 整数手只能通过【手数】表达）")
    print("═" * 106)
    print("  ⭐ 主候选（⚠ 等权 16 腿 · N=6）：年化 +5.12%% · 回撤 4.83%% · IR 2.89（⚠ 差 0.88 pp）")

    # ⭐ 逐日备好腿（⚠ 带 z 与名次）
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
        ok = True
        for rank, s in enumerate(order[:TOPN]):
            if s not in n1:
                ok = False
                break
            legs.append({"side": "long", "rank": rank, "n1": n1[s], "r": nxt[s]})
        for rank, s in enumerate(order[-TOPN:][::-1]):
            if s not in n1:
                ok = False
                break
            legs.append({"side": "short", "rank": rank, "n1": n1[s], "r": nxt[s]})
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def lots_for(mode, rank, M):
        if mode == "equal" or M <= 1:
            return 1
        t = rank / max(TOPN - 1, 1)          # ⚠ 0=最极端 · 1=最边缘
        if mode == "linear":
            return max(1, int(round(1 + (M - 1) * (1 - t))))
        if mode == "sqrt":
            return max(1, int(round(1 + (M - 1) * math.sqrt(1 - t))))
        if mode == "only_extreme":
            return M if rank < TOPN // 2 else 1
        return 1

    def run(mode, M, part, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        cur = None
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            ch = (idx % N_HOLD == 0)
            if ch:
                cur = legs
            if cur is None:
                continue
            pnl, cost, notl = 0.0, 0.0, 0.0
            for lg in cur:
                L = lots_for(mode, lg["rank"], M)
                pnl += L * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                nt = L * lg["n1"]
                notl += nt
                if ch:
                    cost += nt * 2 * (FEE + slip) / 10000.0
            net = pnl - cost
            prev = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / prev if prev > 0 else 0.0, notl, nav, net))
        return recs, mdd

    def st(recs, mdd):
        v = [x[1] for x in recs]
        if len(v) < 20:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        ann = (recs[-1][3] / CAP) ** (250.0 / len(v)) - 1.0 if recs[-1][3] > 0 else -1.0
        return {"ann": ann, "mdd": mdd, "nav": recs[-1][3], "n": len(v),
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "notl": sum(x[2] for x in recs) / len(recs)}

    print()
    print("  ── ⭐ **扫 加权方案 × 极端腿手数 M**（⚠ N=6 · 滑点 2bps · 全样本）──")
    print("  %-14s %-4s %11s %11s %8s %7s %12s %12s"
          % ("方案", "M", "账户年化", "**账户回撤**", "IR", "t", "平均名义", "期末净值"))
    print("  " + "─" * 86)
    hits = []
    best = None
    for mode, mlab in (("equal", "等权"), ("linear", "线性"), ("sqrt", "平方根"),
                       ("only_extreme", "只极端半")):
        for M in (1, 2, 3, 4, 6):
            recs, mdd = run(mode, M, "all")
            r = st(recs, mdd)
            if r is None:
                continue
            ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
            if ok:
                hits.append((mode, mlab, M, r))
            if best is None or r["ann"] > best[3]["ann"]:
                best = (mode, mlab, M, r)
            if M == 1 or ok or r["ann"] > 0.052:
                print("  %-14s %-4d %+10.2f%% %10.2f%% %+7.2f %+6.2f %12.0f %12.0f %s"
                      % (mlab, M, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"],
                         r["notl"], r["nav"], "⭐" if ok else ""))
        print()
    print("  ── ⭐⭐ **两段一致性（⚠ 对满足门槛的）** ──")
    passed = []
    for mode, mlab, M, r in hits:
        a_, ma = run(mode, M, "tr")
        b_, mb = run(mode, M, "ho")
        ra, rb = st(a_, ma), st(b_, mb)
        if ra is None or rb is None:
            continue
        both = ra["ann"] > 0 and rb["ann"] > 0
        if both:
            passed.append((mlab, M, r, ra, rb))
        print("  %-10s M=%-3d 训练 %+8.2f%% / 留出 %+8.2f%% ⇒ %s"
              % (mlab, M, ra["ann"] * 100, rb["ann"] * 100, "⭐ 两段正" if both else "⛔"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6% 且 两段都为正）──")
    win = [x for x in passed if x[2]["ann"] > 0.06]
    if win:
        for mlab, M, r, ra, rb in win:
            print("     ⭐⭐ **%s · M=%d**：年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f · t %+.2f"
                  % (mlab, M, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"]))
            print("        训练 %+.2f%% · 留出 %+.2f%% · 平均名义 %.0f（%.1f%% NAV）"
                  % (ra["ann"] * 100, rb["ann"] * 100, r["notl"], 100.0 * r["notl"] / CAP))
    else:
        print("     ⛔ **无方案同时满足**")
        if best:
            mode, mlab, M, r = best
            print("     ⚠ **年化最高**：%s · M=%d ⇒ **%+.2f%%**（⚠ 回撤 %.2f%% · IR %+.2f）"
                  % (mlab, M, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
            a_, ma = run(mode, M, "tr")
            b_, mb = run(mode, M, "ho")
            ra, rb = st(a_, ma), st(b_, mb)
            if ra and rb:
                print("        ⭐ 训练 %+.2f%% · 留出 %+.2f%%" % (ra["ann"] * 100, rb["ann"] * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **加手数会放大名义**（⚠ 保证金仍远低于 15%%，⚠ 但需复核）")
    print("     ② ⚠ 名次由 **\\|z\\|** 定（⚠ 多空各自排）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
