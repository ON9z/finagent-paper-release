# -*- coding: utf-8 -*-
"""⭐⭐⭐ 多信号组合 + 风险层 —— 回答「Calmar 能不能从 0.69 提上去（⇒ 收益 ×3）」。

## 这是本任务线的【决策核心】，⚠ 三条纪律先写在前面（⛔ 违反即作废）
1. ⭐ **训练 / 留出分开**，权重**只在训练段学**，⚠ 留出段**只看不动手** ✓
2. ⭐ **相关性已先查**（`futures_cup_signal_corr.py`）：`ma_gap ~ rev_20` ρ=**−0.794** 是马甲
   ⇒ ⛔ **同族只保留一个**，否则组合只放大同一风险 ✓
3. ⭐ **不回头改权重凑留出段** —— ⚠ 留出段不成立就**如实否证** ✓

## 两层结构（⚠ 用户点名「排列组合权重」，这是它的正解形状）
**① 信号层**：若干弱信号 → 横截面百分位 → 加权合成一个分数
**② 风险层**（⭐ 真正的杠杆，见 `futures-cup-objective-pivot-20261007.md`）：
   - **波动率目标**：仓位 = 目标波动 ÷ 组合实现波动
   - **回撤刹车**：组合回撤 > 预算×X ⇒ 整体降杠杆（⛔ 不是清仓 —— 要保"有效交易日"）

## 用法
    python -X utf8 scripts/futures_cup_combo.py
    python -X utf8 scripts/futures_cup_combo.py --train-end 2024-06-30 --dd-brake 0.5
"""
from __future__ import annotations

import argparse
import csv
import itertools
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"

# ⚠ 同族只留一个（⭐ 依据 = 相关性矩阵：ma_gap~rev_20 ρ=-0.794 ⇒ 是马甲）
FAMS = ["mom_12_1", "mom_3_1", "rev_5", "oi_chg", "vol_z", "atr_pct", "brk_20"]


