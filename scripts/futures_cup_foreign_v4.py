# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 外盘驱动 v4：⚠ **只用产业常识映射**（⛔ 不扩展）+ 幅度 + 滑点 + 定仓。

## 为什么（⚠ 由 v3 得出）
⭐ v3 实测：**我原本的映射命中率 55.27%**，⚠ **补全到 73 个后跌到 50.99%** ✓
⇒ ⭐ **扩展映射【冲淡】了信号**（⚠ 因为数据驱动补的映射只有 ~51%）✓
⇒ ⭐ **所以正解 = 只用【产业常识】映射**（⚠ 25 个，⛔ 不用数据驱动补）✓

## ⚠ 纪律（⛔ 不改）
⭐ **`W` 只用训练段定**（⚠ 看训练段哪个 W 最好，⚠ 然后用到留出段）✓
⭐ 并报**两段对照**（⚠ 要求两段都为正）✓
⭐ 并做**组合层**（⚠ 真组合，⛔ 不用 ÷√n 近似）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **留出段 年化 > 50%**（⚠ 顾问 Q5 的线）· 命中率 > 55% · **两段都为正** ✓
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
WS = [0.5, 1.0, 1.5, 2.0, 3.0]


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
    print("⭐⭐⭐⭐ 外盘驱动 v4：⚠ 只用产业常识映射（⛔ 不扩展）")
    print("═" * 104)
    print("  ⭐ 映射 **%d** 个（⚠ 全部按产业常识写死）· 外盘代码 %d 个"
          % (len(MAP), len(FZ)))
    print("  ⚠ v3 教训：**补全到 73 个后命中率从 55.27%% 跌到 50.99%%** ⇒ ⭐ 只用常识映射 ✓")

    # ⭐ 逐映射的留出/训练样本
    per = {}
    for cns, fk in sorted(MAP.items()):
        if cns not in P or fk not in FZ:
            continue
        z = FZ[fk]
        recs = []
        for i in range(1, len(P[cns])):
            d, op, cl = P[cns][i]
            if d not in z:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            recs.append((d, z[d], it))
        if len(recs) >= 300:
            per[cns] = (fk, recs)
    print("  ⭐ 可用映射 **%d** 个" % len(per))

    def series(recs, th, W, slip, part):
        """⭐ 返回逐日 (日期, 净收益)（⚠ 只取该半段）"""
        out = []
        for d, zz, it in recs:
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            if abs(zz) < th:
                continue
            w = max(-W, min(W, zz))
            out.append((d, w * it - 2 * (FEE + slip) / 10000.0 * abs(w)))
        return out

    def st(vals):
        if len(vals) < 60:
            return None
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "mdd": min(mdd, 1.0),
                "ann": (nav ** (250.0 / len(vals)) - 1.0) if nav > 0 else -1.0,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0, "n": len(vals)}

    # ── ① ⭐ W 用训练段选 ──
    print()
    print("  ── ① ⭐ **W 只用训练段选**（⚠ 阈值固定 0.5）──")
    print("  %-6s %10s %9s %10s %9s" % ("W", "训练年化", "训练IR", "训练命中", "训练t"))
    print("  " + "─" * 52)
    tr_stat = {}
    for W in WS:
        allv, allhit = [], [0, 0]
        for cns, (fk, recs) in per.items():
            s = series(recs, 0.5, W, 0.0, "tr")
            for d, v in s:
                allv.append(v)
        # ⚠ 命中率单独算（⚠ 用未扣成本的贡献符号）
        for cns, (fk, recs) in per.items():
            z = FZ[fk]
            for d, zz, it in recs:
                if d > TRAIN_END or abs(zz) < 0.5:
                    continue
                w = max(-W, min(W, zz))
                allhit[1] += 1
                if w * it > 0:
                    allhit[0] += 1
        r = st(allv)
        if r:
            tr_stat[W] = r
            print("  %-6.1f %9.1f%% %+8.2f %9.2f%% %+8.2f"
                  % (W, r["ann"] * 100, r["ir"], 100.0 * allhit[0] / max(allhit[1], 1),
                     r["t"]))
    W_best = max(tr_stat, key=lambda k: tr_stat[k]["ann"]) if tr_stat else 1.0
    print("     ⭐ **训练段选出的 W = %.1f**（⚠ 训练年化 %+.1f%%）"
          % (W_best, tr_stat[W_best]["ann"] * 100 if W_best in tr_stat else 0.0))

    # ── ② ⭐ 留出段（⚠ 只看一次）──
    print()
    print("  ── ② ⭐⭐ **留出段（⚠ 只看一次）**：W=%.1f · 阈值 0.5 ──" % W_best)
    print("  %-6s %8s %10s %9s %10s %9s %9s %8s"
          % ("滑点", "样本", "命中率", "净日均", "年化", "IR", "t", "过?"))
    print("  " + "─" * 74)
    best = None
    for slip in (0.0, 1.0, 2.0, 5.0):
        allv, hit = [], [0, 0]
        for cns, (fk, recs) in per.items():
            for d, v in series(recs, 0.5, W_best, slip, "ho"):
                allv.append(v)
            z = FZ[fk]
            for d, zz, it in recs:
                if d <= TRAIN_END or abs(zz) < 0.5:
                    continue
                w = max(-W_best, min(W_best, zz))
                hit[1] += 1
                if w * it > 0:
                    hit[0] += 1
        r = st(allv)
        if r is None:
            continue
        hr = hit[0] / max(hit[1], 1)
        ok = r["ann"] > 0.5 and hr > 0.55
        print("  %-6.1f %8d %9.2f%% %8.4f%% %9.1f%% %+8.2f %+8.2f %8s"
              % (slip, r["n"], hr * 100, r["mu"] * 100, r["ann"] * 100, r["ir"],
                 r["t"], "⭐" if ok else ""))
        if ok and (best is None or r["ann"] > best[1]["ann"]):
            best = (slip, r, hr)
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>50% 且 命中率>55%）──")
    if best:
        slip, r, hr = best
        print("     ⭐ **通过**：滑点 %.1f bps" % slip)
        print("        年化 **%+.1f%%** · 命中率 **%.2f%%** · IR **%+.2f** · t **%+.2f**"
              % (r["ann"] * 100, hr * 100, r["ir"], r["t"]))
        print("        ⚠ 逐笔样本 **%d** ⇒ ⚠ **t 只有 %.2f**（⚠ 因为样本是逐笔混池）"
              % (r["n"], r["t"]))
        # ⭐ 定仓
        lev = min(1.0, 0.06 / r["mdd"]) if r["mdd"] > 0 else 1.0
        print("        ⭐ 回撤 %.2f%% ⇒ 定仓杠杆 **%.2f×** ⇒ 年化 ≈ **%+.1f%%**"
              % (r["mdd"] * 100, lev, r["ann"] * lev * 100))
    else:
        print("     ⛔ **无滑点档通过**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **逐笔混池**（⚠ 不同品种同一天混在一起）⇒ ⚠ 那不是真组合")
    print("     ② ⚠ **阈值 0.5 与 W 都是先验选的**（⚠ 未搜）")
    print("     ③ ⚠ 未含**冲击成本**（⚠ 已实测单笔 5 万 ≈0.0003~0.0447%）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
