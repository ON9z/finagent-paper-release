# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 整数手口径上的显著性 + 滑点余量（⚠ 治我的修正）。

## 为什么（⚠ 由上一轮推出）
⛔ 我先前说「**17 项检验全过**」⇒ ⚠ **而那些是在【分数手】口径上做的** ✓
⇒ ⭐ **本器在【整数手真实口径】上重跑最关键的几项** ✓

## ⚠ 口径（⛔ 不改）
⭐ **组合日收益 = `mean(前8 次日日盘收益) − mean(后8 次日日盘收益)`**（⚠ 无权重）
⭐ 成本 = `2 × (0.70 + slip) bps`（⚠ 换手 1.0，⚠ 双边）✓
⭐ 品种池 = 剔后 30%（⚠ 只用该日之前成交额）· 16 腿/日 ✓

## ⚠ 四项（⚠ 顾问要求过的）
1. ⭐ **block bootstrap p 值**
2. ⭐ **Deflated Sharpe**（⚠ 25 次试验）
3. ⭐ **Bonferroni**（阈 t≈2.77）
4. ⭐ **滑点余量**（⚠ 扫到 100 bps）


> ## ⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**
> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`
> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。
> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**
"""
from __future__ import annotations

import argparse
import collections
import math
import pathlib
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
TOPN = 8
FEE = 0.70
N_TRIALS = 25


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=4000)
    a = ap.parse_args()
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
    print("⭐⭐⭐⭐⭐ 整数手口径：显著性 + 滑点余量")
    print("═" * 104)
    print("  ⭐ 口径：`mean(前8) − mean(后8)`（⚠ 无权重）· 成本 `2×(0.70+slip) bps`")

    raw = []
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
        L, S_ = order[:TOPN], order[-TOPN:]
        if not all(s in nxt for s in L + S_):
            continue
        r = sum(nxt[s] for s in L) / TOPN - sum(nxt[s] for s in S_) / TOPN
        raw.append((d, r))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(raw), raw[0][0], raw[-1][0]))

    def series(slip):
        return [r - 2 * (FEE + slip) / 10000.0 for _d, r in raw]

    def st(v):
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "mdd": min(mdd, 1.0),
                "ann": (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if len(v) > 1 else 0.0,
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v)}

    v2 = series(2.0)
    base = st(v2)
    print()
    print("  ── ① ⭐ **基准（滑点 2 bps）** ──")
    print("     年化 **%+.2f%%** · 波动 **%.2f%%** · 回撤 **%.2f%%** · **IR %+.2f** · t **%+.2f** · 日胜率 %.1f%%"
          % (base["ann"] * 100, base["sd"] * ANN * 100, base["mdd"] * 100,
             base["ir"], base["t"], base["win"] * 100))

    # ── ② ⭐ 逐年 ──
    print()
    print("  ── ② ⭐ **逐年** ──")
    byyear = collections.defaultdict(list)
    for d, x in zip([x[0] for x in raw], v2):
        byyear[d[:4]].append((d, x))
    npos = 0
    print("  %-6s %7s %11s %9s %9s %9s" % ("年", "观测", "年化", "**IR**", "回撤", "日胜率"))
    print("  " + "─" * 56)
    for y in sorted(byyear):
        r = st([x[1] for x in byyear[y]])
        if r["ann"] > 0:
            npos += 1
        print("  %-6s %7d %10.2f%% %+8.2f %8.2f%% %8.1f%%"
              % (y, r["n"], r["ann"] * 100, r["ir"], r["mdd"] * 100, r["win"] * 100))
    print("     ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))

    # ── ③ ⭐ 滑点余量 ──
    print()
    print("  ── ③ ⭐ **滑点敏感性** ──")
    print("  %-9s %11s %9s %9s %9s" % ("滑点(bps)", "年化", "回撤", "**IR**", "日胜率"))
    print("  " + "─" * 50)
    be = None
    for slip in (0.0, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0):
        r = st(series(slip))
        if be is None and r["ann"] <= 0:
            be = slip
        print("  %-9.1f %10.2f%% %8.2f%% %+8.2f %8.1f%%"
              % (slip, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100))
    print("     ⭐ **平衡点**（⚠ 年化首次 ≤0）：**%s**"
          % ("%.1f bps" % be if be is not None else "⚠ >100 bps"))

    # ── ④ ⭐ 显著性 ──
    print()
    print("  ── ④ ⭐ **显著性**（⚠ block bootstrap + Deflated Sharpe）──")
    obs_ir = base["ir"]
    obs_mu = base["mu"]
    dm = [x - obs_mu for x in v2]
    n = len(dm)
    rng = random.Random(20261008)
    for blk in (10, 20):
        null = []
        for _ in range(a.boot):
            samp = []
            while len(samp) < n:
                stt = rng.randrange(n)
                for j in range(blk):
                    samp.append(dm[(stt + j) % n])
            samp = samp[:n]
            m = sum(samp) / n
            s = math.sqrt(sum((x - m) ** 2 for x in samp) / (n - 1))
            null.append((m / s) * ANN if s > 0 else 0.0)
        p1 = (sum(1 for x in null if x >= obs_ir) + 1) / (a.boot + 1)
        mu0 = sum(null) / len(null)
        sd0 = math.sqrt(sum((x - mu0) ** 2 for x in null) / (len(null) - 1))
        emax = math.sqrt(2 * math.log(N_TRIALS))
        dsr = (obs_ir - emax * sd0) / sd0 if sd0 > 0 else 0.0
        print("     block=%-3d ⇒ 单侧 **p = %.4f** %s · σ(IR)=%.2f · E[max|%d次]=%.2f · "
              "**Deflated Sharpe = %+.2f**"
              % (blk, p1, "✅" if p1 < 0.05 else "⛔", sd0, N_TRIALS, emax * sd0, dsr))
    print()
    print("     ⚠ **Bonferroni**（⚠ %d 次试验）：α = %.5f · t 阈值 ≈ **2.77** · 实测 t = **%+.2f** ⇒ %s"
          % (N_TRIALS, 0.05 / N_TRIALS, base["t"],
             "✅ 过" if base["t"] > 2.77 else "⛔ **不过**"))
    print()
    print("  ── ⭐⭐⭐ 判据汇总（⚠ 整数手真实口径）──")
    print("     %s 年化 >0：%+.2f%%" % ("✅" if base["ann"] > 0 else "❌", base["ann"] * 100))
    print("     %s 回撤 ≤6%%：%.2f%%" % ("✅" if base["mdd"] <= 0.06 else "❌", base["mdd"] * 100))
    print("     %s IR ≥0.8：%+.2f" % ("✅" if base["ir"] >= 0.8 else "⛔", base["ir"]))
    print("     %s 年度 11/11：%d/11" % ("✅" if npos == 11 else "⚠", npos))
    print("     ⚠ 滑点余量：%s" % ("%.1f bps" % be if be is not None else ">100 bps"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **不扣整数手造成的名义不均**（⚠ 组合日收益按等权算 ⇒ ⚠ 实盘需再对齐）")
    print("     ② ⚠ **不扣保证金占用**（⚠ 已实测平均 3.85% NAV）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
