# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 排除高名义品种后：扫 TOPN（⚠ 找"年化>6% 且 回撤≤6%"）。

## 为什么（⚠ 由上一轮推出）
⭐ 上一轮实测：⭐ **"排除"有效而"设上限"无效** ✓
| 排除前 k 个高名义 | 账户年化 | 账户回撤 |
|---|---|---|
| 0（无） | −1.16% | 26.08% |
| 5 | +0.55% | **6.11%** |
| ⭐ 8 | **+0.62%** | ⭐ **5.76%** |
⇒ ⭐ **回撤第一次进了 6% 以内**，⚠ 但年化只 +0.62% ✓
⇒ ⭐ **本器扫 TOPN 找有没有更好的** ✓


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
    n1map = {}
    for s in S:
        sp = spec.get(s)
        if sp and sp.get("mult"):
            n1map[s] = S[s][-1][4] * sp["mult"]
    byN = sorted(n1map, key=lambda k: -n1map[k])

    def run(excl, topn, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        for d in days:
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
            sig, nxt = {}, {}
            for s in UNIV:
                arr = S[s]
                i = IDX[s].get(d)
                if i is None or i < 61 or i + 1 >= len(arr):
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
            if len(sig) < 2 * topn:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            zz = {s: (sig[s] - mu) / sd for s in sig}
            order = sorted(zz, key=lambda s: -zz[s])
            legs, ok = [], True
            for side, names in (("long", order[:topn]), ("short", order[-topn:])):
                for s in names:
                    sp = spec.get(s)
                    if not sp or not sp.get("mult"):
                        ok = False
                        break
                    legs.append({"side": side, "n1": S[s][IDX[s][d]][4] * sp["mult"],
                                 "r": nxt[s]})
                if not ok:
                    break
            if not ok or len(legs) != 2 * topn:
                continue
            pnl = sum((1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"] for lg in legs)
            cost = sum(lg["n1"] * 2 * (FEE + slip) / 10000.0 for lg in legs)
            notl = sum(lg["n1"] for lg in legs)
            net = pnl - cost
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / (nav - net) if nav - net > 0 else 0.0, notl, nav))
        return recs, mdd

    def st(recs, mdd):
        v = [x[1] for x in recs]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        ann = (recs[-1][3] / CAP) ** (250.0 / len(v)) - 1.0 if recs[-1][3] > 0 else -1.0
        nav2, p2, m2 = 1.0, 1.0, 0.0
        for x in v:
            nav2 *= (1 + x)
            p2 = max(p2, nav2)
            m2 = max(m2, 1 - nav2 / p2)
        return {"ann": ann, "sd": sd * ANN, "mdd": mdd, "nav": recs[-1][3],
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v),
                "notl": sum(x[2] for x in recs) / len(recs)}

    print("⭐⭐⭐⭐⭐ 排除高名义品种后扫 TOPN")
    print("═" * 104)
    print("  ⭐ 一手名义最大的 8 个（⚠ 待排除）：%s" % " ".join(byN[:8]))
    print()
    print("  ── ⭐ **排除前 8 + 扫 TOPN**（⚠ 滑点 2bps）──")
    print("  %-7s %11s %11s %9s %9s %12s %12s"
          % ("TOPN", "账户年化", "**账户回撤**", "IR", "日胜率", "平均名义", "期末净值"))
    print("  " + "─" * 78)
    EXCL = set(byN[:8])
    best = None
    for topn in (4, 6, 8, 10, 12, 16, 20):
        recs, mdd = run(EXCL, topn)
        if len(recs) < 100:
            print("  %-7d ⛔ 样本不足" % topn)
            continue
        r = st(recs, mdd)
        ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
        print("  %-7d %+10.2f%% %10.2f%% %+8.2f %8.1f%% %12.0f %12.0f %s"
              % (topn, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100,
                 r["notl"], r["nav"], "⭐" if ok else ""))
        if ok and (best is None or r["ir"] > best[1]["ir"]):
            best = (topn, r, recs, mdd)
    print()
    print("  ── ⭐ **扫排除数（⚠ TOPN=8）** ──")
    print("  %-8s %11s %11s %9s %9s %12s" % ("排除数", "账户年化", "**账户回撤**", "IR",
                                            "日胜率", "期末净值"))
    print("  " + "─" * 64)
    for k in (0, 4, 6, 8, 10, 12, 14, 16):
        recs, mdd = run(set(byN[:k]), 8)
        if len(recs) < 100:
            continue
        r = st(recs, mdd)
        ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
        print("  %-8d %+10.2f%% %10.2f%% %+8.2f %8.1f%% %12.0f %s"
              % (k, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100, r["nav"],
                 "⭐" if ok else ""))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 账户级：年化>6% 且 回撤≤6%）──")
    if best:
        topn, r, recs, mdd = best
        print("     ⭐ **TOPN=%d**：账户年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f"
              % (topn, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
        tr = [x for x in recs if x[0] <= "2023-12-31"]
        ho = [x for x in recs if x[0] > "2023-12-31"]
        if tr and ho:
            print("        ⚠ 训练段期末 %.0f · 留出段期末 %.0f"
                  % (tr[-1][3], ho[-1][3]))
    else:
        print("     ⛔ **无 TOPN 同时满足**")
        print("     ⚠ 即：⭐ **回撤可压进 6%（⚠ 排除高名义），⛔ 但年化提不到 6%** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **排除清单用【最新价】算一手名义**（⚠ 有轻微前视；⚠ 但品种剔除是静态的）")
    print("     ② ⚠ 组合日收益按**实际一手名义**算（⭐ 真实）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
