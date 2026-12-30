# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 日内反转×波动目标：**两台仪器对账**（⚠ 治「同一策略两个数」）。

## 为什么（⚠ 一手发现的矛盾）
⭐ 同一策略「日内反转 × 波动目标 6% · 滑点 2bps」，两个脚本给出的留出段数字**不同**：
  · `futures_cup_voltarget_2seg.py` ⇒ 年化 **+8.30%** / 回撤 5.27% / IR **+1.14**
    （`docs/futures-cup-voltarget-20261008.md` §4）
  · `futures_cup_combo_intra.py`（α=1 = 纯 intra）⇒ 年化 **+9.20%** / 回撤 4.99% / IR **+1.25**
    （`docs/futures-cup-deployable-final-20261008.md` 第三节）
⇒ ⚠ **同一策略、同一口径，年化差 0.9 个百分点、IR 差 0.11**
⇒ ⭐ **一个"可部署"的候选，头条数字取决于你跑哪个脚本 ⇒ 它不可部署** ✓

## 本笔要回答的（⚠ 先量「哪一段」是主因 —— 准则 01）
⭐ 把两脚本的差异**逐条拆开**，一次加一条，量**每一条各贡献多少** ✓
  L0 = voltarget 原样（⚠ 锚点：留出 +8.30 / 5.27 / 1.14 · 训练 +3.10 / 7.22 / 0.47）
  L1 = L0 + 信号集限定为「次日有价」（⚠ z 也在该集上算）
  L2 = L1 + 要求 `hi>lo` 且每品种预热 `i>=61`
  L3 = L2 + 次日收益截断 `|r|<=0.3`（⚠ 该品种**整只剔除**，与 combo_intra 同）
  L4 = L3 + 日范围由 `days[60:]` 改为**全部日**（⚠ combo_intra 原样）
  ⚠ 锚点：**L4 应与 combo_intra α=1 吻合 = 留出 +9.20 / 4.99 / 1.25**

## ⚠ 纪律
⭐ 度量函数**逐字抄自** `futures_cup_voltarget_2seg.py::run`（⛔ 不另写尺子）
⭐ **先复现两个锚点**，对上了才读拆解；对不上就直说对不上 ✓
⭐ 末段附 **逐年 + 滑点敏感性** —— ⚠ `futures-cup-deployable-final` §6 的前两项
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
TGT = 0.06
SLIP = 2.0


