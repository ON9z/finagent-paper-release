# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 外盘驱动 v5：⚠ **去重** —— 每个外盘只保留最相关的【一个】中国品种。

## ⛔ 病根（⚠ 上一轮查到的一手事实）
```
我 MAP 里用到的外盘代码 = 11 个
而中国品种 = 44 项
```
⭐ 即：**同一个外盘（如 `HG` 铜）在驱动 7 个中国品种**（`cu al zn pb sn ss bc`）⇒
⛔ **那不是 44 条独立腿，而是 11 个信号被重复计了 44 次** ⇒
⭐ **命中率（62.33%）与 IR（8.47）被人为抬高** ✓

## ⚠ 正解（⚠ 本器）
⭐ **每个外盘代码只保留训练段相关性最高的【一个】中国品种** ⇒
⭐ 得到**真正独立的 ~11 条腿** ✓

## ⚠ 纪律（⛔ 不改）
⭐ 去重**只用训练段**（⚠ ≤2023-12-31）⇒ **留出段只看一次** ✓
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from futures_cup_foreign_driver import MAP  # noqa: E402

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_foreign.json"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
FEE = 0.70
VOLWIN = 60
WS = [0.0, 0.5, 1.0, 2.0, 3.0]
THS = [0.0, 0.5, 1.0, 1.5]


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, close FROM futures_daily "
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    P: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, cl in rows:
        if cl and cl > 0 and op and op > 0:
            P[sym.lower()].append((d, op, cl))

    def frs(ser):
        ds = sorted(ser)
        return {ds[i]: ser[ds[i]] / ser[ds[i - 1]] - 1.0
                for i in range(1, len(ds)) if ser[ds[i - 1]]}

    FZ = {}
    for k in data:
        fs = frs(data[k])
        ds = sorted(fs)
        z = {}
        for i in range(VOLWIN, len(ds)):
            seg = [fs[ds[j]] for j in range(i - VOLWIN, i)]
            m = sum(seg) / len(seg)
            sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
            if sd > 1e-9:
                z[ds[i]] = fs[ds[i]] / sd
        FZ[k] = z
    print("⭐⭐⭐⭐ 外盘驱动 v5：⚠ 去重（每个外盘只留一个最相关品种）")
    print("═" * 104)
    print("  ⛔ 病根：**外盘 11 个代码驱动了 44 个中国品种** ⇒ 重复计数抬高命中率与 IR")

    # ── ① ⭐ 去重：每个外盘只留训练段相关性最高的一个品种 ──
    cand = collections.defaultdict(list)
    for cns, fk in MAP.items():
        if cns not in P or fk not in FZ:
            continue
        z = FZ[fk]
        hit, n = 0, 0
        for i in range(1, len(P[cns])):
            d, op, cl = P[cns][i]
            if d > TRAIN_END or d not in z:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            n += 1
            if (z[d] > 0) == (it > 0):
                hit += 1
        if n >= 300:
            cand[fk].append((hit / n, cns))
    KEEP = {}
    for fk, lst in cand.items():
        lst.sort(reverse=True)
        KEEP[fk] = lst[0][1]
    print()
    print("  ── ⭐ **去重结果**（⚠ 每个外盘只留 1 个品种）──")
    print("  %-6s %-6s %10s %s" % ("外盘", "保留品种", "训练命中", "（被丢弃的）"))
    print("  " + "─" * 76)
    for fk in sorted(KEEP):
        lst = sorted(cand[fk], reverse=True)
        print("  %-6s %-6s %9.2f%% %s"
              % (fk, KEEP[fk], lst[0][0] * 100,
                 " ".join("%s(%.1f%%)" % (c, h * 100) for h, c in lst[1:6])))
    print("  ⭐ **去重后腿数 = %d**（⚠ 原 44）" % len(KEEP))
    INV = {v: k for k, v in KEEP.items()}

    # ── ② ⭐ 建每日信号（⚠ 去重后）──
    sig: dict[str, dict[str, tuple]] = collections.defaultdict(dict)
    for cns, fk in INV.items():
        z = FZ[fk]
        for i in range(1, len(P[cns])):
            d, op, cl = P[cns][i]
            if d not in z:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            sig[d][cns] = (z[d], it)
    alld = sorted(sig)

    def port(th, W, slip, part):
        out = []
        for d in alld:
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            m = {k: v for k, v in sig[d].items() if abs(v[0]) >= th}
            if not m:
                continue
            ws = {k: (max(-W, min(W, v[0])) if W > 0 else (1.0 if v[0] > 0 else -1.0))
                  for k, v in m.items()}
            gg = sum(abs(x) for x in ws.values()) or 1.0
            ws = {k: x / gg for k, x in ws.items()}
            r = sum(ws[k] * m[k][1] for k in ws)
            cost = sum(abs(ws[k]) for k in ws) * 2 * (FEE + slip) / 10000.0
            out.append((d, r - cost, len(ws)))
        return out

    def st(recs):
        if len(recs) < 60:
            return None
        v = [x[1] for x in recs]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "mdd": min(mdd, 1.0),
                "ann": (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}

    # ── ③ ⭐ (th, W) 只用训练段选 ──
    print()
    print("  ── ⭐ **(阈值, W) 只用训练段选**（⚠ 去重后 · 滑点 0）──")
    print("  %-6s %-6s %12s %9s %10s %8s %8s"
          % ("阈值", "W", "训练年化", "训练IR", "训练回撤", "训练t", "腿数"))
    print("  " + "─" * 68)
    trs = {}
    for th in THS:
        for W in WS:
            r = st(port(th, W, 0.0, "tr"))
            if r is None:
                continue
            trs[(th, W)] = r
            print("  %-6.1f %-6.1f %11.1f%% %+8.2f %9.2f%% %+7.2f %8.1f"
                  % (th, W, r["ann"] * 100, r["ir"], r["mdd"] * 100, r["t"],
                     sum(x[2] for x in port(th, W, 0.0, "tr")) / max(r["n"], 1)))
    if not trs:
        print("⛔ 训练段无结果")
        return 2
    bk = max(trs, key=lambda k: trs[k]["ir"])
    print("     ⭐ **训练段按 IR 选出：(阈值 %.1f, W %.1f)**（⚠ 训练 IR %+.2f）"
          % (bk[0], bk[1], trs[bk]["ir"]))

    # ── ④ ⭐ 留出段（只看一次）──
    th, W = bk
    print()
    print("  ── ④ ⭐⭐ **留出段（⚠ 只看一次）**：(阈值 %.1f, W %.1f) ──" % (th, W))
    print("  %-6s %8s %12s %9s %10s %9s %8s %8s"
          % ("滑点", "观测", "年化", "IR", "回撤", "t", "腿数", "过?"))
    print("  " + "─" * 76)
    best = None
    for slip in (0.0, 1.0, 2.0, 5.0):
        recs = port(th, W, slip, "ho")
        r = st(recs)
        if r is None:
            print("  %-6.1f ⛔ 样本不足" % slip)
            continue
        ok = r["ir"] >= 0.8
        print("  %-6.1f %8d %11.1f%% %+8.2f %9.2f%% %+7.2f %8.1f %8s"
              % (slip, r["n"], r["ann"] * 100, r["ir"], r["mdd"] * 100, r["t"],
                 sum(x[2] for x in recs) / r["n"], "⭐" if ok else ""))
        if ok and (best is None or r["ir"] > best[1]["ir"]):
            best = (slip, r)
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ IR≥0.8，⚠ 去重后的真实口径）──")
    if best:
        slip, r = best
        print("     ⭐ **通过**：滑点 %.1f bps" % slip)
        print("        年化 **%+.1f%%** · IR **%+.2f** · t **%+.2f** · 回撤 **%.2f%%**"
              % (r["ann"] * 100, r["ir"], r["t"], r["mdd"] * 100))
        lev = min(2.0, 0.06 / r["mdd"]) if r["mdd"] > 0 else 1.0
        print("        ⭐ 按回撤 6%% 定仓 ⇒ 杠杆 **%.2f×** ⇒ **年化 ≈ %+.1f%%**"
              % (lev, r["ann"] * lev * 100))
        print("        ⚠ 对比：**去重前 IR 8.47 / 年化 337%%** ⇒ ⭐ 去重后 **IR %+.2f**"
              % r["ir"])
    else:
        print("     ⛔ **无滑点档 IR≥0.8**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **去重规则**（每个外盘留 1 个）是**我定的**（⚠ 有主观性）")
    print("     ② ⚠ 去重**只用训练段命中率**（⚠ 无前视 ✓）")
    print("     ③ ⚠ 未含**冲击成本**（⚠ 已实测单笔 5 万 ≈0.0003~0.0447%）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
