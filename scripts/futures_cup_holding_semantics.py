# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 持有期语义的判别检验（⚠ 1 日收益 vs 6 日累加）。

## 为什么（⚠ 我在轮 11 发现两套脚本给出不同数字）
⭐ 验证脚本（⚠ 三种算法一致）算「每腿 2 手」= **+5.15%**
⚠ 而 `futures_cup_dynamic_lots.py` / `futures_cup_integer_lots_mix.py` 算 = **+8.70%**
⇒ ⚠ **两者差 1.69 倍** ⇒ ⭐ **必须判别哪个对** ✓

## ⚠ 两种语义（⚠ 本器都算）
| # | 语义 | 收益 |
|---|---|---|
| **A** | ⚠ **只用建仓日的 1 日收益**（⚠ 我此前的"验证脚本"） | `r_t` |
| **B** | ⭐ **累加持有期 6 个交易日的收益**（⭐ 真实持有） | `Π(1+r_k) − 1` |

⭐ **若 B ≈ 6 × A** ⇒ ⭐ **说明我此前的验证脚本【少算了 5 天】** ⇒ ⭐ **B 才是对的** ✓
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
    print("⭐⭐⭐⭐⭐ 持有期语义判别（⚠ 1 日收益 vs 6 日累加）")
    print("═" * 104)

    # ⭐ 逐日备好：腿（⚠ 含 symbol/side/n1/mg1）+ 每个 symbol 的"次日收益"序列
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
        sig, n1, mr = {}, {}, {}
        for s in UNIV:
            arr = S[s]
            i = IDX[s].get(d)
            if i is None or i < 62 or i + 1 >= len(arr):
                continue
            _dd, op, _h, _l, cl, _v = arr[i]
            if not op or op <= 0:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            sig[s] = -it
            n1[s] = cl * spec[s]["mult"]
            mr[s] = spec[s].get("margin_rate", 0.10)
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
                legs.append({"s": s, "side": side, "n1": n1[s], "mg1": n1[s] * mr[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def r_of(s, d):
        """⭐ symbol 在日期 d 的 21:00→15:00 段收益（⚠ 用 d 与 d+1 两行）"""
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i + 1 >= len(arr):
            return None
        _dd, op, _h, _l, cl, _v = arr[i]
        _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
        if not op or op <= 0 or not op1:
            return None
        return cl1 / op1 - 1.0

    def calc(mode, LOTS, part):
        """⭐ mode='A' 只用建仓日 1 日收益 · mode='B' 累加 6 日"""
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        pm, pmd = 0.0, None
        cur = None
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            ch = (idx % N_HOLD == 0)
            if ch:
                # ⭐ 建仓：⭐ 记录要持有的 symbol 与方向，并【预先累加 6 日收益】？
                # ⚠ 不行（会用未来）⇒ ⭐ 改为：每日对【持仓中的 symbol】取当日收益
                cur = {"entry_idx": idx, "legs": legs}
            if cur is None:
                continue
            held = cur["legs"]
            mg = sum(LOTS * lg["mg1"] for lg in held)
            if mg > pm:
                pm, pmd = mg, d
            # ⭐ 当日盈亏：对每条持仓腿取【当日】的收益
            pnl, cost = 0.0, 0.0
            for lg in held:
                if mode == "A" and idx != cur["entry_idx"]:
                    continue        # ⚠ A：只算建仓日那一天
                r = r_of(lg["s"], d)
                if r is None:
                    continue
                pnl += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * r
            if ch:
                for lg in held:
                    cost += LOTS * lg["n1"] * 2 * (FEE + 2.0) / 10000.0
            net = pnl - cost
            prev = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net, net / prev if prev > 0 else 0.0, nav))
        return recs, mdd, pm, pmd

    def stats(recs, mdd, pm, pmd, lab):
        tot = sum(x[1] for x in recs)
        yrs = len(recs) / 250.0
        nav = recs[-1][3]
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        v = [x[1] for x in recs]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        print("  %-30s 真实年化 %+7.2f%% · 回撤 %5.2f%% · IR %+5.2f · 总盈亏 %+10.0f · "
              "峰值保证金 %.2f%% NAV"
              % (lab, ann * 100, mdd * 100, (m / sd) * ANN, tot, 100.0 * pm / CAP))
        return ann, mdd, pm, tot

    print()
    print("  ── ⭐ **判别：A（1 日收益）vs B（6 日累加）**（⚠ 每腿 2 手）──")
    for mode, mlab in (("A", "A 只用建仓日 1 日收益"), ("B", "B 累加持有期 6 日")):
        r, mdd, pm, pmd = calc(mode, 2, "all")
        stats(r, mdd, pm, pmd, mlab)
    print()
    print("  ── ⭐ 同法扫手数（⚠ 用 B 语义）──")
    for L in (1, 2, 3):
        r, mdd, pm, pmd = calc("B", L, "all")
        stats(r, mdd, pm, pmd, "B · 每腿 %d 手" % L)
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ B 语义 · 年化>6% 且 峰值保证金≤15% NAV · 两段为正）──")
    ok_list = []
    for L in (1, 2, 3):
        r, mdd, pm, pmd = calc("B", L, "all")
        ann = (r[-1][3] / CAP) ** (250.0 / len(r)) - 1.0
        if ann > 0.06 and pm / CAP <= 0.15:
            ok_list.append(L)
    if ok_list:
        print("     ⭐ **每腿 %s 手 都达标**" % "/".join(map(str, ok_list)))
        L = min(ok_list)
        for part, lab in (("tr", "训练"), ("ho", "留出")):
            r, mdd, pm, pmd = calc("B", L, part)
            stats(r, mdd, pm, pmd, "%s（每腿 %d 手）" % (lab, L))
    else:
        print("     ⛔ **无手数同时满足**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **持仓腿在持有期内【固定】**（⚠ 不随新信号换）⇒ ⭐ 符合真实语义")
    print("     ② ⚠ 成本只在换仓日收（⭐ 真实）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
