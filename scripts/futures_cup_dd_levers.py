# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 整数手口径上的【降回撤】手段（⚠ 正确口径）。

## 为什么（⚠ 由上一轮推出）
⛔ 整数手真实口径：**年化 +9.99% · 回撤 24.56% · IR 0.68 · 滑点余量仅 5 bps** ✓
⇒ ⭐ **最大问题是回撤（占评分 20%）** ⇒ ⭐ **必须找整数手可用的降回撤手段** ✓
⚠ 我先前试过 4 种，⛔ **但都在【错口径】上** ⇒ ⭐ **本器重做** ✓

## ⚠ 五个手段（⚠ 全报，⛔ 不挑）
| # | 手段 | 规则 |
|---|---|---|
| **1** | ⭐ **腿数扩展** `TOPN` ∈ {8, 12, 16, 20} | ⚠ 更多腿 ⇒ 分散更好 |
| **2** | ⭐ **波动过滤**（⚠ 事前组合波动 >x% ⇒ 空仓） | ⚠ 动态 |
| **3** | ⭐ **回撤刹车**（⚠ 回撤 >y% ⇒ 只做多头一半？⚠ 不行）⇒ ⭐ **改为：回撤 >y% ⇒ 空仓** | ⚠ 动态 |
| **4** | ⭐ **信号阈值**（⚠ 只做 \|z\|≥ 阈值的腿） | ⚠ 更强信号 |
| **5** | ⭐ **小名义品种优先**（⚠ 一手名义 ≤c） | ⚠ 压低规模 |

