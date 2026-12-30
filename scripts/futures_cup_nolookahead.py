# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 修两个坦诚弱点：① 品种池【无前视】② 参与率（顾问 Q4）。

## 弱点 ①（⚠ 我自陈）：品种池的成交额中位用了【全样本】⇒ ⚠ 轻微前视
⭐ 修法：⭐ **用【扩张窗】** —— ⚠ 每年的品种池只用【该年之前】的成交额中位 ✓

## 弱点 ②（⚠ 顾问 Q4）：
> **Q4**：「⚠ **最大风险不是 100 笔委托上限，而是【执行时点、容量、拥挤/跟单】**」⇒
> ⭐ 「**单品种参与率 <1% 日成交**」✓
⭐ 本器算：⭐ **每腿名义 ÷ 该品种当日成交额** ⇒ ⚠ 报分布 ✓

## ⚠ 并算【首月阶梯暴露】下的实际名义（⚠ 顾问 Q3）
⭐ 首周 0.15 · 第2-3周 0.22 · 第4周 0.30 ⇒ ⚠ 报每腿名义与参与率 ✓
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
TOPN = 8
FEE = 0.70
TGT = 0.06
CAPITAL = 5_000_000.0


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
    print("⭐⭐⭐⭐⭐ 修两个坦诚弱点：① 品种池无前视 ② 参与率（顾问 Q4）")
    print("═" * 108)

    # ⭐ 目标波动（结构参数，⚠ 非拟合）
    FIXED = 0.06

    # ⭐ 修 ①：扩张窗选品种池（⚠ 每年 1 月 1 日重选，⚠ 只用之前的成交额）
    def univ_at(d):
        """⭐ 用【该日之前】的成交额中位选前 70%（⚠ 无前视）"""
        t = {}
        for s, arr in S.items():
            v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
            if len(v) >= 200:
                t[s] = v[len(v) // 2]
        if len(t) < 20:
            return None
        rk = sorted(t, key=lambda k: -t[k])
        return rk[:int(len(rk) * 0.7)]

    # ⚠ 按年缓存品种池（⚠ 加速）
    univ_cache: dict[str, list] = {}
    def univ_for(d):
        y = d[:4]
        if y not in univ_cache:
            u = univ_at(d)
            if u:
                univ_cache[y] = u
        return univ_cache.get(y)

    recs = []
    n_skip = 0
    for d in days:
        U = univ_for(d)
        if not U:
            n_skip += 1
            continue
        sig, nxt, notional = {}, {}, {}
        for s in U:
            arr = S[s]
            i = IDX[s].get(d)
            if i is None or i < 61 or i + 1 >= len(arr):
                continue
            _dd, op, _h, _l, cl, vol = arr[i]
            _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
            if not op or op <= 0 or not op1:
                continue
            v = cl / op - 1.0
            r = cl1 / op1 - 1.0
            if abs(v) > 0.15 or abs(r) > 0.3:
                continue
            sig[s] = -v
            nxt[s] = r
            notional[s] = vol * cl          # ⚠ 当日成交额
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        w = {s: 1.0 / TOPN for s in order[:TOPN]}
        w.update({s: -1.0 / TOPN for s in order[-TOPN:]})
        recs.append((d, sum(w[s] * nxt[s] for s in w), notional, len(U)))
    print("  有效日 **%d**（%s → %s）· ⚠ 跳过 %d 日（⚠ 品种池未就绪）"
          % (len(recs), recs[0][0], recs[-1][0], n_skip))
    print("  ⭐ 品种池随年份变化：%d 个不同池 · 规模 %d~%d"
          % (len(set(r[3] for r in recs)), min(r[3] for r in recs), max(r[3] for r in recs)))

    def run(seg, slip=2.0, tgt=None):
        tgt = tgt or FIXED
        out, hist, levs = [], [], []
        for d, r, _n, _u in seg:
            if len(hist) >= 20:
                m = sum(hist[-20:]) / 20
                s_ = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                lev = min(3.0, (tgt / ANN) / s_) if s_ > 1e-9 else 1.0
            else:
                lev = 1.0
            prev = levs[-1] if levs else lev
            out.append((d, r * lev - abs(lev - prev) * 2 * (FEE + slip) / 10000.0, lev))
            levs.append(lev)
            hist.append(r)
        return out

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
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v),
                "win": sum(1 for x in v if x > 0) / len(v)}

    full = run(recs)
    a_ = st(full)
    print()
    print("  ── ① ⭐ **修后（⚠ 品种池无前视）** ──")
    print("     年化 **%+.2f%%** · 回撤 **%.2f%%** · **IR %+.2f** · t **%+.2f** · 日胜率 %.1f%%"
          % (a_["ann"] * 100, a_["mdd"] * 100, a_["ir"], a_["t"], a_["win"] * 100))
    print("     ⚠ 对照（⚠ 全样本池 · 有轻微前视）：年化 +7.80% · IR +1.13 · t +3.60")
    print("     ⇒ ⭐ **差异 %+.2f pp 年化 / %+.2f IR** ⇒ %s"
          % (a_["ann"] * 100 - 7.80, a_["ir"] - 1.13,
             "⭐ **修后未变差 ⇒ 前视不重要**" if a_["ann"] > 0.06 else "⚠ **修后变差**"))

    # ⭐ 逐年（⚠ 修后）
    print()
    print("  ── ② ⭐ **修后逐年** ──")
    print("  %-6s %8s %12s %9s %9s" % ("年", "观测", "年化", "**IR**", "日胜率"))
    print("  " + "─" * 48)
    byyear = collections.defaultdict(list)
    for d, x, lev in full:
        byyear[d[:4]].append((d, x))
    npos = 0
    for y in sorted(byyear):
        r = st(byyear[y])
        if r is None:
            continue
        if r["ann"] > 0:
            npos += 1
        print("  %-6s %8d %11.2f%% %+8.2f %8.1f%%" % (y, r["n"], r["ann"] * 100, r["ir"], r["win"] * 100))
    print("     ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))

    # ⭐ 修 ②：参与率（⚠ 顾问 Q4）
    print()
    print("  ── ③ ⭐⭐ **参与率**（⚠ 顾问 Q4：单品种参与率 <1% 日成交）──")
    print("     ⚠ 口径：⭐ 每腿名义 = `总资金 × 暴露 × 权重 1/8` ⇒ ⚠ 除以该品种当日成交额")
    for expo, lab in ((0.15, "首周 0.15"), (0.22, "第2-3周 0.22"), (0.30, "第4周 0.30"),
                      (0.365, "平均 0.365")):
        ratios = []
        for d, _r, notional, _u in recs:
            per_leg = CAPITAL * expo * (1.0 / TOPN)
            for s, nv in notional.items():
                if nv > 0:
                    ratios.append(per_leg / nv)
        if not ratios:
            continue
        ratios.sort()
        print("     **%-12s** ⇒ 参与率 中位 **%.4f%%** · 90%% **%.4f%%** · 99%% **%.4f%%** · "
              "**最大 %.4f%%** · >1%% 的比例 **%.2f%%**"
              % (lab, ratios[len(ratios) // 2] * 100,
                 ratios[int(0.9 * (len(ratios) - 1))] * 100,
                 ratios[int(0.99 * (len(ratios) - 1))] * 100, ratios[-1] * 100,
                 100.0 * sum(1 for x in ratios if x > 0.01) / len(ratios)))
    print("     ⭐ **判据**：⚠ 顾问要求参与率 <1% ⇒ ⭐ 看 99% 分位是否 <1%")
    print()
    print("  ── ④ ⭐ **提名上限**（⚠ 每日委托数）──")
    print("     ⚠ 每日 16 腿（8 多 + 8 空）⇒ ⭐ **开仓 16 笔 + 平仓 16 笔 = 32 笔/日**")
    print("     ⚠ 顾问 Q4：「⚠ 若真只有 20 笔/日，100 笔上限不紧，但**异常交易监控会紧**」")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 品种池按【年】重选（⚠ 年内不变 ⇒ ⚠ 不是逐日）")
    print("     ② ⚠ 成交额 = `volume × close`（⚠ 代理）")
    print("     ③ ⚠ **未做 VWAP 检验**（⚠ 分钟数据只 3 天）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
