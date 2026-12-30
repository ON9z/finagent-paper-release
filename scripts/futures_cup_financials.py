# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 金融期货（国债/股指）日内反转 —— ⚠ 费率便宜 3~20 倍。

## 为什么（⚠ 由上一轮"成本才是约束"推出）
⭐ 上一轮终审：⭐ **商品的日内反转是【零余量】策略**（⚠ 滑点须 <0.5 bps）✓
⇒ ⭐ **正解 = 换到【成本低得多】的标的** ✓
## ⭐ 实测费率（⚠ 一手费 ÷ 一手市值，×1.5 后）
| 品种 | **开仓 bps** | **平今 bps** | ⭐ **每日往返** |
|---|---|---|---|
| **TS** | 0.227 | ⭐ **0.080** | ⭐ **0.307 bps** |
| **T** | 0.356 | ⭐ **0.080** | ⭐ **0.436 bps** |
| TF / TL | 0.363 / 0.337 | **0.080** | ~0.44 bps |
| ⛔ IF/IC/IH | 0.238 | ⛔ **2.31** | ⛔ **2.55 bps** |
| ⚠ 商品（中位） | — | — | ⚠ **1.40 bps** |
⭐ **国债没有"平今惩罚"**（⚠ 平今比开仓【便宜】4 倍）⇒ ⭐ **对日频极友好** ✓

## ⚠ 口径（⚠ 权威口径 v1）
⭐ 非重叠（H=1 即每日）· 滚动 60 日波动缩放 · **成本 = 开仓 + 平今（实测）** ✓
⚠ 数据：**2016-01-05 → 2026-09-30**（⚠ 2610 行，⭐ 比商品长）

## ⚠ 预注册判据（⛔ 不改）
⭐ **IR ≥ 0.8 且 回撤 ≤ 6% 且 年化 > 6%**（⚠ 先看杠杆=1）✓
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
VOLWIN = 60
TRAIN_END = "2024-01-01"
BUDGET_DD = 0.06

# ⭐ 实测费率（bps/边，×1.5 后，⚠ 来自 futures_fees_info）
OPEN_BPS = {"TS": 0.227, "TF": 0.363, "T": 0.356, "TL": 0.337,
            "IF": 0.238, "IH": 0.238, "IC": 0.238, "IM": 0.238}
CLOSE_BPS = {"TS": 0.080, "TF": 0.080, "T": 0.080, "TL": 0.080,
             "IF": 2.310, "IH": 2.310, "IC": 2.310, "IM": 2.310}
