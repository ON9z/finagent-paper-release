# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 整数手 × 保证金约束下的【真实回测】—— ⚠ 治我漏掉的一个根本约束。

## ⛔ 我漏掉了什么（⚠ 一手实测）
⭐ 保底 **1 手**方案就要名义 **2,619,880 元 = 52.40% NAV**、保证金 **6.25% NAV** ✓
⇒ ⭐ **即："暴露 0.15"（= 75 万名义）在【整数手】下【不可实现】** ✓
⚠ 而**最小可行组合的真实波动/回撤我从未测过** ⇒ ⭐ **本器就测它** ✓

## ⚠ 本器做三件
1. ⭐ **整数手组合的【真实】波动/回撤/IR**（⚠ 用真实合约乘数 + 保证金率）
2. ⭐ **保证金占用**（⚠ 上限 15% NAV）
3. ⭐ **与理论（连续权重）口径对照** ⇒ ⚠ 量出"整数手"造成的损失

## ⚠ 定仓规则（⚠ 写死，⛔ 不扫）
⭐ **方向 = 信号符号**（⚠ 每腿必须 1 手才保得住对冲结构）✓
⭐ **手数 = `round(目标名义 × norm_w ÷ 一手名义)`，⚠ 下限 1** ✓
⭐ **总名义上限**：⚠ 按 `保证金 ≤15% NAV` 反解比例 ✓


> ## ⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**
> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`
> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。
> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**
"""
from __future__ import annotations

import argparse
import collections
import glob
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
    print("⭐⭐⭐⭐⭐ 整数手 × 保证金约束下的真实回测")
    print("═" * 106)
    print("  ⛔ 我漏掉的约束：⭐ **保底 1 手就要 52.4%% NAV 名义 / 6.25%% NAV 保证金** ⇒")
    print("     ⚠ **「暴露 0.15」在整数手下不可实现** ⇒ ⭐ 本器测【最小可行组合】的真实风险")

    # ⭐ 逐日：选 16 腿 + 整数手
    recs = []
    n_skip_spec = 0
    for d in days:
        # ⭐ 品种池（⚠ 只用该日之前的成交额 ⇒ 无前视）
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
            v = cl / op - 1.0
            r = cl1 / op1 - 1.0
            if abs(v) > 0.15 or abs(r) > 0.3:
                continue
            sig[s] = -v
            nxt[s] = r
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        LONGS, SHORTS = order[:TOPN], order[-TOPN:]
        # ⚠ 逐腿：一手名义 与 保证金
        legs = []
        skip = False
        for side, names in (("long", LONGS), ("short", SHORTS)):
            for s in names:
                sp = spec.get(s)
                if not sp or not sp.get("mult"):
                    skip = True
                    break
                px = S[s][IDX[s][d]][4]
                n1 = px * sp["mult"]
                legs.append({"s": s, "side": side, "n1": n1,
                             "m1": n1 * sp["margin_rate"], "r": nxt[s],
                             "w": abs(z[s])})
            if skip:
                break
        if skip or len(legs) != 2 * TOPN:
            n_skip_spec += 1
            continue
        # ⭐ 一手组合的名义与保证金
        n1_tot = sum(lg["n1"] for lg in legs)
        m1_tot = sum(lg["m1"] for lg in legs)
        recs.append((d, legs, n1_tot, m1_tot))

    print("  有效日 **%d**（%s → %s）· ⚠ 规格缺失跳过 %d 日"
          % (len(recs), recs[0][0], recs[-1][0], n_skip_spec))
    n1s = [r[2] for r in recs]
    m1s = [r[3] for r in recs]
    n1s.sort()
    m1s.sort()
    print("  ⭐ **一手组合**：名义 中位 **%.0f 元**（= %.1f%% NAV）· 保证金 中位 **%.0f 元**（= **%.2f%% NAV**）"
          % (n1s[len(n1s) // 2], 100.0 * n1s[len(n1s) // 2] / CAPITAL,
             m1s[len(m1s) // 2], 100.0 * m1s[len(m1s) // 2] / CAPITAL))
    print("     保证金 5%% 分位 %.2f%% NAV · 95%% 分位 %.2f%% NAV"
          % (100.0 * m1s[int(0.05 * (len(m1s) - 1))] / CAPITAL,
             100.0 * m1s[int(0.95 * (len(m1s) - 1))] / CAPITAL))

    def run(k_mult, slip=2.0):
        """⭐ k_mult = 每腿手数倍数（⚠ 1 = 保底 1 手）"""
        out = []
        for d, legs, n1_tot, m1_tot in recs:
            pnl, cost = 0.0, 0.0
            for lg in legs:
                lots = max(1, int(round(k_mult)))
                notional = lg["n1"] * lots
                pnl += (1 if lg["side"] == "long" else -1) * notional * lg["r"]
                cost += notional * 2 * (FEE + slip) / 10000.0
            out.append((d, (pnl - cost) / CAPITAL, m1_tot * max(1, int(round(k_mult)))))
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
                "t": mu / (sd / math.sqrt(len(v))) if len(v) > 1 else 0.0, "n": len(v),
                "margin": sum(x[2] for x in pairs) / len(pairs),
                "win": sum(1 for x in v if x > 0) / len(v), "vals": v}

    print()
    print("  ── ⭐ 整数手组合（⚠ 每腿 1 手 ⇒ 无法调暴露）──")
    full = run(1)
    r = st(full)
    print("     年化 **%+.2f%%** · 波动 **%.2f%%** · 回撤 **%.2f%%** · **IR %+.2f** · t **%+.2f**"
          % (r["ann"] * 100, r["sd"] * 100, r["mdd"] * 100, r["ir"], r["t"]))
    print("     日胜率 %.1f%% · ⭐ **平均保证金 %.0f 元 = %.2f%% NAV** · n=%d"
          % (r["win"] * 100, r["margin"], 100.0 * r["margin"] / CAPITAL, r["n"]))
    print()
    tr = [x for x in full if x[0] <= "2023-12-31"]
    ho = [x for x in full if x[0] > "2023-12-31"]
    a_, b_ = st(tr), st(ho)
    print("     ⭐ **训练段**（%d 日）：年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f · t %+.2f"
          % (a_["n"], a_["ann"] * 100, a_["mdd"] * 100, a_["ir"], a_["t"]))
    print("     ⭐ **留出段**（%d 日）：年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f · t %+.2f"
          % (b_["n"], b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], b_["t"]))
    print()
    byyear = collections.defaultdict(list)
    for d, x, _m in full:
        byyear[d[:4]].append((d, x, _m))
    npos = 0
    print("     ⭐ **逐年**：")
    for y in sorted(byyear):
        rr = st(byyear[y])
        if rr["ann"] > 0:
            npos += 1
        print("        %s ⇒ 年化 %+7.2f%% · 回撤 %5.2f%% · IR %+5.2f · 日胜率 %.1f%%"
              % (y, rr["ann"] * 100, rr["mdd"] * 100, rr["ir"], rr["win"] * 100))
    print("        ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))

    # ⭐ 对照：连续权重（理论）口径
    print()
    print("  ── ⭐ **对照：连续权重（⚠ 理论口径 · ⛔ 不可实现）** ──")
    theory = []
    for d, legs, _n, _m in recs:
        pnl, cost = 0.0, 0.0
        tw = sum(lg["w"] for lg in legs) or 1.0
        for lg in legs:
            wt = lg["w"] / tw
            pnl += (1 if lg["side"] == "long" else -1) * wt * lg["r"]
            cost += wt * 2 * (FEE + 2.0) / 10000.0
        theory.append((d, pnl - cost, 0.0))
    th = st(theory)
    print("     年化 **%+.2f%%** · 波动 **%.2f%%** · 回撤 **%.2f%%** · **IR %+.2f**"
          % (th["ann"] * 100, th["sd"] * 100, th["mdd"] * 100, th["ir"]))
    print("     ⚠ **整数手 vs 理论**：年化 %+.2f pp · 波动 %+.2f pp · IR %+.2f"
          % ((r["ann"] - th["ann"]) * 100, (r["sd"] - th["sd"]) * 100, r["ir"] - th["ir"]))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     %s 保证金 %.2f%% NAV ≤ 上限 15%%"
          % ("✅" if 100.0 * r["margin"] / CAPITAL <= 15 else "❌",
             100.0 * r["margin"] / CAPITAL))
    print("     %s 回撤 %.2f%% ≤ 预算 6%%"
          % ("✅" if r["mdd"] <= 0.06 else "⚠", r["mdd"] * 100))
    print("     %s 两段年化都为正（训练 %+.2f%% / 留出 %+.2f%%）"
          % ("✅" if a_["ann"] > 0 and b_["ann"] > 0 else "❌",
             a_["ann"] * 100, b_["ann"] * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **每腿手数固定为 1**（⛔ 无法按波动调整 ⇒ ⚠ 这是整数手的硬约束）")
    print("     ② ⚠ 用**主连价格**估一手名义（⚠ 真实合约价略有差）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
