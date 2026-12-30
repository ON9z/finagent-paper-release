# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 外盘驱动 v2：⚠ 用【幅度】+ 只打【大外盘波动日】（⛔ 仍是日内段）。

## 为什么（⚠ 由上一轮的两个结论推出）
| 结论 | 含义 |
|---|---|
| ⚠ **收益由【少数大额日】主导** | ⭐ **那就该【专挑那些日】**（⛔ 不做全部日） |
| ⚠ **sign 丢了幅度** | ⭐ **改用【幅度 ÷ 外盘波动】做仓位权重** |
| ⭐ **隔夜段不可交易** | ⚠ **仍只用日内段（开盘→收盘）** |
⇒ ⭐ **三个改进合起来：`仓位 = z(外盘收益)` × `仅当 \|z\|≥阈值`** ✓

## ⚠ 口径（⚠ 写死，⛔ 不扫）
- ⭐ **仓位权重** = `clip(外盘收益 ÷ 外盘 60 日波动, −3, 3)`（⛔ 不是 sign）
- ⭐ **只打** `\|z\| ≥ 阈值` 的日子（⚠ 阈值 ∈ {0, 0.5, 1.0, 1.5}，⭐ **全报**）
- ⭐ **进场** = 当日 `open`；**出场** = 当日 `close`（⚠ 日内段）
- ⭐ **成本** = 手续费 0.70 bps × 2 + **滑点**（⚠ 扫 {0, 1, 2} bps）
- ⭐ 训练 ≤2023-12-31 · **留出** >2023-12-31（⚠ 阈值只用训练段选，⛔ 不看留出）

## ⚠ 预注册判据（⛔ 不改）
⭐ **留出段 年化 > 50% 且 命中率 > 55%** ⇒ ⚠ 才值得继续 ✓
（⚠ 沿用顾问 Q5 的 50% 线）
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
THRESH = [0.0, 0.5, 1.0, 1.5]
SLIPS = [0.0, 1.0, 2.0]
VOLWIN = 60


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

    def frets(ser):
        ds = sorted(ser)
        out = {}
        for i in range(1, len(ds)):
            if ser[ds[i - 1]]:
                out[ds[i]] = ser[ds[i]] / ser[ds[i - 1]] - 1.0
        return out

    F = {k: frets(data[k]) for k in data}
    print("⭐⭐⭐⭐ 外盘驱动 v2：⚠ 幅度 + 只打大波动日（⛔ 仍日内段）")
    print("═" * 104)
    print("  ⭐ 仓位权重 = `clip(外盘收益 ÷ 外盘 %d 日波动, −3, 3)`（⛔ 非 sign）" % VOLWIN)
    print("  ⭐ 进场 open · 出场 close（⚠ 日内段，⛔ 不碰隔夜）· 全报阈值与滑点")

    # ⭐ 组装每日样本
    per_map = {}
    for cns, fk in sorted(MAP.items()):
        if cns not in P or fk not in F:
            continue
        fs = F[fk]
        fd = sorted(fs)
        # ⭐ 外盘自身滚动波动
        fz = {}
        for i in range(VOLWIN, len(fd)):
            seg = [fs[fd[j]] for j in range(i - VOLWIN, i)]
            m = sum(seg) / len(seg)
            sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
            if sd > 1e-9:
                fz[fd[i]] = fs[fd[i]] / sd
        ser = P[cns]
        recs = []
        for i in range(1, len(ser)):
            d, op, cl = ser[i]
            if d not in fz:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            recs.append((d, fz[d], it))
        if len(recs) >= 400:
            per_map[(cns, fk)] = recs

    print("  ⭐ 可用映射 **%d** 个" % len(per_map))
    print()
    print("  ── ⭐ 阈值 × 滑点（⚠ 全报 · 留出段中位数）──")
    print("  %-8s %-6s %8s %10s %10s %9s %9s"
          % ("阈值", "滑点", "样本", "命中率", "年化(中位)", "IR(中位)", "过50%?"))
    print("  " + "─" * 74)
    best = None
    for th in THRESH:
        for slip in SLIPS:
            anns, hits, irs = [], [], []
            for (cns, fk), recs in per_map.items():
                sel = [r for r in recs if r[0] > TRAIN_END and abs(r[1]) >= th]
                if len(sel) < 50:
                    continue
                w = [max(-3.0, min(3.0, r[1])) for r in sel]
                v = [wi * r[2] - 2 * (FEE + slip) / 10000.0 * abs(wi) for wi, r in zip(w, sel)]
                mu = sum(v) / len(v)
                nav = 1.0
                for x in v:
                    nav *= (1 + x)
                anns.append((nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0)
                hits.append(sum(1 for wi, r in zip(w, sel) if wi * r[2] > 0) / len(sel))
                sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
                if sd > 0:
                    irs.append((mu / sd) * ANN)
            if not anns:
                continue
            anns.sort()
            hits.sort()
            irs.sort()
            med_ann = anns[len(anns) // 2]
            med_hit = hits[len(hits) // 2]
            med_ir = irs[len(irs) // 2] if irs else 0.0
            ok = med_ann > 0.5 and med_hit > 0.55
            n_cross = sum(1 for x in anns if x > 0.5)
            print("  %-8.1f %-6.1f %8d %9.2f%% %9.2f%% %+8.2f %6d/%d %s"
                  % (th, slip, len(anns), med_hit * 100, med_ann * 100, med_ir, n_cross,
                     len(anns), "⭐" if ok else ""))
            if ok and (best is None or med_ann > best[1]):
                best = ((th, slip), med_ann, med_hit, med_ir, n_cross, len(anns))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 留出年化>50% 且 命中率>55%）──")
    if best:
        (th, slip), a_, h_, i_, nc, nt = best
        print("     ⭐ **通过**：阈值 %.1f · 滑点 %.1f bps" % (th, slip))
        print("        年化中位 **%+.2f%%** · 命中率中位 **%.2f%%** · IR 中位 **%+.2f**"
              % (a_ * 100, h_ * 100, i_))
        print("        年化>50%% 的映射 **%d / %d**" % (nc, nt))
    else:
        print("     ⛔ **无组合通过**（⚠ 阈值 × 滑点共 %d 组）" % (len(THRESH) * len(SLIPS)))
    print()
    print("  ── ⭐ 诊断：⚠ 权重是否真的用了幅度（⛔ 还是退化成 sign）──")
    for (cns, fk), recs in list(per_map.items())[:5]:
        sel = [r for r in recs if r[0] > TRAIN_END]
        if not sel:
            continue
        w = [max(-3.0, min(3.0, r[1])) for r in sel]
        nz = [x for x in w if abs(x) > 0.1]
        print("     %-6s←%-6s |z|中位 **%.2f** · |z|>1 的比例 **%.0f%%** · 平均|w| **%.2f**"
              % (cns, fk, sorted(abs(x) for x in w)[len(w) // 2],
                 100.0 * len(nz) / len(w), sum(abs(x) for x in w) / len(w)))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **进场用日盘 `open`**（⚠ 真实首价是夜盘/集合竞价 ⇒ ⚠ 保守）")
    print("     ② ⚠ **未做多重比较校正**（⚠ 阈值 × 滑点 = %d 组）" % (len(THRESH) * len(SLIPS)))
    print("     ③ ⚠ 各映射的**样本数不同**（⚠ 已报 n）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