def metrics(out):
    """⚠ 逐字抄自 futures_cup_voltarget_2seg.py::run 的统计段（⛔ 不另写尺子）"""
    mu = sum(out) / len(out)
    sd = math.sqrt(sum((x - mu) ** 2 for x in out) / (len(out) - 1))
    nav, peak, mdd = 1.0, 1.0, 0.0
    for x in out:
        nav *= (1 + x)
        peak = max(peak, nav)
        mdd = max(mdd, 1.0 - nav / peak)
    return {"ann": (nav ** (250.0 / len(out)) - 1.0) if nav > 0 else -1.0,
            "sd": sd * ANN, "mdd": min(mdd, 1.0),
            "ir": (mu / sd) * ANN if sd > 0 else 0.0,
            "t": mu / (sd / math.sqrt(len(out))) if sd > 0 else 0.0,
            "n": len(out)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 日内反转×波动目标 —— **两台仪器对账**")
    print("═" * 112)
    print("  品种 **%d** · 交易日 **%d**" % (len(S), len(days)))

    def nxt_of(s, i):
        """⭐ 次日收盘收益（⚠ 与 combo_intra 同：要求 i+1 存在且 p0/p1 非 0）"""
        if i is None or i + 1 >= len(S[s]):
            return None
        p0, p1 = S[s][i][4], S[s][i + 1][4]
        if not p0 or not p1:
            return None
        return p1 / p0 - 1.0

    def build(L):
        """⚠ L0..L4 逐级加条件（⚠ 只加不删，便于量每条的增量贡献）"""
        span = days if L >= 4 else days[60:]
        raw = []
        for d in span:
            sig, nxt = {}, {}
            for s, arr in S.items():
                i = IDX[s].get(d)
                if i is None or i < 1:
                    continue
                if L >= 2:
                    if i < 61 or arr[i][2] is None or arr[i][3] is None or arr[i][2] <= arr[i][3]:
                        continue
                op, cl = arr[i][1], arr[i][4]
                if not op or op <= 0:
                    continue
                it = cl / op - 1.0
                if abs(it) > 0.12:
                    continue
                r = nxt_of(s, i)
                if L >= 1:
                    if r is None:
                        continue
                    if L >= 3 and abs(r) > 0.3:   # ⭐ L3：整只剔除（⚠ 与 combo_intra 同）
                        continue
                    sig[s] = -it
                    nxt[s] = r
                else:
                    sig[s] = -it                # ⚠ L0：不看次日
                    if r is not None:
                        nxt[s] = r
            if len(sig) < 2 * TOPN:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
            if sd <= 1e-12:
                continue
            z = {s: (x - mu) / sd for s, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            w = {s: 1.0 / TOPN for s in order[:TOPN]}
            w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
            if L == 0:                          # ⚠ L0 原样：权重照排、缺次日价就跳
                r, ok = 0.0, False
                for s, wv in w.items():
                    rr = nxt_of(s, IDX[s].get(d))
                    if rr is not None:
                        r += wv * rr
                        ok = True
                if ok:
                    raw.append((d, r))
            else:                               # ⭐ L1+：权重全在「次日有价」集上
                raw.append((d, sum(w[s] * nxt[s] for s in w if s in nxt)))
        return raw

    def run(seg, slip=SLIP):
        """⚠ 逐字抄自 voltarget::run（⚠ 波动估计用**原始**收益 + 含择时换手）"""
        out, hist, levs = [], [], []
        for _d, r in seg:
            if len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                lev = min(3.0, (TGT / ANN) / s) if s > 1e-9 else 1.0
            else:
                lev = 1.0
            prev = levs[-1] if levs else lev
            out.append(r * lev - abs(lev - prev) * 2 * (FEE + slip) / 10000.0)
            levs.append(lev)
            hist.append(r)
        m = metrics(out)
        m["lev"] = sum(levs) / len(levs)
        return m

    built, rows_out = {}, {}
    for L in (0, 1, 2, 3, 4):
        raw = build(L)
        built[L] = raw
        rows_out[L] = (run([x for x in raw if x[0] <= TRAIN_END]),
                       run([x for x in raw if x[0] > TRAIN_END]))

    print()
    print("  ── ⭐ 逐级拆解（⚠ 目标波动 6% · 滑点 2bps）──")
    print("  %-5s %-34s %-34s" % ("级", "训练段 年化/回撤/IR（n）", "留出段 年化/回撤/IR（n）"))
    print("  " + "─" * 92)
    for L in (0, 1, 2, 3, 4):
        a_, b_ = rows_out[L]
        print("  L%-4d %+7.2f%%/%5.2f%%/%+5.2f (%-5d)  %+7.2f%%/%5.2f%%/%+5.2f (%-5d)"
              % (L, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"], a_["n"],
                 b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], b_["n"]))

    print()
    print("  ── ⭐ 锚点核对（⚠ 对不上就直说）──")
    print("     voltarget 文档 §4 记：训练 +3.10 / 7.22 / +0.47 · 留出 +8.30 / 5.27 / +1.14")
    a0, b0 = rows_out[0]
    print("     本器 L0        ：训练 %+5.2f / %5.2f / %+5.2f · 留出 %+5.2f / %5.2f / %+5.2f"
          % (a0["ann"] * 100, a0["mdd"] * 100, a0["ir"], b0["ann"] * 100, b0["mdd"] * 100, b0["ir"]))
    print("     deployable 文档 记：训练 +4.28 / 6.77 / +0.65 · 留出 +9.20 / 4.99 / +1.25")
    a4, b4 = rows_out[4]
    print("     本器 L4        ：训练 %+5.2f / %5.2f / %+5.2f · 留出 %+5.2f / %5.2f / %+5.2f"
          % (a4["ann"] * 100, a4["mdd"] * 100, a4["ir"], b4["ann"] * 100, b4["mdd"] * 100, b4["ir"]))

    print()
    print("  ── ⭐ 逐条差异的**增量贡献**（⚠ 相邻级相减，⚠ 留出段）──")
    print("  %-46s %12s %16s" % ("本级新增的条件", "Δ留出IR", "Δ留出年化(bp)"))
    print("  " + "─" * 76)
    lab = {1: "L1 信号集限定为「次日有价」（z 同步）",
           2: "L2 + 要求 hi>lo 且每品种预热 i>=61",
           3: "L3 + 次日收益 |r|>0.3 整只剔除",
           4: "L4 + 日范围 days[60:] → 全部日"}
    prev = None
    for L in (0, 1, 2, 3, 4):
        b_ = rows_out[L][1]
        if prev is not None:
            print("  %-46s %+12.3f %+16.1f"
                  % (lab[L], b_["ir"] - prev["ir"], (b_["ann"] - prev["ann"]) * 10000))
        prev = b_

    print()
    print("  ── ⭐ 留出可用日数（⚠ 逐级）──")
    print("     " + " · ".join("L%d=%d" % (L, len([x for x in built[L] if x[0] > TRAIN_END]))
                              for L in (0, 1, 2, 3, 4)))

    # ⭐ 口径定案：L4 与 combo_intra 同 ⇒ 后续一律用它
    print()
    print("  ── ⭐⭐ 逐年（⚠ 口径 = L4；⚠ 训练/留出都列）──")
    CANON = built[4]
    yrs = sorted({d[:4] for d, _ in CANON})
    print("  %-6s %-6s %24s" % ("年", "段", "年化 / 回撤 / IR (n)"))
    print("  " + "─" * 46)
    pos = 0
    for y in yrs:
        seg = [x for x in CANON if x[0][:4] == y]
        tag = "训练" if y <= "2023" else "留出"
        if len(seg) < 60:
            print("  %-6s %-6s  ⚠ 日数 %d < 60 ⇒ 跳过" % (y, tag, len(seg)))
            continue
        m = run(seg)
        if m["ann"] > 0:
            pos += 1
        print("  %-6s %-6s %+8.2f%% / %5.2f%% / %+5.2f (%d)%s"
              % (y, tag, m["ann"] * 100, m["mdd"] * 100, m["ir"], m["n"],
                 "" if m["ann"] > 0 else "   ⛔ 负"))
    print("     ⭐ 年化为正的年份 = **%d / %d**" % (pos, len([y for y in yrs
                                                            if len([x for x in CANON if x[0][:4] == y]) >= 60])))

    print()
    print("  ── ⭐ 滑点敏感性（⚠ 口径 = L4）──")
    print("  %-9s %24s %24s" % ("滑点(bps)", "训练 年化/回撤/IR", "留出 年化/回撤/IR"))
    print("  " + "─" * 60)
    tr4 = [x for x in CANON if x[0] <= TRAIN_END]
    ho4 = [x for x in CANON if x[0] > TRAIN_END]
    for sl in (0.0, 2.0, 4.0, 6.0, 8.0, 10.0):
        a_, b_ = run(tr4, sl), run(ho4, sl)
        print("  %-9.1f %+9.2f%% / %5.2f%% / %+5.2f   %+9.2f%% / %5.2f%% / %+5.2f"
              % (sl, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"],
                 b_["ann"] * 100, b_["mdd"] * 100, b_["ir"]))
    print("     平均暴露 = %.3f" % b4["lev"])
    print()
    print("  ⚠ 边界（照实）：① 度量函数抄自 voltarget::run · ② 每品种预热在 L2 才统一 · "
          "③ ⛔ 本器不下活/死结论（本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
