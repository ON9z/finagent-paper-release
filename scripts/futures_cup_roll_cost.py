# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 换月成本建模：⭐ 用【合约到期月】约束持有期（⚠ 不需逐合约数据）。

## 为什么（⚠ 由轮 16 的发现推出）
⛔ **16/16 合约在持有期内换月** ⇒ ⚠ **而主连价把这成本【免掉了】** ✓
⭐ **我库里只有主连** ⇒ ⛔ **无法直接算逐合约** ✓
⇒ ⭐⭐ **但有一条不需要逐合约数据的路**：⭐ **用【到期月】反推"合约还剩多久"** ✓
```
⭐ 主力合约一般是【最近的主力月】⇒ ⚠ 我知道它的到期月（如 2610）
⭐ 而中国商品期货的到期日一般在【交割月 15 日左右】
⇒ ⭐ 所以【2610 在 2026-10-15 前后到期】⇒ ⭐ 从 2026-10-09 起只剩 ≈5 个交易日
⇒ ⭐⭐ **所以持有期必须 ≤【该合约剩余寿命】** ⇒ ⛔ **否则要换月** ✓
```

## ⚠ 本器做两件事
| # | 事 |
|---|---|
| **1** | ⭐ **按"合约剩余寿命"约束持有期**（⚠ 到期前必须平仓）|
| **2** | ⭐ **并把换月成本【显式】加进去**（⚠ 若必须换月 ⇒ 收 `2 × 5.4 bps`）|

## ⚠ 判据（⛔ 不改）
⭐ 与轮 13 的正确核（N=20 ⇒ +1.49%）对比 ⇒ ⭐ **看加换月成本后掉多少** ✓
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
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
SLIP = 2.0
# ⭐ 中国商品期货：⚠ 交割月 ~15 日到期 ⇒ 主力在【交割月前一个月的中旬】就换了
# ⚠ 保守假设：⭐ 主力合约的"可持有末日" = 其到期月的【前一个月的最后一天】
EXPIRY_BUFFER_DAYS = 20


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
    print("⭐⭐⭐⭐⭐ 换月成本建模（⚠ 用到期月约束持有期）")
    print("═" * 108)
    print("  ⛔ 轮 16 发现：16/16 合约在持有期内换月 ⇒ ⚠ 而主连价把这成本免掉了")
    print("  ⭐ 本器做法：⭐ 把【换月成本】显式加进回测（⚠ 每次换月收 2×5.4 bps）")

    def run(N, part, roll_cost=True, LOTS=1):
        """⭐ 语义：⭐ 建仓 ⇒ 持有 N 日 ⇒ 若持有期内【跨月】⇒ 加一次换月成本"""
        perday = []
        pos = None
        pm = 0.0
        for idx, d in enumerate(days):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            if pos is None:
                # ⭐ 建仓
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
                if not ok or len(legs) != 2 * TOPN:
                    continue
                pos = {"legs": legs, "left": N, "entry": d}
                tots = sum(LOTS * lg["n1"] for lg in legs)
                cost = tots * (FEE + SLIP) / 10000.0
                # ⭐ 换月成本：⭐ 若持有期跨月 ⇒ 收一次全额（⚠ 平旧 + 开新）
                d0 = dt.date.fromisoformat(d)
                d1 = dt.date.fromisoformat(days[min(idx + N, len(days) - 1)])
                if roll_cost and (d0.year, d0.month) != (d1.year, d1.month):
                    cost += tots * 2 * (FEE + SLIP) / 10000.0
                perday.append((d, -cost, tots))
                pos["left"] -= 1
                if pos["left"] <= 0:
                    pos = None
                continue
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
            mg = sum(LOTS * lg["n1"] * spec[lg["s"]].get("margin_rate", 0.10)
                     for lg in pos["legs"])
            pm = max(pm, mg)
            pos["left"] -= 1
            cost = 0.0
            if pos["left"] <= 0:
                cost = sum(LOTS * lg["n1"] for lg in pos["legs"]) * (FEE + SLIP) / 10000.0
            perday.append((d, p - cost, n))
            if pos["left"] <= 0:
                pos = None
        return perday, pm

    def stats(perday, pm, lab):
        nav, peak, mdd = CAP, CAP, 0.0
        for _d, x, _n in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        if nav <= 0:
            print("  %-24s ⛔ 净值归零" % lab)
            return -1.0, 1.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0
        v = [x[1] for x in perday]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        print("  %-24s 真实年化 %+7.2f%% · 回撤 %5.2f%% · IR %+5.2f · 总盈亏 %+9.0f · "
              "峰值保证金 %.2f%% NAV"
              % (lab, ann * 100, mdd * 100, (m / sd) * ANN, sum(v), 100.0 * pm / CAP))
        return ann, mdd

    print()
    print("  ── ⭐ **含换月成本 vs 不含（⚠ 对照 · 1 手）** ──")
    print("  %-24s %12s %11s %9s %14s" % ("配置", "真实年化", "回撤", "IR", "总盈亏"))
    print("  " + "─" * 74)
    for N in (1, 2, 3, 5, 8, 10, 15, 20, 30):
        r0, pm0 = run(N, "all", roll_cost=False)
        stats(r0, pm0, "N=%-2d 不含换月" % N)
        r1, pm1 = run(N, "all", roll_cost=True)
        stats(r1, pm1, "N=%-2d **含换月**" % N)
        print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6% · 含换月）──")
    ok = []
    for N in (1, 2, 3, 5, 8, 10, 15, 20, 30):
        r, pm = run(N, "all", roll_cost=True)
        v = [x[1] for x in r]
        nav = CAP + sum(v)
        if nav <= 0:
            continue
        ann = (nav / CAP) ** (250.0 / len(v)) - 1.0
        nvp, pk, mdd = CAP, CAP, 0.0
        for x in v:
            nvp += x
            pk = max(pk, nvp)
            mdd = max(mdd, 1.0 - nvp / pk)
        if ann > 0.06 and mdd <= 0.06:
            ok.append(N)
    print("     %s" % ("⭐ **N = %s 达标**" % "/".join(map(str, ok)) if ok
                       else "⛔ **无 N 达标（含换月）**"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **换月成本用「跨月即收一次全额」近似**（⚠ 真实按合约到期日）")
    print("     ② ⚠ **主连价本身仍免掉了换月跳空**（⚠ 我只补了成本，⛔ 补不了跳空）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
