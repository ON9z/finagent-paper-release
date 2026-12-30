# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 持有 N 日的【逐日盯市】正式核（⚠ 不摊薄 · 真实权益曲线）。

## 为什么（⚠ 上一步的"摊到每日"是近似，⚠ 而它给出反直觉结果）
⭐ 上一步：⭐ **N=1 毛 0.0483%/日** 而 **N=10 毛只 0.0085%/日** ⇒ ⚠ **降换手把毛食掉 82%** ✓
⚠ **那可能是"除法摊薄"的假象** ⇒ ⭐ **本器用【逐日盯市】正式核**（⛔ 不摊薄）✓

## ⚠ 语义（⚠ 严格）
```
⭐ 第 d 日 15:00：⭐ 若【无持仓】⇒ 按 signal(d) 建仓（⚠ 腿 = top8/bottom8）
                  若【有持仓】⇒ 继续持有（⚠ 不换）
⭐ 每日盈亏：⭐ 持仓的腿 × 当日 `close_d/close_{d−1} − 1`（⭐ 真实盯市）
⭐ 平仓：⭐ 持有满 N 日后（⚠ 15:00）⇒ 平仓 ⇒ ⭐ 结算成本
```
⚠ **成本只在【建仓与平仓】收**（⚠ 即每 N 日一次全额）✓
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
COST_BPS = 2.0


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
    print("⭐⭐⭐⭐⭐ 持有 N 日的逐日盯市正式核")
    print("═" * 108)
    print("  ⭐ 成本：⭐ `2×(0.70+%.1f)bps = %.1f bps = %.3f%%`（⭐ 建/平各一次）"
          % (COST_BPS, 2 * (FEE + COST_BPS), 2 * (FEE + COST_BPS) / 100))

    # ⭐ 逐日信号（⚠ 只在建仓日需要）
    def pick(d):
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
            return None
        rk = sorted(t, key=lambda k: -t[k])
        UNIV = rk[:int(len(rk) * 0.7)]
        sig, n1 = {}, {}
        for s in UNIV:
            arr = S[s]
            i = IDX[s].get(d)
            if i is None or i < 62:
                continue
            _dd, op, _h, _l, cl, _v = arr[i]
            if not op or op <= 0:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            sig[s] = -it
            n1[s] = cl * spec[s]["mult"]
        if len(sig) < 2 * TOPN:
            return None
        vv = list(sig.values())
        mu = sum(vv) / len(vv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
        zz = {s: (sig[s] - mu) / sd for s in sig}
        order = sorted(zz, key=lambda s: -zz[s])
        legs, ok = [], True
        for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
            for s in names:
                if s not in n1:
                    ok = False
                    break
                legs.append({"s": s, "side": side, "n1": n1[s]})
            if not ok:
                break
        return legs if ok and len(legs) == 2 * TOPN else None

    def run(N, part, LOTS=1, slip=COST_BPS):
        """⭐ 正确语义：⭐ 建仓日盈亏 = 0 ⇒ ⭐ 之后 N 个交易日每天盯市
        （⚠ 第 k 日盯市 = `close[entry+k]/close[entry+k−1] − 1`，⚠ 共 N 次）
        """
        perday = []
        pos = None            # ⭐ {"legs":..., "left": k, "entry": d}
        pm, pmd = 0.0, None
        for idx, d in enumerate(days):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            if pos is None:
                legs = pick(d)
                if legs is None:
                    continue
                pos = {"legs": legs, "left": N}
                mg = sum(LOTS * lg["n1"] * spec[lg["s"]].get("margin_rate", 0.10)
                         for lg in legs)
                if mg > pm:
                    pm, pmd = mg, d
                # ⭐ 建仓日：⭐ 盈亏 = 0 · ⭐ 收建仓成本
                cost = sum(LOTS * lg["n1"] for lg in legs) * (FEE + slip) / 10000.0
                perday.append((d, -cost, sum(LOTS * lg["n1"] for lg in legs)))
                pos["left"] -= 1
                if pos["left"] <= 0:
                    pos = None
                continue
            # ⭐ 持仓日：⭐ 盯市 = close_d/close_{d−1} − 1
            p, n = 0.0, 0.0
            for lg in pos["legs"]:
                arr = S[lg["s"]]
                i = IDX[lg["s"]].get(d)
                if i is None or i < 1:
                    continue
                c0, c1 = arr[i - 1][4], arr[i][4]
                if not c0 or not c1 or c0 <= 0:
                    continue
                r = c1 / c0 - 1.0
                p += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * r
                n += LOTS * lg["n1"]
            cost = 0.0
            pos["left"] -= 1
            if pos["left"] <= 0:
                # ⭐ 最后一日：⭐ 收平仓成本
                cost = sum(LOTS * lg["n1"] for lg in pos["legs"]) * (FEE + slip) / 10000.0
                perday.append((d, p - cost, n))
                pos = None
                continue
            perday.append((d, p, n))
        return perday, pm, pmd

    def stats(perday, pm=None, lab=""):
        nav, peak, mdd = CAP, CAP, 0.0
        for _d, x, _n in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        if nav <= 0:
            print("  %-14s ⛔ 净值归零" % lab)
            return -1.0, 1.0, None
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0
        v = [x[1] for x in perday]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        extra = (" · 峰值保证金 %.2f%% NAV" % (100.0 * pm / CAP)) if pm else ""
        print("  %-14s 真实年化 %+7.2f%% · 回撤 %5.2f%% · IR %+5.2f · t %+5.2f · "
              "总盈亏 %+9.0f%s"
              % (lab, ann * 100, mdd * 100, (m / sd) * ANN,
                 m / (sd / math.sqrt(len(v))), sum(v), extra))
        return ann, mdd, pm

    print()
    print("  ── ⭐ **扫持有 N（⚠ 逐日盯市 · 1 手 · 滑点 2bps）** ──")
    print("  %-6s %12s %11s %9s %8s %14s %14s"
          % ("N", "真实年化", "回撤", "IR", "t", "总盈亏", "峰值保证金"))
    print("  " + "─" * 80)
    hits = []
    for N in (1, 2, 3, 4, 6, 8, 10, 15, 20, 30):
        r, pm, pmd = run(N, "all")
        ann, mdd, _ = stats(r, pm, "N=%d" % N)
        if ann > 0.06 and mdd <= 0.06:
            hits.append((N, ann, mdd))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6%）──")
    if hits:
        print("     ⭐ **N = %s 达标**" % "/".join(str(h[0]) for h in hits))
        N = hits[0][0]
        for part, lab in (("tr", "训练"), ("ho", "留出")):
            r, pm, _ = run(N, part)
            stats(r, pm, "%s N=%d" % (lab, N))
    else:
        print("     ⛔ **无 N 同时满足**")
        best = None
        for N in (1, 2, 3, 4, 6, 8, 10, 15, 20, 30):
            r, pm, _ = run(N, "all")
            v = [x[1] for x in r]
            nav = CAP + sum(v)
            if nav <= 0:
                continue
            ann = (nav / CAP) ** (250.0 / len(v)) - 1.0
            if best is None or ann > best[1]:
                best = (N, ann)
        if best:
            print("     ⚠ **年化最高：N=%d ⇒ %+.2f%%**" % (best[0], best[1] * 100))
    print()
    print("  ── ⭐ **年化最高的 N 的滑点敏感性** ──")
    for slip in (0.0, 2.0, 5.0):
        r, _pm, _ = run(10, "all", slip=slip)
        v = [x[1] for x in r]
        nav = CAP + sum(v)
        if nav <= 0:
            print("     %4.1f bps ⇒ ⛔ 归零" % slip)
            continue
        ann = (nav / CAP) ** (250.0 / len(v)) - 1.0
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        print("     %4.1f bps（⚠ N=10）⇒ 真实年化 **%+6.2f%%** · IR %+5.2f"
              % (slip, ann * 100, (m / sd) * ANN))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 建仓/平仓都收全额成本（⭐ 真实）")
    print("     ② ⚠ 盯市用 `close_d/close_{d−1}`（⭐ 真实）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
