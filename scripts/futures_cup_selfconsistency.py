# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 决定性自洽检验：信号测量 vs 回测核必须对得上。

## 为什么（⚠ 这正是我轮 5–11 出错的地方）
⭐ 我用"三种算法互证"测出边际 = **+0.0972% / 日** ✓
⇒ ⭐⭐ **那么一个【正确的、日度调仓的】回测核必须复现它**（⚠ 毛收益）✓
⛔ **若不复现 ⇒ 两者之一错** ⇒ ⭐ **本器就查这个** ✓

## ⚠ 三个方案（⚠ 全报）
| # | 方案 | 语义 |
|---|---|---|
| **1** | ⭐ **日度调仓**（⚠ 每天换腿 · 腿的收益 = 次日段收益） | ⚠ 毛收益应 = +0.0972%/日 |
| **2** | ⭐ **持有 6 日**（⚠ 腿固定 · 每日取当日段收益） | ⭐ 真实语义 |
| **3** | ⚠ 持有 6 日 · 但**只在换仓日计收益**（⚠ 我此前的错法） | ⛔ 对照 |

## ⚠ 正确性锚点
⭐ 方案 1 的 ⭐ **毛**（⛔ 不含成本）日均收益 ⭐ **必须 ≈ +0.0972% × 名义/NAV** ✓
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
EDGE = 0.000972          # ⭐ 三种算法互证的边际（+0.0972%/日）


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
    print("⭐⭐⭐⭐⭐ 自洽检验：信号测量 vs 回测核")
    print("═" * 104)
    print("  ⭐ 锚点：⭐ **正确的日度核，其毛日均收益必须 ≈ %.4f%% × (名义/NAV)**" % (EDGE * 100))

    # ⭐ 逐日备好：⭐ 每日选腿（⚠ symbol/side/n1/r），r = 当日的"21:00→15:00 段收益"
    def r_of(s, d):
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i + 1 >= len(arr):
            return None
        _dd, op, _h, _l, cl, _v = arr[i]
        _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
        if not op or op <= 0 or not op1:
            return None
        return cl1 / op1 - 1.0

    daily = []
    hist = []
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
                legs.append({"s": s, "side": side, "n1": n1[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
            hist.append(d)
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), hist[0], hist[-1]))

    # ⭐ 逐日毛日均（⚠ 用【当日腿 × 当日段收益】= 纯横截面）
    gross, notl = [], []
    for d, legs in daily:
        g = 0.0
        n = 0.0
        for lg in legs:
            r = r_of(lg["s"], d)
            if r is None:
                continue
            g += (1 if lg["side"] == "long" else -1) * lg["n1"] * r
            n += lg["n1"]
        gross.append(g)
        notl.append(n)
    avg_n = sum(notl) / len(notl)
    print()
    print("  ── ⭐ **方案 1：纯横截面（每日用当日腿 × 当日段收益）** ──")
    print("     ⭐ 毛日均 **%+.0f 元**（⚠ 名义 %.0f）⇒ ⭐ **%+.4f%% / 日**"
          % (sum(gross) / len(gross), avg_n, 100.0 * (sum(gross) / len(gross)) / avg_n))
    print("     ⭐ **对照锚点**：+%.4f%% / 日（⚠ 三种算法互证）⇒ %s"
          % (EDGE * 100,
             "⭐ **一致 ⇒ 测量与核自洽**" if abs((sum(gross) / len(gross)) / avg_n - EDGE)
             / EDGE < 0.15 else "⛔ **不一致 ⇒ 两者之一错**"))

    print()
    print("  ── ⭐ **方案 2：持有 6 日（腿固定 · 每日取当日段收益）** ──")
    print("  %-10s %12s %11s %9s %14s" % ("手数", "真实年化", "真实回撤", "IR", "毛日均(元)"))
    print("  " + "─" * 62)
    for LOTS in (1, 2, 3):
        perday = []
        cur = None
        for idx, (d, legs) in enumerate(daily):
            ch = (idx % N_HOLD == 0)
            if ch:
                cur = legs
            if cur is None:
                continue
            g = 0.0
            for lg in cur:
                r = r_of(lg["s"], d)
                if r is None:
                    continue
                g += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * r
            c = 0.0
            if ch:
                for lg in cur:
                    c += LOTS * lg["n1"] * 2 * (FEE + 2.0) / 10000.0
            perday.append(g - c)
        nav, peak, mdd = CAP, CAP, 0.0
        for x in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        m = sum(perday) / len(perday)
        sd = math.sqrt(sum((x - m) ** 2 for x in perday) / (len(perday) - 1))
        print("  %-10d %+11.2f%% %10.2f%% %+8.2f %14.0f"
              % (LOTS, ann * 100, mdd * 100, (m / sd) * ANN, m))

    print()
    print("  ── ⚠ **方案 3（对照 · 我此前的错法）：只在换仓日计收益** ──")
    for LOTS in (2,):
        perday = []
        cur = None
        for idx, (d, legs) in enumerate(daily):
            ch = (idx % N_HOLD == 0)
            if ch:
                cur = legs
            if cur is None:
                continue
            g, c = 0.0, 0.0
            if ch:
                for lg in cur:
                    r = r_of(lg["s"], d)
                    if r is None:
                        continue
                    g += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * r
                    c += LOTS * lg["n1"] * 2 * (FEE + 2.0) / 10000.0
            perday.append(g - c)
        nav, peak, mdd = CAP, CAP, 0.0
        for x in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        m = sum(perday) / len(perday)
        sd = math.sqrt(sum((x - m) ** 2 for x in perday) / (len(perday) - 1))
        print("  %-10d %+11.2f%% %10.2f%% %+8.2f %14.0f"
              % (LOTS, ann * 100, mdd * 100, (m / sd) * ANN, m))
        print("     ⚠ 这只在 1/6 的日子计收益 ⇒ ⛔ **与真实持有不符** ⇒ ⭐ 它给的是"
              "**「6 倍的 1 日」×1/6 的暴露**的混合量")

    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⭐ 方案 1 与锚点是否一致 ⇒ 决定【测量可信还是核可信】")
    print("     ⭐ 方案 2 是【唯一语义正确的可交易实现】")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 锚点 +0.0972%% 是**等权横截面均值差**（⚠ 与元金额口径略异）")
    print("     ② ⚠ `margin_rate` 用当前值")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