def build(since: str):
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    gp = ROOT / "logs" / "futures_gap_flags.csv"
    if gp.exists():
        for r in csv.DictReader(open(gp, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi "
        "FROM futures_daily WHERE trade_date>=? ORDER BY symbol, trade_date", (since,)))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))

    raw: dict[str, dict[str, dict[str, float]]] = {f: {} for f in FAMS}
    for sym, s in S.items():
        if len(s) < 260:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(260, len(s) - 1):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            vals = {
                "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                "mom_3_1": cl[i - 21] / cl[i - 63] - 1.0 if cl[i - 63] else 0.0,
                "rev_5": -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                "oi_chg": (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
                "vol_z": vz,
                "atr_pct": -atr,
                "brk_20": 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
            }
            for f, v in vals.items():
                raw[f].setdefault(d, {})[sym] = v

    # 横截面百分位
    rank: dict[str, dict[str, dict[str, float]]] = {f: {} for f in FAMS}
    for f, byd in raw.items():
        for d, m in byd.items():
            if len(m) < 10:
                continue
            order = sorted(m.items(), key=lambda kv: kv[1])
            n = len(order)
            for r, (sym, _v) in enumerate(order):
                rank[f].setdefault(d, {})[sym] = r / (n - 1.0)
    return S, rank


def run(S, rank, weights: dict, dates: list, hold: int,
        target_vol: float, dd_brake: float, cost_bps: float) -> dict:
    """按给定权重跑组合，返回净值/回撤序列。"""
    nav, peak, maxdd = 1.0, 1.0, 0.0
    daily, levs = [], []
    cur: dict[str, int] = {}
    for k, d in enumerate(dates[:-1]):
        # 合成分数
        sc: dict[str, float] = {}
        for f, w in weights.items():
            if abs(w) < 1e-9:
                continue
            for sym, v in rank[f].get(d, {}).items():
                sc[sym] = sc.get(sym, 0.0) + w * v
        if not sc:
            daily.append(0.0)
            continue
        top = sorted(sc.items(), key=lambda kv: -kv[1])[:hold]
        # ⭐ 风险层：波动率目标（用过去 20 日组合波动的粗略代理 = 成分平均 ATR%）
        #   ⚠ 简化实现：用「上一段的日收益波动」做目标化，并如实标注
        hist = daily[-20:]
        if len(hist) >= 10:
            mu = sum(hist) / len(hist)
            sd = math.sqrt(sum((x - mu) ** 2 for x in hist) / (len(hist) - 1))
        else:
            sd = 0.01
        lev = (target_vol / 250.0 ** 0.5) / sd if sd > 0 else 1.0
        lev = max(0.1, min(lev, 3.0))
        # ⭐ 回撤刹车
        dd_now = 1.0 - nav / peak
        if dd_now > dd_brake * 0.06:
            lev *= 0.5
        levs.append(lev)
        # 当日组合收益
        d1 = dates[k + 1]
        pnl = 0.0
        n_pos = 0
        for sym, _s in top:
            s = S[sym]
            pr = [x for x in s if x[0] in (d, d1)]
            if len(pr) < 2:
                continue
            pnl += (pr[1][3] / pr[0][3] - 1.0)
            n_pos += 1
        if n_pos:
            pnl /= n_pos
        cost = (cost_bps / 10000.0) * 2 * (n_pos / max(hold, 1))
        r = lev * pnl - cost
        daily.append(r)
        nav *= (1.0 + r)
        peak = max(peak, nav)
        maxdd = max(maxdd, 1.0 - nav / peak)
    yrs = len(daily) / 250.0
    ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
    mu = sum(daily) / max(len(daily), 1)
    sd = math.sqrt(sum((x - mu) ** 2 for x in daily) / max(len(daily) - 1, 1))
    return {"nav": nav, "ann": ann, "maxdd": maxdd, "t": (mu / (sd / math.sqrt(len(daily)))
            if sd > 0 else 0.0), "n_days": len(daily), "lev_mean": sum(levs) / max(len(levs), 1)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--hold", type=int, default=20, help="持仓品种数")
    ap.add_argument("--target-vol", type=float, default=0.10, help="目标年化波动")
    ap.add_argument("--dd-brake", type=float, default=0.5, help="回撤刹车的预算比例")
    ap.add_argument("--cost-bps", type=float, default=0.0)
    ap.add_argument("--grid", action="store_true", help="在【训练段】上网格搜权重")
    a = ap.parse_args()

    S, rank = build("2021-01-01")
    dates = sorted({x[0] for s in S.values() for x in s})
    tr_dates = [d for d in dates if d <= a.train_end]
    ho_dates = [d for d in dates if d >= a.train_end]
    print("⭐ 多信号组合 + 风险层（⚠ 训练/留出分离）")
    print("═" * 78)
    print("  训练段 %s → %s（%d 日）· 留出段 %s → %s（%d 日）"
          % (tr_dates[0], tr_dates[-1], len(tr_dates), ho_dates[0], ho_dates[-1], len(ho_dates)))
    print("  族 = %s（⚠ 同族只留一个：ma_gap 与 rev_20 相关 −0.794 已剔除）" % "、".join(FAMS))
    print()

    # ① 单族基线（训练段）
    print("  ── ① 单族基线（训练段，等权单族）──")
    for f in FAMS:
        r = run(S, rank, {f: 1.0}, tr_dates, a.hold, a.target_vol, a.dd_brake, a.cost_bps)
        cal = r["ann"] / r["maxdd"] if r["maxdd"] > 0 else 0.0
        print("     %-10s 年化 %+6.2f%%  回撤 %5.2f%%  **Calmar %+.2f**  t %+.2f"
              % (f, r["ann"] * 100, r["maxdd"] * 100, cal, r["t"]))
    print()

    # ② 组合（等权全族）—— 训练段
    eq = {f: 1.0 / len(FAMS) for f in FAMS}
    r_tr = run(S, rank, eq, tr_dates, a.hold, a.target_vol, a.dd_brake, a.cost_bps)
    print("  ── ② 等权全族组合 ──")
    print("     训练段：年化 %+.2f%% · 回撤 %.2f%% · **Calmar %+.2f** · t %+.2f"
          % (r_tr["ann"] * 100, r_tr["maxdd"] * 100,
             r_tr["ann"] / r_tr["maxdd"] if r_tr["maxdd"] else 0, r_tr["t"]))

    if a.grid:
        # ⭐ 只在训练段搜（⚠ 留出段一次都不碰）
        best, best_cal = None, -9e9
        for signs in itertools.product([0, 1, -1], repeat=len(FAMS)):
            if all(x == 0 for x in signs):
                continue
            w = {f: s / sum(abs(x) for x in signs) for f, s in zip(FAMS, signs)}
            rr = run(S, rank, w, tr_dates, a.hold, a.target_vol, a.dd_brake, a.cost_bps)
            cal = rr["ann"] / rr["maxdd"] if rr["maxdd"] > 0 else -9e9
            if cal > best_cal:
                best, best_cal = w, cal
        print("\n  ── ③ 权重网格（⚠ **只在训练段**搜）──")
        print("     最优权重：" + " · ".join("%s %+.2f" % (f, v) for f, v in best.items() if abs(v) > 1e-9))
        print("     训练段 Calmar = %+.2f" % best_cal)
        w = best
    else:
        w = eq

    # ④ 留出段（⚠ 只看一次）
    r_ho = run(S, rank, w, ho_dates, a.hold, a.target_vol, a.dd_brake, a.cost_bps)
    print("\n  ── ④ ⭐⭐⭐ **留出段**（权重不动，只看）──")
    print("     年化 %+.2f%% · 回撤 %.2f%% · **Calmar %+.2f** · t %+.2f · 平均杠杆 %.2f"
          % (r_ho["ann"] * 100, r_ho["maxdd"] * 100,
             r_ho["ann"] / r_ho["maxdd"] if r_ho["maxdd"] else 0, r_ho["t"], r_ho["lev_mean"]))
    print()
    print("  ⭐ 判据（⚠ 先写下来，⛔ 不事后改）：")
    print("     · 留出段 Calmar ≥ 0.69（= F2 基线）⇒ ⭐ 组合**没有增量**")
    print("     · 留出段 Calmar ≥ 2.07 ⇒ ⭐ **收益可翻三倍**（0.69→2.07）")
    print("     · 留出段 Calmar < 0.69 ⇒ ⛔ **组合是过拟合** ⇒ 回到最简单那个 ✓")
    print("\n  ⚠ 三条边界：① 波动率目标用过去 20 日**日收益**波动（⚠ 简化）")
    print("     ② 成本默认 0（可 --cost-bps）③ 主连未复权、换月伪跳空日不出信号")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
