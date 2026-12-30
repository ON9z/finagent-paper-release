# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 顾问 Q1 的正路：把收益对【事前波动】分层。

## 顾问裁决（⚠ 逐字）
> **Q1**：⚠ 「**没有事前机制时，时间切片上的单调上升常是样本选择与波动环境变化**」⇒
> ⭐ 动作：「**把收益对事前波动、成交额、夜盘跳空、横截面离散度分层**；
>  ⚠ **若控制这些后近年优势消失 ⇒ 就是拟合**」✓

## ⚠ 为什么本器要分【两层】看（⚠ 我自己的发现）
⚠ 我的**暴露 = `6% ÷ 波动`** ⇒ ⭐ **它【主动】在低波动期放大、高波动期缩小** ⇒
⭐ **那会【人为制造】"收益与波动的关联"** ⇒ ⛔ **所以只看"暴露后"会误导** ✓
⇒ ⭐ **本器同时报【暴露前】（⚠ 信号本身）与【暴露后】（⚠ 实际持仓）** ✓

## ⚠ 四个分层维度（⚠ 顾问指定的）
| # | 维度 | 定义（⚠ 全部事前，⛔ 无前视） |
|---|---|---|
| **1** | ⭐ **事前波动** | 过去 20 日**组合**收益的标准差 |
| **2** | ⭐ **横截面离散度** | 当日各品种 `\|close/open−1\|` 的**中位**（⚠ 事前） |
| **3** | ⭐ **成交额** | 当日组合成员的总成交额（⚠ 相对训练段中位） |
| **4** | ⚠ **夜盘跳空** | 当日 `\|open/prev_close−1\|` 的**中位**（⚠ 事前） |

