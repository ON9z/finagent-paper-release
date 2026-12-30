# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 直击最后一项：小名义池 × 多腿 × N=2（⚠ 目标年化>6%）。

## 为什么（⚠ 由 N=2 突破推出）
⭐ N=2 已使 ⭐ **年化 +3.61% · 回撤 5.59% · IR 1.41**（⚠ 回撤与 IR 都达标）✓
⛔ **只剩年化（门槛 6%，差 1.66 倍）** ✓
⇒ ⭐⭐ **而放大年化的唯一路径是【放大名义】**（⚠ 边 × 名义）✓
⇒ ⭐ **而放大名义的约束是**：⭐ **一手名义小的品种 ⇒ 可容更多腿** ✓
⇒ ⭐ **所以本器 = 【小名义池】×【多腿】×【N=2】** ✓

## ⚠ 设计（⚠ 全报，⛔ 不挑）
⭐ **一手名义上限 C ∈ {6万, 10万, 15万, 20万, 30万, 无}**
⭐ **TOPN ∈ {6, 8, 10, 15, 20, 25}**（⇒ 腿数 12~50）
⭐ **N = 2**（⚠ 已证有机制）
⭐ **成本只在换仓日收**（⚠ 真实）✓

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
N_HOLD = 2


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
    print("⭐⭐⭐⭐⭐ 小名义池 × 多腿 × N=2（⚠ 直击「年化差 1.66 倍」）")
    print("═" * 108)
    print("  ⭐ N=2 已达：年化 +3.61%% · 回撤 5.59%% · IR 1.41（⚠ 回撤与 IR 达标，⛔ 只剩年化）")

    def prep(cap_n1, topn):
        daily = []
        for d in days:
            t = {}
            for s, arr in S.items():
                i = IDX[s].get(d)
                spy = spec.get(s)
                if i is None or not spy or not spy.get("mult"):
                    continue
                if cap_n1 is not None and arr[i][4] * spy["mult"] > cap_n1:
                    continue
                v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
                if len(v) >= 200:
                    t[s] = v[len(v) // 2]
            if len(t) < max(20, 2 * topn):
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

    def run(daily, part, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        cur = None
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            charging = (idx % N_HOLD == 0)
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
        return {"ann": ann, "mdd": mdd, "nav": recs[-1][3],
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "notl": sum(x[2] for x in recs) / len(recs), "n": len(v)}

    print()
    print("  ── ⭐ **扫 一手名义上限 × TOPN**（⚠ N=2 · 滑点 2bps · 全样本）──")
    print("  %-9s %-6s %8s %11s %11s %8s %7s %11s %12s"
          % ("一手上限", "TOPN", "腿数", "账户年化", "**账户回撤**", "IR", "t", "平均名义", "期末净值"))
    print("  " + "─" * 100)
    hits = []
    best = None
    for capn, clab in ((60_000, "6万"), (100_000, "10万"), (150_000, "15万"),
                       (200_000, "20万"), (300_000, "30万"), (None, "无")):
        for topn in (6, 8, 10, 15, 20, 25):
            Dx = prep(capn, topn)
            if len(Dx) < 200:
                continue
            recs, mdd = run(Dx, "all")
            r = st(recs, mdd)
            if r is None:
                continue
            ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
            if ok:
                hits.append((clab, topn, r, Dx))
            if best is None or r["ann"] > best[2]["ann"]:
                best = (clab, topn, r, Dx)
            print("  %-9s %-6d %8d %+10.2f%% %10.2f%% %+7.2f %+6.2f %11.0f %12.0f %s"
                  % (clab, topn, 2 * topn, r["ann"] * 100, r["mdd"] * 100, r["ir"],
                     r["t"], r["notl"], r["nav"], "⭐" if ok else ""))
        print()
    print("  ── ⭐⭐ **两段一致性（⚠ 对回撤 ≤6% 的配置）** ──")
    passed = []
    for clab, topn, r, Dx in set((c, t, x, d) for c, t, x, d in
                                 [(a, b, c2, d2) for a, b, c2, d2 in
                                  [(x[0], x[1], x[2], x[3]) for x in hits]]):
        a_, ma = run(Dx, "tr")
        b_, mb = run(Dx, "ho")
        ra, rb = st(a_, ma), st(b_, mb)
        if ra is None or rb is None:
            continue
        both = ra["ann"] > 0 and rb["ann"] > 0
        if both:
            passed.append((clab, topn, r, ra, rb))
        print("  %-9s TOPN=%-4d 训练 %+8.2f%% / 留出 %+8.2f%% ⇒ %s"
              % (clab, topn, ra["ann"] * 100, rb["ann"] * 100, "⭐ 两段正" if both else "⛔"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6% 且 两段都为正）──")
    win = [x for x in passed if x[2]["ann"] > 0.06]
    if win:
        for clab, topn, r, ra, rb in win:
            print("     ⭐⭐ **一手上限 %s · TOPN=%d**：年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f · t %+.2f"
                  % (clab, topn, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"]))
            print("        训练 %+.2f%% · 留出 %+.2f%% · 平均名义 %.0f（%.1f%% NAV）"
                  % (ra["ann"] * 100, rb["ann"] * 100, r["notl"], 100.0 * r["notl"] / CAP))
    else:
        print("     ⛔ **无配置同时满足**")
        if best:
            clab, topn, r, Dx = best
            print("     ⚠ **年化最高**：一手上限 %s · TOPN=%d ⇒ **%+.2f%%**（⚠ 回撤 %.2f%% · IR %+.2f）"
                  % (clab, topn, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
            print("        ⚠ 即：⭐ **小名义池 + 多腿【未】把年化推到 6%%** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **小名义池会缩小品种数** ⇒ ⚠ 已报腿数（⚠ 需 ≥2×TOPN）")
    print("     ② ⚠ N 固定为 2（⚠ 已证有机制；⚠ N>6 不单调）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
