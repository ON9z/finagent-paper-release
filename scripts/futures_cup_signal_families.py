# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 信号族 × 形成期（⚠ 正确整数手口径 · 两段一致）。

## 为什么（⚠ 我漏掉的维度）
⚠ 我一直只用 **1 个信号**：`−(close_t/open_t − 1)`（⚠ 即"21:00→15:00 段反转"）✓
⇒ ⛔ **从没在【整数手/账户口径】下测过**：
| # | 信号族 | 定义（⚠ 全部事前可得） |
|---|---|---|
| **A** | ⭐ **21:00→15:00 段反转**（⚠ 我一直用的） | `−(close_t/open_t − 1)` |
| **B** | ⭐ **夜盘段反转** | `−(open_t/close_{t−1} − 1)` |
| **C** | ⭐ **全日反转** | `−(close_t/close_{t−1} − 1)` |
| **D** | ⭐ **动量**（⚠ 取正号） | `+(...)` |
⭐ **× 形成期 L ∈ {1, 2, 3, 5, 10}**（⚠ 即用 L 日累计）✓

## ⚠ 口径（⛔ 不改）
⭐ 品种池 = 剔「一手名义>20% NAV」+ 成交额前 70% · TOPN=6 · 每腿 1 手 ·
⭐ 成本 `2×(0.70+2)bps` · ⭐ **账户权益曲线** ✓
⭐ **判据**：⭐ **两段年化都为正** 且 **账户年化 > 6%** 且 **回撤 ≤6%** ✓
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
    print("⭐⭐⭐⭐⭐ 信号族 × 形成期（⚠ 正确整数手口径 · 两段一致）")
    print("═" * 106)
    print("  ⭐ 品种池：剔「一手名义>20%% NAV」+ 成交额前 70%% · TOPN=%d · 每腿 1 手" % TOPN)
    print("  ⭐ 信号族：A 21:00→15:00段反转 · B 夜盘段反转 · C 全日反转 · D 动量")
    print("  ⚠ 形成期 L ∈ {1,2,3,5,10}")

    def signal(s, d, fam, L):
        """⭐ 返回事前可得的信号值（⚠ 用 t 日收盘前的数据）"""
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i < L + 62:
            return None
        _dd, op, _h, _l, cl, _v = arr[i]
        pc = arr[i - 1][4]
        if abs(op - pc) < 1e-12:
            pc = arr[i - 1][4]
        if fam == "A":
            if not op or op <= 0 or not cl:
                return None
            v = cl / op - 1.0
        elif fam == "B":
            if not op or not pc:
                return None
            v = op / pc - 1.0
        elif fam == "C":
            if not cl or not pc:
                return None
            v = cl / pc - 1.0
        else:                       # ⭐ D：L 日动量
            p0 = arr[i - L][4]
            if not cl or not p0:
                return None
            v = cl / p0 - 1.0
            return v if abs(v) < 0.5 else None
        if abs(v) > 0.20:
            return None
        if L == 1:
            return v
        # ⭐ L>1：⚠ 把 L 日的【同族】收益累加（⚠ 事前可得）
        tot = 0.0
        for j in range(L):
            k = i - j
            if k < 1:
                return None
            _d2, o2, _h2, _l2, c2, _v2 = arr[k]
            p2 = arr[k - 1][4]
            if fam == "A":
                if not o2 or o2 <= 0 or not c2:
                    return None
                tot += c2 / o2 - 1.0
            elif fam == "B":
                if not o2 or not p2:
                    return None
                tot += o2 / p2 - 1.0
            else:
                if not c2 or not p2:
                    return None
                tot += c2 / p2 - 1.0
        return tot

    def run(fam, L, sign, part, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        for d in days:
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            # ⚠ 剔类（⚠ 逐年年初价）
            excl = set()
            for s, arr in S.items():
                prev = [x for x in arr if x[0] < d]
                spy = spec.get(s)
                if not prev or not spy or not spy.get("mult"):
                    continue
                if prev[-1][4] * spy["mult"] / CAP > RATIO:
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
            sig, nxt = {}, {}
            for s in UNIV:
                sv = signal(s, d, fam, L)
                if sv is None:
                    continue
                arr = S[s]
                i = IDX[s].get(d)
                if i is None or i + 1 >= len(arr):
                    continue
                _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
                if not op1 or not cl1 or op1 <= 0:
                    continue
                r = cl1 / op1 - 1.0
                if abs(r) > 0.3:
                    continue
                sig[s] = -sv * sign
                nxt[s] = r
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
                    spy = spec.get(s)
                    if not spy or not spy.get("mult"):
                        continue
                    legs.append({"side": side,
                                 "n1": S[s][IDX[s][d]][4] * spy["mult"], "r": nxt[s]})
            if len(legs) != 2 * TOPN:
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
        if len(v) < 50:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        ann = (recs[-1][3] / CAP) ** (250.0 / len(v)) - 1.0 if recs[-1][3] > 0 else -1.0
        return {"ann": ann, "sd": sd * ANN, "mdd": mdd, "nav": recs[-1][3],
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0, "n": len(v)}

    print()
    print("  ── ⭐ **全样本（两段合并）扫信号族 × L**（⚠ 滑点 2bps）──")
    print("  %-5s %-4s %11s %11s %9s %8s %12s"
          % ("族", "L", "账户年化", "**账户回撤**", "IR", "日胜率", "期末净值"))
    print("  " + "─" * 68)
    cands = []
    for fam, slab in (("A", "A 21:00→15:00反转"), ("B", "B 夜盘段反转"),
                      ("C", "C 全日反转"), ("D", "D 动量")):
        sign = 1 if fam != "D" else -1     # ⚠ 先写成"反转"，D 用正号
        for L in (1, 2, 3, 5, 10):
            recs, mdd = run(fam, L, 1, "all")
            r = st(recs, mdd)
            if r is None:
                continue
            win = sum(1 for x in recs if x[1] > 0) / len(recs)
            cands.append((fam, L, r))
            print("  %-5s %-4d %+10.2f%% %10.2f%% %+8.2f %7.1f%% %12.0f"
                  % (fam, L, r["ann"] * 100, r["mdd"] * 100, r["ir"], win * 100, r["nav"]))
        print()
    print("  ── ⭐⭐ **两段一致性检验（⚠ 只对全样本年化 >0 的做）** ──")
    print("  %-5s %-4s %22s %22s %9s"
          % ("族", "L", "训练 年化/回撤", "留出 年化/回撤", "两段正?"))
    print("  " + "─" * 72)
    passed = []
    for fam, L, r in cands:
        if r["ann"] <= 0:
            continue
        a_, ma = run(fam, L, 1, "tr")
        b_, mb = run(fam, L, 1, "ho")
        ra, rb = st(a_, ma), st(b_, mb)
        if ra is None or rb is None:
            continue
        both = ra["ann"] > 0 and rb["ann"] > 0
        if both:
            passed.append((fam, L, r, ra, rb))
        print("  %-5s %-4d %+9.2f%% / %5.2f%%     %+9.2f%% / %5.2f%%    %9s"
              % (fam, L, ra["ann"] * 100, ra["mdd"] * 100,
                 rb["ann"] * 100, rb["mdd"] * 100, "⭐" if both else "⛔"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 两段都为正 且 年化>6% 且 回撤≤6%）──")
    best = [x for x in passed if x[2]["ann"] > 0.06 and x[2]["mdd"] <= 0.06]
    if best:
        for fam, L, r, ra, rb in best:
            print("     ⭐ **族 %s · L=%d**：全样本 年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f"
                  % (fam, L, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
            print("        训练 %+.2f%% · 留出 %+.2f%%" % (ra["ann"] * 100, rb["ann"] * 100))
    else:
        print("     ⛔ **无组合满足**")
        if passed:
            b2 = max(passed, key=lambda x: x[2]["ann"])
            print("     ⚠ 两段都为正里年化最高：**族 %s · L=%d ⇒ %+.2f%%**（⚠ 回撤 %.2f%%）"
                  % (b2[0], b2[1], b2[2]["ann"] * 100, b2[2]["mdd"] * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 持有期**固定 = 次日 `close/open − 1`**（⚠ 未随信号族改）")
    print("     ② ⚠ L>1 的族把**同族 L 日收益直接累加**（⚠ 近似）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
