# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 按阈值【剔类】高名义品种（⚠ 逐年阈值 · 无前视）。

## 为什么（⚠ 由上一轮推出）
⭐ 上一轮：⭐ **"排除前 k 个"能让回撤进 6%（5.71%），⚠ 但年化只 +0.64%** ✓
⚠ **而"排除前 k 个"与"按阈值剔类"【不同】**：
| | 规则 |
|---|---|
| ⚠ 排除前 k 个 | ⚠ 按【今天的】一手名义排序 ⇒ ⚠ **今天的清单对 2016 年不对** |
| ⭐ **按阈值剔类** | ⭐ **剔除 `一手名义 ÷ NAV > 阈值` 的所有品种**（⚠ 逐年算阈值）✓

## ⚠ 设计（⚠ 无前视）
⭐ **每年用【该年之前】的价格算 `一手名义`** ⇒ ⭐ **得到该年的剔除集** ✓
⚠ 阈值 ∈ {3%, 5%, 8%, 10%, 15%, 20%}（⚠ 全报）✓

## ⚠ 判据（⛔ 不改）
⭐ **账户年化 > 6%** 且 **账户回撤 ≤ 6%** ✓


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
    print("⭐⭐⭐⭐⭐ 按阈值【剔类】高名义品种（⚠ 逐年阈值 · 无前视）")
    print("═" * 106)
    print("  ⚠ 与「排除前 k 个」不同：⭐ 阈值版【每年重算】⇒ ⚠ 2016 年不会用到 2026 年的清单")

    # ⭐ 逐年算一手名义（⚠ 用该年【之前】的价格 ⇒ 无前视）
    years = sorted({d[:4] for d in days})
    n1_by_year: dict[str, dict[str, float]] = {}
    for i, y in enumerate(years):
        base = {}
        for s, arr in S.items():
            # ⚠ 该年 1 月 1 日之前的最后一个价
            prev = [x for x in arr if x[0] < y + "-01-01"]
            if not prev:
                continue
            sp = spec.get(s)
            if not sp or not sp.get("mult"):
                continue
            base[s] = prev[-1][4] * sp["mult"]
        n1_by_year[y] = base
    print()
    print("  ── ⭐ **逐年一手名义 >10%% NAV 的品种数** ──")
    for y in years:
        b = n1_by_year.get(y, {})
        big = [s for s, v in b.items() if v / CAP > 0.10]
        print("     %s ⇒ 品种池 %2d 个 · >10%% NAV 的 **%2d** 个：%s"
              % (y, len(b), len(big), " ".join(sorted(big)[:10])))
    print()

    def run(ratio, topn=8, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        for d in days:
            y = d[:4]
            b = n1_by_year.get(y, {})
            excl = {s for s, v in b.items() if v / CAP > ratio}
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
            net = pnl - cost
            prev_nav = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / prev_nav if prev_nav > 0 else 0.0,
                         sum(lg["n1"] for lg in legs), nav))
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

    print("  ── ⭐ **按阈值剔类 + 扫 TOPN**（⚠ 滑点 2bps）──")
    print("  %-8s %-6s %11s %11s %9s %9s %12s %12s"
          % ("阈值", "TOPN", "账户年化", "**账户回撤**", "IR", "日胜率", "平均名义", "期末净值"))
    print("  " + "─" * 88)
    best = None
    for ratio in (0.03, 0.05, 0.08, 0.10, 0.15, 0.20, 1.01):
        for topn in (4, 6, 8, 12):
            recs, mdd = run(ratio, topn)
            if len(recs) < 100:
                continue
            r = st(recs, mdd)
            ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
            if ok and (best is None or r["ir"] > best[3]["ir"]):
                best = (ratio, topn, r, r, recs, mdd)
            if topn in (6, 8) or ok:
                print("  %-8s %-6d %+10.2f%% %10.2f%% %+8.2f %8.1f%% %12.0f %12.0f %s"
                      % ("%.0f%%" % (ratio * 100) if ratio <= 1 else "无剔类", topn,
                         r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100,
                         r["notl"], r["nav"], "⭐" if ok else ""))
        print()
    print("  ── ⭐⭐⭐ 判据（⚠ 账户级：年化>6% 且 回撤≤6%）──")
    if best:
        ratio, topn, _x, r, recs, mdd = best
        print("     ⭐ **阈值 %.0f%% · TOPN=%d**：账户年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f"
              % (ratio * 100, topn, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
        print("        ⭐ 期末净值 **%.0f 元**（⚠ 初值 %.0f）" % (r["nav"], CAP))
    else:
        print("     ⛔ **无阈值×TOPN 组合同时满足**")
        print("     ⚠ 即：⭐ **「按阈值剔类」也救不了年化** ⇒ ⭐ 结论收敛")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 阈值按**逐年年初价**算一手名义（⭐ 无前视 ✓）")
    print("     ② ⚠ 剔除集**年内不变**（⚠ 不是逐日）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
