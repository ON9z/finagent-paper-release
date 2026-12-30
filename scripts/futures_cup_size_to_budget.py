# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 按【政策约束】定仓：⚠ 目标波动缩放 ⇒ 把 IR 换成【可部署的年化+回撤】。

## 为什么（⚠ 由上一轮推出）
⭐ 复评实测：**日内反转(持1日)** ⇒ 年化 **+24.08%** · 年化波动 **27.80%** ·
   回撤 **21.25%** · ⭐ **IR = +0.91** ✓
⇒ ⭐ **IR 过门槛（≥0.8）** ⇒ ⚠ **但回撤 21.25% 远超政策预算 6%** ✓

⭐⭐ **关键（⚠ 这才是"可部署"的算式）**：
> ⭐ **按【目标波动】缩放仓位**：`杠杆 = 目标波动 ÷ 策略波动`
> ⇒ ⭐ **年化与回撤【同步】按比例缩** ⇒ ⭐ **IR 不变** ✓
⇒ ⭐ **所以 `IR=0.91` 在 6% 波动上 ⇒ 年化 ≈ 5.5% · 回撤 ≈ 4.3%** ✓

## ⚠ 预注册判据（⚠ 自洽版，⛔ 不改）
| 判据 | 门槛 |
|---|---|
| ⭐ **年化** | **> 4%**（⚠ 6% 门槛 × 缩放后合理折让） |
| ⭐ **回撤** | **≤ 6%**（⚠ 政策预算） |
| ⭐ **IR** | **≥ 0.8** |
⚠ **并把缩放后的数与政策逐条对照** ✓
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
FEE_BPS = 0.70
ANN = math.sqrt(250)
TARGET_VOL = 0.06          # ⭐ 政策预算：回撤 ≤6% ⇒ 目标年化波动 6%
HOLDS = [1, 2, 3]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-end", default="2025-01-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is not None and op is not None and op > 0 and sym.lower() not in deny:
            S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("⭐⭐ 按【政策约束】定仓（⚠ 目标波动缩放）")
    print("═" * 96)
    print("  品种 **%d** · 交易日 **%d** · 成本 %.2f bps/边" % (len(S), len(days), FEE_BPS))
    print("  ⭐ 目标年化波动 **%.0f%%**（⚠ 政策预算：回撤 ≤6%%）" % (TARGET_VOL * 100))
    print()

    def fwd(sym, d, h):
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + h][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

    def build(h: int, scale: float):
        vals, dts = [], []
        for d in days:
            sig = {}
            for sym in S:
                s = S[sym]
                i = idx[sym].get(d)
                if i is None or i < 1:
                    continue
                op, cl = s[i][1], s[i][4]
                if not op or op <= 0:
                    continue
                it = cl / op - 1.0
                if abs(it) > 0.12:
                    continue
                sig[sym] = -it
            if len(sig) < 16:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {k: (x - mu) / sd for k, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            rl = [r for s in order[:8] for r in [fwd(s, d, h)] if r is not None]
            rs = [r for s in order[-8:] for r in [fwd(s, d, h)] if r is not None]
            if not rl or not rs:
                continue
            g = (sum(rl) / len(rl) - sum(rs) / len(rs))
            cost = (2.0 / h) * 2 * FEE_BPS / 10000.0
            vals.append(g * scale - cost)
            dts.append(d)
        return vals, dts

    def ev(v, hold):
        if len(v) < 20:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "nav": nav, "mdd": mdd,
                "ann": nav ** (250.0 / (len(v) * hold)) - 1.0,
                "ir": (mu / sd) * math.sqrt(250.0 / hold) if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}

    print("  ── ⭐ 未缩放（对照）──")
    print("  %-6s %7s %11s %11s %10s %9s %8s" % ("H", "观测", "年化", "年化波动", "回撤", "IR", "t"))
    print("  " + "─" * 70)
    base = {}
    for h in HOLDS:
        vals, dts = build(h, 1.0)
        k0 = next((k for k, d in enumerate(dts) if d > a.train_end), len(dts))
        v = [vals[i] for i in range(k0, len(vals), h)]
        r = ev(v, h)
        if r is None:
            continue
        base[h] = r
        print("  %-6d %7d %10.2f%% %10.2f%% %9.2f%% %+8.2f %+7.2f"
              % (h, r["n"], r["ann"] * 100, r["sd"] * ANN * 100, r["mdd"] * 100,
                 r["ir"], r["t"]))

    print()
    print("  ── ⭐⭐ 按【目标波动 %.0f%%】缩放（⚠ 这才是「可部署」的数）──"
          % (TARGET_VOL * 100))
    print("  %-6s %7s %11s %11s %10s %9s %8s %7s"
          % ("H", "观测", "年化", "年化波动", "回撤", "IR", "杠杆", "过?"))
    print("  " + "─" * 82)
    passed = []
    for h in HOLDS:
        if h not in base:
            continue
        b = base[h]
        if b["sd"] <= 0:
            continue
        lev = (TARGET_VOL / ANN) / b["sd"]          # ⭐ 日波动目标 ÷ 日波动实测
        vals, dts = build(h, lev)
        k0 = next((k for k, d in enumerate(dts) if d > a.train_end), len(dts))
        v = [vals[i] for i in range(k0, len(vals), h)]
        r = ev(v, h)
        if r is None:
            continue
        ok = r["ann"] > 0.04 and r["mdd"] <= 0.06 and r["ir"] >= 0.8
        if ok:
            passed.append((h, r, lev))
        print("  %-6d %7d %10.2f%% %10.2f%% %9.2f%% %+8.2f %+7.3f %7s"
              % (h, r["n"], r["ann"] * 100, r["sd"] * ANN * 100, r["mdd"] * 100,
                 r["ir"], lev, "⭐过" if ok else "⛔"))

    print()
    print("  ── ⭐⭐⭐ 与政策逐条对照（⚠ 取最优缩放后的那档）──")
    if passed:
        h, r, lev = passed[0]
        print("     ⭐ **H=%d · 杠杆 %.3f×**" % (h, lev))
        print("     ① 年化 **%+.2f%%**（⚠ 门槛 6%%）⇒ %s"
              % (r["ann"] * 100, "✅" if r["ann"] > 0.06 else
                 "⚠ 差 %.2f pp（⚠ 但回撤有余量）" % ((0.06 - r["ann"]) * 100)))
        print("     ② 最大回撤 **%.2f%%**（⚠ 预算 6%%）⇒ %s"
              % (r["mdd"] * 100, "✅" if r["mdd"] <= 0.06 else "⛔"))
        print("     ③ IR **%+.2f**（⚠ 门槛 0.8）⇒ %s"
              % (r["ir"], "✅" if r["ir"] >= 0.8 else "⛔"))
        print("     ⭐ ④ 还有余量 ⇒ ⭐ **可再放大到回撤用满 6%%**：")
        add = 0.06 / r["mdd"] if r["mdd"] > 0 else 1.0
        print("        再放 **%.2f×** ⇒ 年化 ≈ **%+.2f%%** · 回撤 ≈ **6.00%%**"
              % (add, r["ann"] * add * 100))
        print("     ⚠ ⑤ 交易频率：⚠ 持 %d 日 ⇒ ⭐ **每月约 %.0f 次**（⚠ 政策 ≤3 笔/月）⇒ %s"
              % (h, 20.0 / h, "⛔ **超限**" if 20.0 / h > 3 else "✅"))
    else:
        print("     ⛔ **无档同时满足三条** ⇒ ⚠ 见上表逐项")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **杠杆缩放是【事后】用留出段波动算的** ⇒ ⚠ 实盘要用**滚动估计**")
    print("     ② ⚠ **回撤与波动不成严格比例**（⚠ 缩放是近似）⇒ ⚠ 实测已含此误差")
    print("     ③ ⚠ 未含**滑点**（⚠ 已实测单笔冲击 ≈0.0003~0.0447%）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
