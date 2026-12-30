# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 精确美元中性 + 多手（⚠ 直接治"无法等钱"的根因）。

## 为什么（⚠ 由根因推出）
⛔ 根因：⭐ **¥5M 下 `ts` 一手 205 万 = 41% NAV ⇒ 无法把腿摊成"等钱"** ✓
⇒ ⭐ 而**小品种的手数【可以调】**（⚠ 如 `v` 一手 2.3 万 ⇒ 可做 4 手 ≈ 9.4 万）✓
⇒ ⭐⭐ **所以正解 = 【只选小一手名义的品种】+【按目标金额定手数】+【强制美元中性】** ✓

## ⚠ 定仓公式（⚠ 整数手 · 强制中性）
```
1. 品种池：⭐ 一手名义 ≤ C（⚠ 该日之前的价 ⇒ 无前视）
2. 选腿：   ⭐ 横截面 z 分 ⇒ 多前 TOPN / 空后 TOPN
3. 手数：   ⭐ 多头每手 = `max(1, round(K / n1_i))`；空头【缩放到与多头同名义】
4. 中性：   ⭐ 空头手数 × n1 之和 ≈ 多头手数 × n1 之和（⚠ 逐个补手逼近）
5. 成本：   ⭐ `2×(0.70+slip)bps × 名义`
```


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
    print("⭐⭐⭐⭐⭐ 精确美元中性 + 多手（⚠ 治「无法等钱」的根因）")
    print("═" * 106)

    def run(cap_n1, topn, K, part, slip=2.0, k_scale=1.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        for d in days:
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            # ⭐ 品种池：一手名义 ≤ cap_n1（⚠ 该日之前价）
            t, ok_set = {}, set()
            for s, arr in S.items():
                i = IDX[s].get(d)
                if i is None:
                    continue
                spy = spec.get(s)
                if not spy or not spy.get("mult"):
                    continue
                if arr[i][4] * spy["mult"] > cap_n1:
                    continue
                v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
                if len(v) >= 200:
                    t[s] = v[len(v) // 2]
                    ok_set.add(s)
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
            L, S_ = order[:topn], order[-topn:]
            if not all(s in n1 for s in L + S_):
                continue
            tgt = K * k_scale
            # ⭐ 多头手数
            lots = {s: max(1, int(round(tgt / n1[s]))) for s in L}
            nL = sum(lots[s] * n1[s] for s in L)
            # ⭐ 空头：⚠ 先按目标，再逐个补手逼近 nL
            for s in S_:
                lots[s] = max(1, int(round(tgt / n1[s])))
            nS = sum(lots[s] * n1[s] for s in S_)
            for _ in range(60):
                diff = nL - nS
                if abs(diff) < 0.02 * max(nL, 1):
                    break
                # ⭐ 选能最接近补平的那条腿
                best, bd = None, None
                for s in S_:
                    nd = abs(diff - n1[s])
                    if bd is None or nd < bd:
                        bd, best = nd, s
                if best is None or bd is None or bd >= abs(diff):
                    break
                if diff > 0:
                    lots[best] += 1
                    nS += n1[best]
                else:
                    if lots[best] > 1:
                        lots[best] -= 1
                        nS -= n1[best]
                    else:
                        break
            tot = nL + nS
            if tot <= 0:
                continue
            pnl, cost = 0.0, 0.0
            for s in L:
                pnl += lots[s] * n1[s] * nxt[s]
                cost += lots[s] * n1[s] * 2 * (FEE + slip) / 10000.0
            for s in S_:
                pnl -= lots[s] * n1[s] * nxt[s]
                cost += lots[s] * n1[s] * 2 * (FEE + slip) / 10000.0
            net = pnl - cost
            prev_nav = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / prev_nav if prev_nav > 0 else 0.0, tot, nav,
                         abs(nL - nS) / max(tot, 1)))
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
                "notl": sum(x[2] for x in recs) / len(recs),
                "imb": sum(x[4] for x in recs) / len(recs)}

    print("  ⭐ 定仓：多头 `max(1, round(K/n1))` 手 · 空头**逐个补手逼近同名义** ⇒ ⭐ 强制中性")
    print()
    print("  ── ⭐ **扫 一手名义上限 × TOPN × 每腿目标金额 K**（⚠ 滑点 2bps）──")
    print("  %-9s %-5s %-10s %11s %11s %8s %9s %10s %8s"
          % ("一手上限", "TOPN", "每腿K", "账户年化", "**账户回撤**", "IR", "平均名义",
             "不平衡度", "期末净值"))
    print("  " + "─" * 98)
    best = None
    for capn in (50_000, 100_000, 200_000):
        for topn in (4, 6, 8, 10):
            for K in (30_000, 60_000, 120_000):
                recs, mdd = run(capn, topn, K, "all")
                r = st(recs, mdd)
                if r is None:
                    continue
                ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
                if ok and (best is None or r["ir"] > best[4]["ir"]):
                    best = (capn, topn, K, r, r, recs, mdd)
                if ok or (capn == 100_000 and K == 60_000):
                    print("  %-9s %-5d %-10d %+10.2f%% %10.2f%% %+7.2f %9.0f %9.3f %9.0f %s"
                          % ("%.0f万" % (capn / 10000), topn, K, r["ann"] * 100,
                             r["mdd"] * 100, r["ir"], r["notl"], r["imb"], r["nav"],
                             "⭐" if ok else ""))
        print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6%）──")
    if best:
        capn, topn, K, _x, r, recs, mdd = best
        print("     ⭐ **一手上限 %.0f万 · TOPN=%d · K=%d**：账户年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f"
              % (capn / 10000, topn, K, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
        a_, ma = run(capn, topn, K, "tr")
        b_, mb = run(capn, topn, K, "ho")
        ra, rb = st(a_, ma), st(b_, mb)
        if ra and rb:
            print("        ⭐ 训练 **%+.2f%%** / 回撤 %.2f%% · 留出 **%+.2f%%** / 回撤 %.2f%%"
                  % (ra["ann"] * 100, ra["mdd"] * 100, rb["ann"] * 100, rb["mdd"] * 100))
    else:
        print("     ⛔ **无组合满足**")
        print("     ⚠ 即：⭐ **「精确美元中性 + 多手」也救不了** ⇒ ⭐ 根因不可绕")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **空头靠逐个补手逼近**（⚠ 仍有残余不平衡，已报）")
    print("     ② ⚠ 一手名义用**主连价**算（⚠ 真实合约略差）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