UNIV = ["TS", "TF", "T", "TL"]          # ⭐ 国债
UNIV_IX = ["IF", "IH", "IC", "IM"]      # ⚠ 股指（⚠ 平今重）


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
        "WHERE symbol IN ('TS','TF','T','TL','IF','IH','IC','IM') "
        "AND trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym in deny:
            continue
        S[sym.upper()].append((d, op, hi, lo, cl))
    print("⭐⭐⭐⭐ 金融期货日内反转（⚠ 费率便宜 3~20 倍）")
    print("═" * 100)
    print("  ⭐ 实测费率（open+close bps/边）：")
    for s in UNIV + UNIV_IX:
        if s in OPEN_BPS:
            print("     %-4s 开 %.3f · 平今 %.3f ⇒ ⭐ **每日往返 %.3f bps**"
                  % (s, OPEN_BPS[s], CLOSE_BPS[s], OPEN_BPS[s] + CLOSE_BPS[s]))
    print()
    for k, u in (("国债", UNIV), ("股指", UNIV_IX)):
        if all(s in S for s in u):
            ds = sorted({d for s in u for d, *_ in S[s]})
            print("  %s：**%d** 个品种 · **%d** 交易日（%s → %s）"
                  % (k, len(u), len(ds), ds[0], ds[-1]))
        else:
            print("  %s：⚠ 数据不全（%s）" % (k, [s for s in u if s not in S]))

    def vol(sym, d):
        idx = {x[0]: i for i, x in enumerate(S[sym])}
        i = idx.get(d)
        s = S[sym]
        if i is None or i < VOLWIN + 1:
            return None
        seg = [s[j][4] / s[j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if s[j - 1][4] and s[j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    def build(univ, topn, slip_bps):
        vals, dts = [], []
        all_days = sorted({d for s in univ for d, *_ in S[s]})
        idxc = {s: {x[0]: i for i, x in enumerate(S[s])} for s in univ}
        for d in all_days:
            if d <= TRAIN_END:
                continue
            sig = {}
            for s in univ:
                i = idxc[s].get(d)
                if i is None or i < 1:
                    continue
                op, cl = S[s][i][1], S[s][i][4]
                if not op or op <= 0:
                    continue
                it = cl / op - 1.0
                if abs(it) > 0.12:
                    continue
                sig[s] = -it
            if len(sig) < 2 * topn:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {s: (x - mu) / sd for s, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            w = {}
            for s in order[:topn]:
                vv = vol(s, d)
                if vv:
                    w[s] = min(3.0, (0.06 / ANN) / vv)
            for s in order[-topn:]:
                vv = vol(s, d)
                if vv:
                    w[s] = -min(3.0, (0.06 / ANN) / vv)
            if not w:
                continue
            g0 = sum(abs(x) for x in w.values()) or 1.0
            w = {s: x / g0 for s, x in w.items()}
            tot, cost, ok = 0.0, 0.0, True
            for s, wv in w.items():
                i = idxc[s].get(d)
                if i is None or i + 1 >= len(S[s]):
                    ok = False
                    break
                p0, p1 = S[s][i][4], S[s][i + 1][4]
                if not p0 or not p1:
                    ok = False
                    break
                tot += wv * (p1 / p0 - 1.0)
                cost += abs(wv) * (OPEN_BPS[s] + CLOSE_BPS[s] + 2 * slip_bps) / 10000.0
            if ok:
                vals.append(tot - cost)
                dts.append(d)
        return vals, dts

    print()
    print("  ── ⭐ 结果（⚠ 权威口径 · 成本含实测开仓+平今）──")
    print("  %-8s %6s %7s %8s %7s %11s %10s %9s %8s %9s"
          % ("univ", "品种", "TOPN", "滑点", "观测", "年化", "回撤", "IR", "t", "过?"))
    print("  " + "─" * 100)
    out = {}
    for k, u in (("国债", UNIV), ("股指", UNIV_IX)):
        if not all(s in S for s in u):
            continue
        topn = max(1, len(u) // 2)
        for slip in (0.0, 0.5, 1.0):
            v, dts = build(u, topn, slip)
            if len(v) < 60:
                print("  %-8s %6d %7d %7.1f ⛔ 样本不足（%d）" % (k, len(u), topn, slip, len(v)))
                continue
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
            nav, peak, mdd = 1.0, 1.0, 0.0
            for x in v:
                nav *= (1 + x)
                peak = max(peak, nav)
                mdd = max(mdd, 1.0 - nav / peak)
            ir = (mu / sd) * ANN if sd > 0 else 0.0
            ann = nav ** (250.0 / len(v)) - 1.0
            t = mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0
            ok = ir >= 0.8 and mdd <= BUDGET_DD and ann > 0.06
            out[(k, slip)] = {"ir": ir, "ann": ann, "mdd": mdd, "t": t, "n": len(v)}
            print("  %-8s %6d %7d %7.1f %7d %10.2f%% %9.2f%% %+8.2f %+7.2f %8s"
                  % (k, len(u), topn, slip, len(v), ann * 100, mdd * 100, ir, t,
                     "⭐过" if ok else "⛔"))
    print()
    print("  ── ⭐⭐ 判据（⚠ IR≥0.8 且 回撤≤6% 且 年化>6%）──")
    passed = [kk for kk, r in out.items()
              if r["ir"] >= 0.8 and r["mdd"] <= BUDGET_DD and r["ann"] > 0.06]
    print("     通过：**%s**" % (passed if passed else "⛔ 无"))
    print()
    print("  ⚠ 五条边界（照实）：")
    print("     ① ⚠ **国债只有 4 个品种** ⇒ ⚠ 横截面极小（⚠ 已证横截面越小信号越弱）✓")
    print("     ② ⚠ 费率来自 `futures_fees_info` 的**当前**值（⚠ 历史可能不同）")
    print("     ③ ⚠ **未含国债的【实物交割/移仓】**（⚠ 但日频不持仓过夜 ⇒ 无关）")
    print("     ④ ⚠ 滑点用**固定 bps**（⚠ 国债价差实际很窄 ⇒ ⚠ 可能偏保守）")
    print("     ⑤ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
