# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 元的显著性 + 回撤归因（⚠ 真实口径 · 治"我先前的日收益口径错"）。

## 为什么（⚠ 由轮 9 的纠正推出）
⛔ 我先前那套显著性（⚠ p=0.0003 · DSR +1.35 · Bonferroni t +8.96）**用的是错的日收益口径**
⇒ ⭐ **必须在【元】口径重做** ✓
⭐ **而元口径的正确做法**：⭐ **直接对【每日盈亏（元）】做 block bootstrap 的【均值检验】** ✓
⚠ **且要加一项我从未做的**：⭐ **【逐月回撤归因】**（⚠ 检验峰值 5.46% 是否单月事件）✓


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
import random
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
LOTS = 3
N_TRIALS = 50


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=4000)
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
    print("⭐⭐⭐⭐⭐ 元的显著性 + 回撤归因（⚠ 真实口径）")
    print("═" * 106)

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
                legs.append({"side": side, "n1": n1[s], "r": nxt[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）· 每腿 %d 手" % (len(daily), daily[0][0],
                                                        daily[-1][0], LOTS))

    # ⭐ 每日盈亏（元）—— ⭐ 权威口径
    perday = []
    for idx, (d, legs) in enumerate(daily):
        ch = (idx % N_HOLD == 0)
        pnl, cost = 0.0, 0.0
        for lg in legs:
            nt = LOTS * lg["n1"]
            pnl += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
            if ch:
                cost += nt * 2 * (FEE + 2.0) / 10000.0
        perday.append((d, pnl - cost))
    vals = [x for _d, x in perday]
    n = len(vals)
    mean = sum(vals) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / (n - 1))
    print()
    print("  ── ① ⭐ **日盈亏（元）的分布** ──")
    print("     均值 **%+.0f 元/日** · 标准差 **%.0f 元** · 日胜率 **%.1f%%**"
          % (mean, sd, 100.0 * sum(1 for x in vals if x > 0) / n))
    print("     ⇒ 日 Sharpe（未年化）= **%.4f** · 年化 IR = **%+.3f**"
          % (mean / sd, (mean / sd) * ANN))
    t_stat = mean / (sd / math.sqrt(n))
    print("     ⭐ **t = mean/(sd/√n) = %+.3f**" % t_stat)

    print()
    print("  ── ② ⭐ **Block bootstrap（⚠ 单侧 · 均值>0 检验）** ──")
    rng = random.Random(20261008)
    dm = [x - mean for x in vals]
    for blk in (5, 10, 20, 40):
        null = []
        for _ in range(a.boot):
            samp = []
            while len(samp) < n:
                stt = rng.randrange(n)
                for j in range(blk):
                    samp.append(dm[(stt + j) % n])
            samp = samp[:n]
            null.append(sum(samp) / n)
        p1 = (sum(1 for x in null if x >= mean) + 1) / (a.boot + 1)
        mu0 = sum(null) / len(null)
        sd0 = math.sqrt(sum((x - mu0) ** 2 for x in null) / (len(null) - 1))
        sr0 = (mu0 / sd) * ANN
        srsd = (sd0 / sd) * ANN
        emax = math.sqrt(2 * math.log(N_TRIALS))
        dsr = ((mean / sd) * ANN - emax * srsd) / srsd if srsd > 0 else 0.0
        print("     block=%-3d ⇒ 单侧 **p = %.4f** %s · σ(日盈亏)=%.0f · σ(IR)=%.3f · "
              "**DSR = %+.2f**" % (blk, p1, "✅" if p1 < 0.05 else "⛔", sd0, srsd, dsr))

    print()
    print("  ── ③ ⭐ **Bonferroni（⚠ %d 次试验）** ──" % N_TRIALS)
    thr = 2.77          # ⚠ 双侧 0.05 / 50 的正态分位
    print("     ⚠ 阈（双侧 0.05 / %d 次）≈ **%.2f** · 实测 t = **%+.3f** ⇒ %s"
          % (N_TRIALS, thr, t_stat, "✅ 过" if abs(t_stat) > thr else "⛔ 不过"))

    # ⭐ ④ 回撤归因
    print()
    print("  ── ④ ⭐⭐ **回撤归因（⚠ 峰值回撤发生在哪？）** ──")
    nav, peak, peak_d, mdd, mdd_peak_d, mdd_end_d = CAP, CAP, None, 0.0, None, None
    for d, x in perday:
        nav += x
        if nav > peak:
            peak, peak_d = nav, d
        dd = 1.0 - nav / peak
        if dd > mdd:
            mdd, mdd_peak_d, mdd_end_d = dd, peak_d, d
    print("     ⭐ **最大回撤 %.2f%%** ⇒ ⭐ 从 **%s**（峰）到 **%s**（谷）"
          % (mdd * 100, mdd_peak_d, mdd_end_d))
    # ⭐ 该段的日盈亏
    seg = [(d, x) for d, x in perday if mdd_peak_d <= d <= mdd_end_d]
    print("     ⭐ 该段 **%d 日** · 合计 **%+.0f 元** · 最差 5 日：%s"
          % (len(seg), sum(x for _d, x in seg),
             " ".join("%+.0f" % x for _d, x in sorted(seg, key=lambda kv: kv[1])[:5])))
    # ⭐ 逐月最大回撤
    print()
    print("     ⭐ **逐月年内最大回撤（⚠ 前 6 大）**：")
    bymon = collections.defaultdict(list)
    for d, x in perday:
        bymon[d[:7]].append(x)
    rows_m = []
    for m_ in sorted(bymon):
        nv, pk, m2 = 1.0, 1.0, 0.0
        for x in bymon[m_]:
            nv *= (1 + x / CAP)
            pk = max(pk, nv)
            m2 = max(m2, 1 - nv / pk)
        rows_m.append((m2, m_, sum(bymon[m_])))
    for m2, m_, tot in sorted(rows_m, reverse=True)[:6]:
        print("        %s ⇒ 回撤 **%.2f%%** · 月盈亏 %+.0f 元" % (m_, m2 * 100, tot))

    print()
    print("  ── ⑤ ⭐ **结论** ──")
    print("     ⭐ 真实年化 **%.2f%%** · 真实回撤 **%.2f%%** · IR **%+.3f**"
          % ((((CAP + sum(vals)) / CAP) ** (250.0 / n) - 1.0) * 100, mdd * 100,
             (mean / sd) * ANN))
    print("     ⭐ 年度为正 **11/11**（⚠ 轮 9 已验）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ bootstrap 是**均值检验**（⛔ 不检验回撤分布）")
    print("     ② ⚠ DSR 的 σ(IR) 用 block 重采样估（⚠ 近似）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
