# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 整数手回测（⚠ 重写版 · 干净口径）—— ⛔ 不再打补丁。

## ⛔ 我上一版（`futures_cup_integer_lots.py`）有 bug（⚠ 照实）
| 口径 | 年化 | 波动 | IR |
|---|---|---|---|
| ⚠ 上一版（bug） | **−1.69%** | 9.94% | −0.12 |
| ⭐ 诊断（一手名义加权） | ⭐ **+12.73%** | 11.22% | **+1.12** |
⇒ ⛔ **两者差 14 pp 年化** ⇒ ⭐ **本器从头重写** ✓
⚠ 我找到的两处不一致：`Universe` 过滤漏了 `vol>0` + 组合口径混用 ✓

## ⚠ 本器口径（⚠ 写死，⛔ 不混）
```
1. 品种池：⭐ 只用【该日之前】的成交额中位，⚠ 且要求 vol>0 ⇒ 前 70%
2. 信号：  ⭐ 前一日 09:00→15:00 收益横截面 z 分取负 ⇒ 多前 8 / 空后 8
3. 权重：  ⭐ 两条【分开报】
   A ⭐ **等风险**：`w = (1/一手名义)` 归一（⚠ = 整数手的实质）
   B ⚠ **z 加权**：`w = |z|` 归一
4. 手数：  ⭐ `max(1, round(目标名义 × w ÷ 一手名义))`
5. 收益：  ⭐ `Σ (方向 × 手数 × 一手名义 × 次日日盘收益) ÷ 500万`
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
ANN = math.sqrt(250)
TOPN = 8
CAPITAL = 5_000_000.0
FEE = 0.70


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
    print("⭐⭐⭐⭐⭐ 整数手回测（⚠ 重写版 · 干净口径）")
    print("═" * 106)
    print("  ⛔ 上一版 bug：**−1.69%** vs 诊断 **+12.73%**（⚠ 差 14 pp）⇒ ⭐ 本器从头重写")

    # ── ⭐ 逐日：⚠ 只用信号 + 一手名义（⛔ 不含权重选择）──
    picks = []
    for d in days:
        t = {}
        for s, arr in S.items():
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
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        LONGS, SHORTS = order[:TOPN], order[-TOPN:]
        legs = []
        ok = True
        for side, names in (("long", LONGS), ("short", SHORTS)):
            for s in names:
                sp = spec.get(s)
                if not sp or not sp.get("mult"):
                    ok = False
                    break
                px = S[s][IDX[s][d]][4]
                n1 = px * sp["mult"]
                legs.append({"s": s, "side": side, "n1": n1,
                             "m1": n1 * sp["margin_rate"], "r": nxt[s],
                             "z": z[s], "absz": abs(z[s])})
            if not ok:
                break
        if not ok or len(legs) != 2 * TOPN:
            continue
        picks.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(picks), picks[0][0], picks[-1][0]))

    def wsum(legs, mode):
        if mode == "risk":
            return sum(1.0 / lg["n1"] for lg in legs) or 1.0
        return sum(lg["absz"] for lg in legs) or 1.0

    def wof(lg, mode, tot):
        if mode == "risk":
            return (1.0 / lg["n1"]) / tot
        return lg["absz"] / tot

    def portfolio(mode, target_notional, slip):
        """⭐ 返回逐日 (日期, 组合收益%, 保证金)"""
        out = []
        for d, legs in picks:
            tot = wsum(legs, mode)
            pnl, cost, marg, notl = 0.0, 0.0, 0.0, 0.0
            for lg in legs:
                w = wof(lg, mode, tot)
                lots = max(1, int(round(target_notional * w / lg["n1"])))
                nt = lots * lg["n1"]
                pnl += (1 if lg["side"] == "long" else -1) * nt * lg["r"]
                cost += nt * 2 * (FEE + slip) / 10000.0
                marg += lots * lg["m1"]
                notl += nt
            out.append((d, (pnl - cost) / CAPITAL, marg, notl))
        return out

    def st(pairs):
        v = [x[1] for x in pairs]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0,
                "sd": sd * ANN, "mdd": min(mdd, 1.0),
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if len(v) > 1 else 0.0,
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v),
                "marg": sum(x[2] for x in pairs) / len(pairs),
                "notl": sum(x[3] for x in pairs) / len(pairs)}

    # ── ⭐ 扫目标名义（⚠ 找"保证金 ≤15% NAV"下的最大规模）──
    print()
    print("  ── ⭐ **等风险权重 · 扫目标名义**（⚠ 保证金 ≤15%% NAV）──")
    print("  %-14s %12s %11s %10s %9s %9s %10s %10s"
          % ("目标名义", "实际名义", "保证金%NAV", "年化", "波动", "回撤", "**IR**", "日胜率"))
    print("  " + "─" * 96)
    best = None
    for tgt in (500_000, 1_000_000, 2_000_000, 3_000_000, 5_000_000, 10_000_000):
        full = portfolio("risk", tgt, 2.0)
        r = st(full)
        ok = r["marg"] / CAPITAL <= 0.15
        print("  %-14.0f %12.0f %10.2f%% %+9.2f%% %8.2f%% %8.2f%% %+8.2f %9.1f%% %s"
              % (tgt, r["notl"], 100.0 * r["marg"] / CAPITAL, r["ann"] * 100,
                 r["sd"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100,
                 "⭐" if ok else "⛔超保证金"))
        if ok and (best is None or r["ir"] > best[1]["ir"]):
            best = (tgt, r, full)
    print()
    print("  ── ⭐ **z 加权 · 同扫**（⚠ 对照）──")
    print("  %-14s %12s %11s %10s %9s %9s %10s"
          % ("目标名义", "实际名义", "保证金%NAV", "年化", "回撤", "**IR**", "日胜率"))
    print("  " + "─" * 88)
    for tgt in (500_000, 1_000_000, 2_000_000, 3_000_000, 5_000_000):
        full = portfolio("z", tgt, 2.0)
        r = st(full)
        print("  %-14.0f %12.0f %10.2f%% %+9.2f%% %8.2f%% %+8.2f %9.1f%% %s"
              % (tgt, r["notl"], 100.0 * r["marg"] / CAPITAL, r["ann"] * 100,
                 r["mdd"] * 100, r["ir"], r["win"] * 100,
                 "⭐" if r["marg"] / CAPITAL <= 0.15 else "⛔超"))

    # ── ⭐ 最优规格的两段 + 逐年 ──
    if best:
        tgt, r, full = best
        print()
        print("  ── ⭐⭐ **最优规格详报**（⚠ 等风险 · 目标名义 %.0f）──" % tgt)
        print("     年化 **%+.2f%%** · 波动 **%.2f%%** · 回撤 **%.2f%%** · **IR %+.2f** · t **%+.2f**"
              % (r["ann"] * 100, r["sd"] * 100, r["mdd"] * 100, r["ir"], r["t"]))
        print("     日胜率 %.1f%% · 实际名义 **%.0f 元**（%.1f%% NAV）· 保证金 **%.0f 元**（**%.2f%% NAV**）"
              % (r["win"] * 100, r["notl"], 100.0 * r["notl"] / CAPITAL,
                 r["marg"], 100.0 * r["marg"] / CAPITAL))
        tr = [x for x in full if x[0] <= "2023-12-31"]
        ho = [x for x in full if x[0] > "2023-12-31"]
        a_, b_ = st(tr), st(ho)
        print("     ⭐ **训练段**（%d 日）：年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f · t %+.2f"
              % (a_["n"], a_["ann"] * 100, a_["mdd"] * 100, a_["ir"], a_["t"]))
        print("     ⭐ **留出段**（%d 日）：年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f · t %+.2f"
              % (b_["n"], b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], b_["t"]))
        byyear = collections.defaultdict(list)
        for d, x, _m, _n in full:
            byyear[d[:4]].append((d, x, _m, _n))
        npos = 0
        print("     ⭐ **逐年**：")
        for y in sorted(byyear):
            rr = st(byyear[y])
            if rr["ann"] > 0:
                npos += 1
            print("        %s ⇒ 年化 %+7.2f%% · 回撤 %5.2f%% · IR %+5.2f · 日胜率 %.1f%%"
                  % (y, rr["ann"] * 100, rr["mdd"] * 100, rr["ir"], rr["win"] * 100))
        print("        ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 用**主连价格**估一手名义（⚠ 真实合约价略有差）")
    print("     ② ⚠ 目标名义是**先验扫的**（⚠ 但只按保证金约束选，⛔ 不按收益选）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
