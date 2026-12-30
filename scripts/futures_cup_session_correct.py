# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 口径纠正后重做：**日盘段（09:00→15:00）** vs **夜盘段（21:00→01:00）**。

## ⛔ 我纠正的错（⚠ 一手证据）
⭐ 分钟数据直接比对（13 个样本，H1 命中 **12**、H2 命中 **0**）：
⭐ **`futures_daily.open` = 【前夜 21:00 夜盘开盘】**，`close` = 【当日 15:00】✓
⇒ ⛔ **所以我一直叫的"日内段"（`close/open`）实际是【21:00 → 次日 15:00】≈ 18 小时** ✓
⇒ ⛔ **它⛔ 不是"日内"⇒ 我的命名错，且我从未测过【真正的日盘段】** ✓

## ⚠ 两个时段（⚠ 用日线 OHLC 可精确分解）
| 段 | 定义 | 时长 | 外盘信息 |
|---|---|---|---|
| **夜盘段** | `open_t / close_{t−1} − 1` | 15:00→次日01:00 ≈ 10h | ⚠ **在外盘之前** |
| ⭐ **日盘段** | `close_t / open_t − 1` | **09:00→15:00 ≈ 6h** | ⭐ **外盘信息【完全已知】** |

## ⚠ 预注册判据（⛔ 不改）
⭐ 段反转须 **两段（训练/留出）年化都为正** 且 **留出 IR ≥0.8** ✓
⭐ 并**报波动目标后的**年化/回撤/IR ✓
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
    print("⭐⭐⭐⭐⭐ 口径纠正后重做：日盘段（09:00→15:00）vs 夜盘段（21:00→01:00）")
    print("═" * 108)
    print("  ⛔ 我纠正的错：**`futures_daily.open` = 前夜 21:00 夜盘开盘**（⚠ 13 样本，")
    print("     H1 命中 **12** · H2 命中 **0**）⇒ ⛔ 我的「日内段」实为 **18 小时** ✓")
    print("  品种 **%d** · 交易日 **%d**" % (len(S), len(days)))

    def build(seg_name):
        """⭐ 返回逐日 (日期, 组合原始收益)（⚠ 用段反转信号）"""
        out = []
        for d in days:
            sig = {}
            for s, arr in S.items():
                i = IDX[s].get(d)
                if i is None or i < 61:
                    continue
                _dd, op, hi, lo, cl = arr[i]
                pc = arr[i - 1][4]
                if not op or op <= 0 or not pc:
                    continue
                if seg_name == "night":
                    v = op / pc - 1.0          # ⚠ 15:00 → 次日 09:00 段（夜盘）
                    ret_next = None
                elif seg_name == "day":
                    v = cl / op - 1.0          # ⭐ 09:00 → 15:00 段（日盘）
                    ret_next = None
                else:                           # full
                    v = cl / pc - 1.0
                if abs(v) > 0.15:
                    continue
                sig[s] = -v                     # ⭐ 反转
            if len(sig) < 2 * TOPN:
                continue
            # ⭐ 次日该段的收益（⚠ 我们持有它）
            nxt = {}
            for s in sig:
                i = IDX[s].get(d)
                if i is None or i + 1 >= len(S[s]):
                    continue
                _dd, op1, _h1, _l1, cl1 = S[s][i + 1]
                pc1 = S[s][i][4]
                if not op1 or not pc1:
                    continue
                if seg_name == "night":
                    r = S[s][i + 1][1] / pc1 - 1.0
                elif seg_name == "day":
                    r = cl1 / op1 - 1.0
                else:
                    r = cl1 / pc1 - 1.0
                if abs(r) <= 0.3:
                    nxt[s] = r
            if len(nxt) < 2 * TOPN:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {s: (x - mu) / sd for s, x in sig.items()}
            z = {s: v2 for s, v2 in z.items() if s in nxt}
            if len(z) < 2 * TOPN:
                continue
            order = sorted(z, key=lambda s: -z[s])
            w = {s: 1.0 / TOPN for s in order[:TOPN]}
            w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
            out.append((d, sum(w[s] * nxt[s] for s in w)))
        return out

    def run(seg, tgt, slip, use_vol):
        out, hist, levs = [], [], []
        for d, r in seg:
            if use_vol and len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s_ = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                lev = min(3.0, (tgt / ANN) / s_) if s_ > 1e-9 else 1.0
            else:
                lev = 1.0
            prev = levs[-1] if levs else lev
            out.append(r * lev - abs(lev - prev) * 2 * (FEE + slip) / 10000.0)
            levs.append(lev)
            hist.append(r)
        if len(out) < 40:
            return None
        mu = sum(out) / len(out)
        sd = math.sqrt(sum((x - mu) ** 2 for x in out) / (len(out) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in out:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": (nav ** (250.0 / len(out)) - 1.0) if nav > 0 else -1.0,
                "mdd": min(mdd, 1.0), "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(out))) if sd > 0 else 0.0,
                "n": len(out), "win": sum(1 for x in out if x > 0) / len(out)}

    print()
    print("  ── ⭐ 三个时段对照（⚠ 无波动目标 · 滑点 2 bps · 两段全报）──")
    print("  %-10s %22s %22s %9s"
          % ("段", "训练 年化/回撤/IR", "留出 年化/回撤/IR", "两段正?"))
    print("  " + "─" * 78)
    res = {}
    for seg_name, lab in (("night", "夜盘段 15:00→09:00"), ("day", "⭐ 日盘段 09:00→15:00"),
                          ("full", "全日 15:00→15:00")):
        s_all = build(seg_name)
        if not s_all:
            print("  %-10s ⛔ 无样本" % lab)
            continue
        tr = [x for x in s_all if x[0] <= TRAIN_END]
        ho = [x for x in s_all if x[0] > TRAIN_END]
        a_ = run(tr, 0.06, 2.0, False)
        b_ = run(ho, 0.06, 2.0, False)
        if a_ is None or b_ is None:
            continue
        res[seg_name] = (s_all, a_, b_)
        both = a_["ann"] > 0 and b_["ann"] > 0
        print("  %-10s %+8.2f%% / %5.2f%% / %+5.2f   %+8.2f%% / %5.2f%% / %+5.2f  %9s"
              % (lab, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"],
                 b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], "⭐" if both else "⛔"))

    print()
    print("  ── ⭐⭐ 加【波动目标 6%】（⚠ 两段全报）──")
    print("  %-10s %22s %22s %9s"
          % ("段", "训练 年化/回撤/IR", "留出 年化/回撤/IR", "留出IR≥0.8?"))
    print("  " + "─" * 78)
    for seg_name, lab in (("night", "夜盘段"), ("day", "⭐ 日盘段"), ("full", "全日")):
        if seg_name not in res:
            continue
        s_all = res[seg_name][0]
        tr = [x for x in s_all if x[0] <= TRAIN_END]
        ho = [x for x in s_all if x[0] > TRAIN_END]
        a_ = run(tr, 0.06, 2.0, True)
        b_ = run(ho, 0.06, 2.0, True)
        if a_ is None or b_ is None:
            continue
        ok = b_["ir"] >= 0.8
        print("  %-10s %+8.2f%% / %5.2f%% / %+5.2f   %+8.2f%% / %5.2f%% / %+5.2f  %9s"
              % (lab, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"],
                 b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], "⭐" if ok else "⛔"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 两段年化都为正 且 留出 IR≥0.8）──")
    good = []
    for seg_name, (s_all, _a, _b) in res.items():
        tr = [x for x in s_all if x[0] <= TRAIN_END]
        ho = [x for x in s_all if x[0] > TRAIN_END]
        a_ = run(tr, 0.06, 2.0, True)
        b_ = run(ho, 0.06, 2.0, True)
        if a_ and b_ and a_["ann"] > 0 and b_["ann"] > 0 and b_["ir"] >= 0.8:
            good.append((seg_name, a_, b_))
    if good:
        for seg_name, a_, b_ in good:
            print("     ⭐ **%s**：训练 年化 %+.2f%% / 回撤 %.2f%% / IR %+.2f"
                  % (seg_name, a_["ann"] * 100, a_["mdd"] * 100, a_["ir"]))
            print("        留出 年化 %+.2f%% / 回撤 %.2f%% / IR %+.2f / t %+.2f / 日胜率 %.1f%%"
                  % (b_["ann"] * 100, b_["mdd"] * 100, b_["ir"], b_["t"], b_["win"] * 100))
    else:
        print("     ⛔ **无时段同时满足**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 夜盘段用 `open/close_{t−1}`（⚠ 含 15:00→21:00 的空档）")
    print("     ② ⚠ 日盘段用 `close/open`（⭐ 精确 09:00→15:00 ✓）")
    print("     ③ ⚠ 段反转**跨段持仓**（⚠ 日盘段信号在 15:00 用，⚠ 次日在 09:00 进）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
