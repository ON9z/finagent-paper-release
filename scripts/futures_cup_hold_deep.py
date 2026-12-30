# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 持有期深挖：更长 N + 两段一致（⚠ 由「+4.96%/IR 2.69」推出）。

## 为什么（⚠ 由上一轮推出）
⭐ 上一轮：⭐ **持有 N 日把年化从 +0.57% 提到 +4.96%（N=15）而 IR 到 2.69** ✓
| N | 年化 | 回撤 | IR |
|---|---|---|---|
| 1 | +0.57% | **5.94%** | 0.23 |
| **2** | +2.97% | **3.79%** | **1.38** |
| 15 | **+4.96%** | 16.96% | **2.69** |
⚠ **但回撤随 N 涨** ⇒ ⭐ **本器找【年化>6% 且 回撤≤6%】的甜点** ✓

## ⚠ 设计（⚠ 全报）
⭐ **N ∈ {2,3,4,5,6,8,10,12,15,20,25,30,40,60}** ✓
⭐ **并做两段检验**（⚠ 训练 ≤2023-12-31 / 留出 >）✓
⭐ **并对 N 的甜点扫 TOPN**（⚠ 因为 TOPN 也影响名义与分散）✓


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
    print("⭐⭐⭐⭐⭐ 持有期深挖：更长 N + 两段一致")
    print("═" * 106)
    print("  ⭐ 上一轮：持有 N 日把年化从 +0.57%% 提到 +4.96%%（N=15）· IR 到 2.69")
    print("  ⚠ 但回撤随 N 涨（N=2 时仅 3.79%%）⇒ ⭐ 本器找甜点")

    def prep(topn):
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
            if len(sig) < 2 * topn:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            zz = {s: (sig[s] - mu) / sd for s in sig}
            order = sorted(zz, key=lambda s: -zz[s])
            legs = []
            for side, names in (("long", order[:topn]), ("short", order[-topn:])):
                for s in names:
                    if s not in n1:
                        continue
                    legs.append({"side": side, "n1": n1[s], "r": nxt[s]})
            if len(legs) == 2 * topn:
                daily.append((d, legs))
        return daily

    def run(daily, N, part, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        cur = None
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            charging = (idx % N == 0)
            if charging:
                cur = legs
            if cur is None:
                continue
            pnl, cost, notl = 0.0, 0.0, 0.0
            for lg in cur:
                pnl += (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                notl += lg["n1"]
                if charging:
                    cost += lg["n1"] * 2 * (FEE + slip) / 10000.0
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
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "notl": sum(x[2] for x in recs) / len(recs), "n": len(v)}

    D6 = prep(6)
    print("  ⭐ 有效日 **%d**（%s → %s）· TOPN=6" % (len(D6), D6[0][0], D6[-1][0]))
    print()
    print("  ── ⭐ **TOPN=6 · 扫 N**（⚠ 滑点 2bps · 全样本）──")
    print("  %-5s %11s %11s %8s %7s %12s"
          % ("N", "账户年化", "**账户回撤**", "IR", "t", "期末净值"))
    print("  " + "─" * 62)
    res = {}
    for N in (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 60):
        recs, mdd = run(D6, N, "all")
        r = st(recs, mdd)
        if r is None:
            continue
        res[N] = r
        ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
        print("  %-5d %+10.2f%% %10.2f%% %+7.2f %+6.2f %12.0f %s"
              % (N, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"], r["nav"],
                 "⭐" if ok else ""))
    print()
    print("  ── ⭐⭐ **两段一致性（⚠ 对回撤 ≤6% 的 N）** ──")
    print("  %-5s %22s %22s %9s" % ("N", "训练 年化/回撤", "留出 年化/回撤", "两段正?"))
    print("  " + "─" * 66)
    good = []
    for N in sorted(res):
        if res[N]["mdd"] > 0.06:
            continue
        a_, ma = run(D6, N, "tr")
        b_, mb = run(D6, N, "ho")
        ra, rb = st(a_, ma), st(b_, mb)
        if ra is None or rb is None:
            continue
        both = ra["ann"] > 0 and rb["ann"] > 0
        if both:
            good.append((N, res[N], ra, rb))
        print("  %-5d %+9.2f%% / %5.2f%%     %+9.2f%% / %5.2f%%    %9s"
              % (N, ra["ann"] * 100, ra["mdd"] * 100, rb["ann"] * 100, rb["mdd"] * 100,
                 "⭐" if both else "⛔"))
    print()
    print("  ── ⭐ **对甜点扫 TOPN**（⚠ 取上面 IR 最高的 N）──")
    if res:
        Nbest = max((N for N in res if res[N]["mdd"] <= 0.06), key=lambda N: res[N]["ir"],
                    default=None)
        if Nbest:
            print("     ⭐ 甜点 N = **%d**（⚠ IR %+.2f · 年化 %+.2f%% · 回撤 %.2f%%）"
                  % (Nbest, res[Nbest]["ir"], res[Nbest]["ann"] * 100, res[Nbest]["mdd"] * 100))
            print()
            print("  %-6s %11s %11s %8s %8s" % ("TOPN", "账户年化", "**账户回撤**", "IR", "平均名义"))
            print("  " + "─" * 50)
            for topn in (4, 6, 8, 10, 12):
                Dx = prep(topn)
                recs, mdd = run(Dx, Nbest, "all")
                r = st(recs, mdd)
                if r is None:
                    continue
                ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
                print("  %-6d %+10.2f%% %10.2f%% %+7.2f %8.0f %s"
                      % (topn, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["notl"],
                         "⭐" if ok else ""))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6% 且 两段都为正）──")
    hit = [x for x in good if x[1]["ann"] > 0.06]
    if hit:
        for N, r, ra, rb in hit:
            print("     ⭐ **N=%d**：年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f · t %+.2f"
                  % (N, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"]))
            print("        训练 %+.2f%% · 留出 %+.2f%%" % (ra["ann"] * 100, rb["ann"] * 100))
    else:
        print("     ⛔ **无 N 同时满足**")
        if good:
            b2 = max(good, key=lambda x: x[1]["ann"])
            print("     WARN 回撤<=6pct 里年化最高: N=%d => %+.2f pct (回撤 %.2f pct IR %+.2f)"
                  % (b2[0], b2[1]["ann"] * 100, b2[1]["mdd"] * 100, b2[1]["ir"]))
            print("        ⭐ 训练 %+.2f%% · 留出 %+.2f%%（⚠ 两段都为正）"
                  % (b2[2]["ann"] * 100, b2[3]["ann"] * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ N 日里信号不变（⚠ 会偏离信号 ⇒ ⚠ 权衡）")
    print("     ② ⚠ 成本只在**换仓日**收（⭐ 真实）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
