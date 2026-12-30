# -*- coding: utf-8 -*-
"""⭐⭐⭐ 金融期货的【时间序列】构造 —— ⚠ 不依赖横截面宽度。

## 为什么（⚠ 由上一轮推出）
⛔ 上一轮：金融期货的**横截面日内反转不工作**（国债 IR −1.75）✓
⭐ 而原因很可能是 ⭐ **只有 4 个品种 ⇒ 横截面极小**（⚠ 我已证"横截面越大信号越强"）✓
⇒ ⭐ **所以正解 = 换【时间序列】构造**（⭐ 每品种独立判多空，⛔ 不排序）✓

## ⚠ 四个构造（⚠ 全报，⛔ 不挑）
| # | 构造 | 定义 |
|---|---|---|
| **1** | ⭐ **时序动量** | `sign(过去 L 日收益)`，⚠ L ∈ {20, 60, 120, 250} |
| **2** | ⭐ **时序反转** | `−sign(过去 L 日收益)`（⚠ 同数据反向） |
| **3** | ⭐ **日内反转（时序）** | `−sign(日内收益)`（⚠ 每品种独立） |
| **4** | ⭐ **隔夜反转（时序）** | `−sign(隔夜收益)` |
⭐ 全部**波动缩放**（⭐ 我唯一验证有效的风险算子）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **IR ≥ 0.8 且 回撤 ≤ 6% 且 年化 > 6%**，⚠ 且**两个市场（国债/股指）都要看** ✓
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
ANN = math.sqrt(250)
VOLWIN = 60
TRAIN_END = "2024-01-01"
BUDGET_DD = 0.06
OPEN_BPS = {"TS": 0.227, "TF": 0.363, "T": 0.356, "TL": 0.337,
            "IF": 0.238, "IH": 0.238, "IC": 0.238, "IM": 0.238}
CLOSE_BPS = {"TS": 0.080, "TF": 0.080, "T": 0.080, "TL": 0.080,
             "IF": 2.310, "IH": 2.310, "IC": 2.310, "IM": 2.310}
UNIVS = {"国债": ["TS", "TF", "T", "TL"], "股指": ["IF", "IH", "IC", "IM"],
         "★金融全": ["TS", "TF", "T", "TL", "IF", "IH", "IC", "IM"]}
LS = [20, 60, 120, 250]


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE symbol IN ('TS','TF','T','TL','IF','IH','IC','IM') "
        "AND trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl and cl > 0:
            S[sym.upper()].append((d, op, hi, lo, cl))
    print("⭐⭐⭐ 金融期货的【时间序列】构造（⚠ 不依赖横截面宽度）")
    print("═" * 100)
    for k, u in UNIVS.items():
        if all(s in S for s in u):
            ds = sorted({d for s in u for d, *_ in S[s]})
            print("  %-8s **%d** 品种 · **%d** 交易日（%s → %s）"
                  % (k, len(u), len(ds), ds[0], ds[-1]))

    def idxof(s):
        return {x[0]: i for i, x in enumerate(S[s])}

    def vol(s, d, idx):
        i = idx.get(d)
        if i is None or i < VOLWIN + 1:
            return None
        seg = [S[s][j][4] / S[s][j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if S[s][j - 1][4] and S[s][j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    def run(u, kind, param, slip=0.0):
        idxs = {s: idxof(s) for s in u}
        vals, dts = [], []
        for d in sorted({d for s in u for d, *_ in S[s]}):
            if d <= TRAIN_END:
                continue
            w = {}
            for s in u:
                i = idxs[s].get(d)
                if i is None:
                    continue
                sig = None
                if kind == "tsmom":
                    if i >= param and S[s][i - param][4]:
                        sig = 1.0 if S[s][i][4] > S[s][i - param][4] else -1.0
                elif kind == "tsrev":
                    if i >= param and S[s][i - param][4]:
                        sig = -1.0 if S[s][i][4] > S[s][i - param][4] else 1.0
                elif kind == "intra":
                    op = S[s][i][1]
                    if op and op > 0:
                        it = S[s][i][4] / op - 1.0
                        if abs(it) < 0.12:
                            sig = -1.0 if it > 0 else 1.0
                elif kind == "overn":
                    if i >= 1 and S[s][i - 1][4]:
                        op = S[s][i][1]
                        if op and op > 0:
                            ov = op / S[s][i - 1][4] - 1.0
                            if abs(ov) < 0.12:
                                sig = -1.0 if ov > 0 else 1.0
                if sig is None:
                    continue
                vv = vol(s, d, idxs[s])
                if vv:
                    w[s] = sig * min(3.0, (0.06 / ANN) / vv)
            if not w:
                continue
            g0 = sum(abs(x) for x in w.values()) or 1.0
            w = {s: x / g0 for s, x in w.items()}
            tot, cost, ok = 0.0, 0.0, True
            for s, wv in w.items():
                i = idxs[s].get(d)
                if i is None or i + 1 >= len(S[s]):
                    ok = False
                    break
                p0, p1 = S[s][i][4], S[s][i + 1][4]
                if not p0 or not p1:
                    ok = False
                    break
                tot += wv * (p1 / p0 - 1.0)
                cost += abs(wv) * (OPEN_BPS[s] + CLOSE_BPS[s] + 2 * slip) / 10000.0
            if ok:
                vals.append(tot - cost)
                dts.append(d)
        return vals

    def ev(v):
        if len(v) < 60:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "ann": nav ** (250.0 / len(v)) - 1.0, "mdd": mdd,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}

    print()
    print("  ── ⭐ 逐构造（⚠ 全报，⛔ 不挑）──")
    print("  %-8s %-10s %-5s %7s %11s %10s %9s %8s"
          % ("市场", "构造", "L", "观测", "年化", "回撤", "**IR**", "t"))
    print("  " + "─" * 78)
    out = {}
    for k, u in UNIVS.items():
        if not all(s in S for s in u):
            continue
        specs = [("tsmom", L) for L in LS] + [("tsrev", L) for L in LS] + \
                [("intra", 0), ("overn", 0)]
        for kind, p in specs:
            v = run(u, kind, p)
            r = ev(v)
            if r is None:
                continue
            ok = r["ir"] >= 0.8 and r["mdd"] <= BUDGET_DD and r["ann"] > 0.06
            out[(k, kind, p)] = r
            print("  %-8s %-10s %-5s %7d %10.2f%% %9.2f%% %+8.2f %+7.2f %s"
                  % (k, kind, str(p) if p else "—", r["n"], r["ann"] * 100,
                     r["mdd"] * 100, r["ir"], r["t"], "⭐" if ok else ""))
        print()

    print("  ── ⭐⭐ 判据（⚠ IR≥0.8 且 回撤≤6% 且 年化>6%）──")
    passed = [kk for kk, r in out.items()
              if r["ir"] >= 0.8 and r["mdd"] <= BUDGET_DD and r["ann"] > 0.06]
    print("     通过：**%s**" % (passed if passed else "⛔ 无"))
    top = sorted(out.items(), key=lambda kv: -kv[1]["ir"])[:5]
    print("     ⭐ IR 最高的 5 个（⚠ 供诊断，⛔ 非结论）：")
    for kk, r in top:
        print("        %-8s %-10s L=%-5s ⇒ IR %+.2f · 年化 %+.2f%% · 回撤 %.2f%%"
              % (kk[0], kk[1], kk[2] if kk[2] else "—", r["ir"], r["ann"] * 100,
                 r["mdd"] * 100))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **只有 4~8 个品种** ⇒ ⚠ 组合分散度低")
    print("     ② ⚠ 费率为**当前**值（⚠ 国债平今历史可能不同）")
    print("     ③ ⚠ 时序构造**不依赖横截面** ⇒ ⭐ 但也**没有横截面的分散效应**")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