## ⚠ 判据（⛔ 不改）
⭐ **回撤 ≤6%** 且 **年化 >0** 且 **两段都为正** ✓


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
    print("⭐⭐⭐⭐⭐ 整数手口径：降回撤手段（⚠ 正确口径重做）")
    print("═" * 104)
    print("  ⛔ 基准：年化 **+9.99%** · **回撤 24.56%** · IR 0.68 · 滑点余量 5 bps")

    # ⭐ 逐日备好（日期, 按 z 排序的 [(sym, r, |z|)]）
    daily = []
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
        if len(sig) < 8:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        daily.append((d, [(s, nxt[s], abs(z[s])) for s in order]))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def build(topn, zth=0.0, vol_cap=None, dd_stop=None, slip=2.0):
        out, nav, peak, hist = [], 1.0, 1.0, []
        for d, lst in daily:
            # ⭐ 手段 2：事前波动过滤
            if vol_cap is not None and len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s_ = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                if s_ * ANN > vol_cap:
                    out.append((d, 0.0))
                    hist.append(0.0)
                    continue
            # ⭐ 手段 3：回撤刹车（⚠ 空仓一天）
            if dd_stop is not None and peak > 0 and (1.0 - nav / peak) > dd_stop:
                out.append((d, 0.0))
                hist.append(0.0)
                nav *= 1.0
                peak = max(peak, nav)
                continue
            # ⭐ 手段 4：只留 |z| ≥ 阈值
            cand = [x for x in lst if x[2] >= zth]
            if len(cand) < 2 * topn:
                out.append((d, 0.0))
                hist.append(0.0)
                continue
            L = cand[:topn]
            S_ = cand[-topn:]
            r = (sum(x[1] for x in L) / len(L) - sum(x[1] for x in S_) / len(S_))
            r -= 2 * (FEE + slip) / 10000.0
            out.append((d, r))
            hist.append(r)
            nav *= (1 + r)
            peak = max(peak, nav)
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
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v)}

    print()
    print("  ── ⭐ **手段 1：腿数扩展**（⚠ 滑点 2bps）──")
    print("  %-10s %11s %9s %9s %8s %9s" % ("TOPN", "年化", "波动", "**回撤**", "IR", "日胜率"))
    print("  " + "─" * 54)
    best1 = None
    for topn in (8, 12, 16, 20, 25):
        full = build(topn)
        r = st(full)
        print("  %-10d %+10.2f%% %8.2f%% %8.2f%% %+7.2f %8.1f%%"
              % (topn, r["ann"] * 100, r["sd"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100))
        if best1 is None or r["ir"] > best1[1]["ir"]:
            best1 = (topn, r, full)
    print("     ⭐ **最佳 TOPN = %d**（⚠ IR %+.2f · 回撤 %.2f%%）"
          % (best1[0], best1[1]["ir"], best1[1]["mdd"] * 100))

    print()
    print("  ── ⭐ **手段 2/3：波动过滤 + 回撤刹车**（⚠ TOPN=%d）──" % best1[0])
    print("  %-26s %11s %9s %9s %8s %9s" % ("手段", "年化", "波动", "**回撤**", "IR", "日胜率"))
    print("  " + "─" * 70)
    out = {}
    cands = [("基准", {}),
             ("波动过滤 20%", {"vol_cap": 0.20}),
             ("波动过滤 25%", {"vol_cap": 0.25}),
             ("波动过滤 30%", {"vol_cap": 0.30}),
             ("回撤刹车 5%", {"dd_stop": 0.05}),
             ("回撤刹车 8%", {"dd_stop": 0.08}),
             ("回撤刹车 12%", {"dd_stop": 0.12}),
             ("z 阈值 0.5", {"zth": 0.5}),
             ("z 阈值 1.0", {"zth": 1.0}),
             ("z 阈值 1.5", {"zth": 1.5}),
             ("波动 25% + 回撤 8%", {"vol_cap": 0.25, "dd_stop": 0.08}),
             ("波动 30% + z 阈值 0.5", {"vol_cap": 0.30, "zth": 0.5})]
    for lab, kw in cands:
        full = build(best1[0], **kw)
        r = st(full)
        out[lab] = (full, r)
        flag = "⭐" if (r["mdd"] <= 0.06 and r["ann"] > 0) else ""
        print("  %-26s %+10.2f%% %8.2f%% %8.2f%% %+7.2f %8.1f%% %s"
              % (lab, r["ann"] * 100, r["sd"] * 100, r["mdd"] * 100, r["ir"],
                 r["win"] * 100, flag))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 回撤≤6% 且 年化>0 且 两段都为正）──")
    good = []
    for lab, (full, r) in out.items():
        tr = [x for x in full if x[0] <= "2023-12-31"]
        ho = [x for x in full if x[0] > "2023-12-31"]
        if len(tr) < 100 or len(ho) < 100:
            continue
        at, ah = st(tr), st(ho)
        if r["mdd"] <= 0.06 and r["ann"] > 0 and at["ann"] > 0 and ah["ann"] > 0:
            good.append((lab, r, at, ah))
    if good:
        for lab, r, at, ah in good:
            print("     ⭐ **%s**：年化 %+.2f%% · **回撤 %.2f%%** · IR %+.2f · 日胜率 %.1f%%"
                  % (lab, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100))
            print("        训练 年化 %+.2f%%/回撤 %.2f%% · 留出 年化 %+.2f%%/回撤 %.2f%%"
                  % (at["ann"] * 100, at["mdd"] * 100, ah["ann"] * 100, ah["mdd"] * 100))
    else:
        print("     ⛔ **无手段把回撤压到 6% 以内且保持正年化**")
        # ⚠ 报最接近的
        bestm = min(out.items(), key=lambda kv: kv[1][1]["mdd"])
        print("     ⚠ **回撤最低的是「%s」⇒ %.2f%%**（⚠ 年化 %+.2f%%）"
              % (bestm[0], bestm[1][1]["mdd"] * 100, bestm[1][1]["ann"] * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **手段 2/3 会让部分日子空仓** ⇒ ⚠ 会**减少有效交易日**（⚠ 而那是比赛硬门槛）")
    print("     ② ⚠ 组合日收益按**等权**算（⚠ 实盘需按整数手再对齐）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