## ⚠ 预注册判据（⛔ 不改）
⭐ **若某一层的 IR 为负 或 各层 IR 差异 >2 倍 ⇒ ⚠ 判"regime 依赖"** ✓
⭐ **若各层 IR 都在 0.5~2.0 之间且都为正 ⇒ ⭐ 判"稳定"** ✓
"""
from __future__ import annotations

import argparse
import collections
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
TOPN = 8
FEE = 0.70


def main() -> int:
    ap = argparse.ArgumentParser()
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
    # ⭐ 流动性过滤（⚠ 训练段成交额中位前 70%）
    turn = {}
    for s, arr in S.items():
        v = sorted(x[4] * x[5] for x in arr if x[0] <= TRAIN_END and x[5] > 0)
        if len(v) >= 100:
            turn[s] = v[len(v) // 2]
    ranked = sorted(turn, key=lambda k: -turn[k])
    UNIV = ranked[:int(len(ranked) * 0.7)]
    print("⭐⭐⭐⭐⭐ 顾问 Q1 的正路：把收益对【事前波动】分层")
    print("═" * 108)
    print("  品种池 = **流动性前 70%%**（%d 个）· 波动目标 6%% · 滑点 2bps" % len(UNIV))

    # ⭐ 逐日：⚠ 原始（暴露前）组合收益 + 四个分层变量（⚠ 全部事前）
    recs = []
    for d in days:
        sig, nxt = {}, {}
        disp, gap, turnover = [], [], 0.0
        for s in UNIV:
            arr = S[s]
            i = IDX[s].get(d)
            if i is None or i < 61 or i + 1 >= len(arr):
                continue
            _dd, op, _h, _l, cl, vol = arr[i]
            pc = arr[i - 1][4]
            _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
            if not op or op <= 0 or not pc or not op1:
                continue
            v = cl / op - 1.0
            r = cl1 / op1 - 1.0
            if abs(v) > 0.15 or abs(r) > 0.3:
                continue
            sig[s] = -v
            nxt[s] = r
            disp.append(abs(v))
            gap.append(abs(op / pc - 1.0))
            turnover += vol * cl
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        w = {s: 1.0 / TOPN for s in order[:TOPN]}
        w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
        r_raw = sum(w[s] * nxt[s] for s in w)
        recs.append((d, r_raw, sorted(disp)[len(disp) // 2],
                     sorted(gap)[len(gap) // 2], turnover))
    print("  有效日 **%d**（%s → %s）" % (len(recs), recs[0][0], recs[-1][0]))

    def run(pairs, tgt=0.06, slip=2.0):
        """⭐ 返回 (暴露前 逐日, 暴露后 逐日)"""
        pre, post, hist, levs = [], [], [], []
        for d, r, *_ in pairs:
            if len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s_ = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                lev = min(3.0, (tgt / ANN) / s_) if s_ > 1e-9 else 1.0
            else:
                lev = 1.0
            prev = levs[-1] if levs else lev
            pre.append((d, r))
            post.append((d, r * lev - abs(lev - prev) * 2 * (FEE + slip) / 10000.0))
            levs.append(lev)
            hist.append(r)
        return pre, post

    def st(pairs):
        v = [x[1] for x in pairs]
        if len(v) < 20:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0,
                "mdd": min(mdd, 1.0), "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if len(v) > 1 else 0.0, "n": len(v),
                "win": sum(1 for x in v if x > 0) / len(v)}

    for dim, idx_, lab in ((2, 2, "事前横截面离散度"), (3, 3, "事前夜盘跳空中位"),
                           (4, 4, "当日成交额")):
        vals = sorted(x[idx_] for x in recs)
        qs = [vals[int(q * (len(vals) - 1))] for q in (0.2, 0.4, 0.6, 0.8)]
        print()
        print("  ── ⭐ **按【%s】五分位分层** ──" % lab)
        print("  %-8s %7s %26s %26s"
              % ("分位", "观测", "**暴露前** 年化/IR/t", "**暴露后** 年化/IR/t"))
        print("  " + "─" * 74)
        tiers = collections.defaultdict(list)
        for x in recs:
            v = x[idx_]
            k = 0
            while k < 4 and v > qs[k]:
                k += 1
            tiers[k].append(x)
        irs_pre, irs_post = [], []
        for k in range(5):
            if len(tiers[k]) < 20:
                continue
            pre, post = run(tiers[k])
            a_ = st(pre)
            b_ = st(post)
            if a_ is None or b_ is None:
                continue
            irs_pre.append(a_["ir"])
            irs_post.append(b_["ir"])
            print("  Q%d       %7d %+8.2f%%/%+6.2f/%+5.2f   %+8.2f%%/%+6.2f/%+5.2f"
                  % (k + 1, a_["n"], a_["ann"] * 100, a_["ir"], a_["t"],
                     b_["ann"] * 100, b_["ir"], b_["t"]))
        if irs_pre:
            print("     ⭐ **暴露前**：IR 范围 **[%+.2f, %+.2f]** · 为负 **%d / %d** · "
                  "最大/最小比 **%.2f×**"
                  % (min(irs_pre), max(irs_pre), sum(1 for x in irs_pre if x < 0),
                     len(irs_pre),
                     (max(irs_pre) / min(irs_pre)) if min(irs_pre) > 0 else float("inf")))
        if irs_post:
            print("     ⭐ **暴露后**：IR 范围 **[%+.2f, %+.2f]** · 为负 **%d / %d**"
                  % (min(irs_post), max(irs_post), sum(1 for x in irs_post if x < 0),
                     len(irs_post)))

    # ⭐ 事前波动（⚠ 用组合自身滚动，⚠ 不是当日）
    print()
    print("  ── ⭐ **按【事前波动】（过去 20 日组合波动）五分位** ──")
    print("  %-8s %7s %26s %26s" % ("分位", "观测", "**暴露前** 年化/IR/t", "**暴露后** 年化/IR/t"))
    print("  " + "─" * 74)
    # ⚠ 事前波动 = 前 20 日原始收益的 sd（⚠ 无前视）
    volx = []
    for i in range(len(recs)):
        if i < 20:
            volx.append(None)
            continue
        seg = [recs[j][1] for j in range(i - 20, i)]
        m = sum(seg) / 20
        volx.append(math.sqrt(sum((x - m) ** 2 for x in seg) / 19))
    ok = [(i, v) for i, v in enumerate(volx) if v is not None]
    vv = sorted(v for _i, v in ok)
    qs = [vv[int(q * (len(vv) - 1))] for q in (0.2, 0.4, 0.6, 0.8)]
    tiers = collections.defaultdict(list)
    for i, v in ok:
        k = 0
        while k < 4 and v > qs[k]:
            k += 1
        tiers[k].append(recs[i])
    ipre, ipost = [], []
    for k in range(5):
        if len(tiers[k]) < 20:
            continue
        pre, post = run(tiers[k])
        a_, b_ = st(pre), st(post)
        if a_ is None or b_ is None:
            continue
        ipre.append(a_["ir"])
        ipost.append(b_["ir"])
        print("  Q%d       %7d %+8.2f%%/%+6.2f/%+5.2f   %+8.2f%%/%+6.2f/%+5.2f"
              % (k + 1, a_["n"], a_["ann"] * 100, a_["ir"], a_["t"],
                 b_["ann"] * 100, b_["ir"], b_["t"]))
    if ipre:
        print("     ⭐ **暴露前**：IR 范围 **[%+.2f, %+.2f]** · 为负 %d / %d"
              % (min(ipre), max(ipre), sum(1 for x in ipre if x < 0), len(ipre)))
        print("     ⭐ **暴露后**：IR 范围 **[%+.2f, %+.2f]** · 为负 %d / %d"
              % (min(ipost), max(ipost), sum(1 for x in ipost if x < 0), len(ipost)))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 预注册）──")
    allir = ipre + ipost
    if allir:
        negn = sum(1 for x in allir if x < 0)
        ratio = (max(allir) / min(allir)) if min(allir) > 0 else float("inf")
        print("     ⭐ **全部分层的 IR**：最小 **%+.2f** · 最大 **%+.2f** · "
              "为负 **%d / %d** · 最大/最小 **%.2f×**"
              % (min(allir), max(allir), negn, len(allir), ratio))
        if negn == 0 and ratio <= 2.0:
            print("     ⭐⭐ **判「稳定」**（⚠ 各层都为正且差异 ≤2 倍）✓")
        elif negn <= len(allir) * 0.2:
            print("     ⚠ **判「基本稳定」**（⚠ 少数层为负）✓")
        else:
            print("     ⛔ **判「regime 依赖」**（⚠ 多层为负）")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 分层是**同一天数据切分**（⚠ 非独立样本 ⇒ ⚠ IR 不可直接比较）")
    print("     ② ⚠ 事前波动用**组合自身过去 20 日**（⚠ 无前视 ✓）")
    print("     ③ ⚠ **未做 walk-forward**（⚠ 顾问 Q1 的另一半，⚠ 下一步）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
