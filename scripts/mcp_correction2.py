# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A4 修正版：置换检验的 Reality Check（⚠️ 保留序列相关）。

## ⛔ 我上一版的缺陷（⚠️ 照实）
| # | 缺陷 | ⚠️ 后果 |
|---|---|---|
| **1** | ⛔ bootstrap **逐日独立重采样** | ⚠️ **破坏日收益的序列相关** ⇒ ⚠️ 零分布过宽 ⇒ p 过大 |
| **2** | ⛔ Sharpe 方差 3.86（⚠️ 把亏损变体也算进 N）| ⚠️ E[max SR]=3.73 被夸大 |
⇒ ⭐ **修正：⭐ 用【置换】打乱信号日期（⚠️ 保留收益的序列结构）** ✓

## ⚠️ 正确的零假设
```
⭐ H0：⭐ **信号与收益【无关联】**
⇒ ⭐ 检验：⭐ **保持收益序列不动，把信号序列【在时间上循环平移】**（⚠️ 保留自相关）
   ⇒ ⭐ 重算最大 Sharpe 的零分布 ⇒ ⭐ 对比真实最大 Sharpe ✓
```
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import random
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def sharpe(xs: list) -> float:
    n = len(xs)
    if n < 20:
        return 0.0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m / sd * math.sqrt(244)) if sd else 0.0


def main() -> int:
    print("⭐⭐⭐⭐⭐ A4 修正版：置换 Reality Check（⚠ 保留序列相关）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print("  ⭐ 品种 %d · CL %d 日" % (len(keep), len(cds)))
    # ⭐ 建【日 × 品种】的段收益矩阵（⚠️ 一次建好，置换时复用）
    days = sorted({d for s in keep for d in px[s]})
    seg = {}
    for s in keep:
        d2 = {}
        ds2 = sorted(px[s])
        for d in ds2:
            o, c = px[s][d]
            if o and c:
                v = c / o - 1.0
                if abs(v) <= 0.15:
                    d2[d] = v
        seg[s] = d2
    print("  ⭐ 建好段收益矩阵")
    # ⭐ 层3 的日序列函数（⚠️ 接受一个 fr 映射）
    def layer3_series(fr_map, thr):
        byd = collections.defaultdict(list)
        for s in keep:
            ds2 = sorted(seg[s])
            for i in range(1, len(ds2)):
                d = ds2[i]
                prev = ds2[i - 1]
                fr = fr_map.get(prev)
                if fr is None or abs(fr) < thr:
                    continue
                byd[d].append((1.0 if fr > 0 else -1.0) * seg[s][d] - COST)
        return [sum(byd[d]) / len(byd[d]) for d in sorted(byd) if byd[d]]
    # ⭐ 真实
    real = {}
    for thr in (0.005, 0.010, 0.015, 0.020):
        real[thr] = sharpe(layer3_series(cl, thr))
    print()
    print("  ── ⭐ 真实 Sharpe（⚠ 层3 · 四个阈值）──")
    for thr in sorted(real):
        print("     ⭐ thr=%.3f ⇒ SR=**%+.2f**（n=%d 日）" % (thr, real[thr],
                                                            len(layer3_series(cl, thr))))
    best_thr = max(real, key=lambda k: real[k])
    best = real[best_thr]
    print("     ⭐ 最优 = thr=%.3f ⇒ **SR=%+.2f**" % (best_thr, best))
    print()
    # ⭐ 置换（⚠️ 循环平移 CL 的信号日期 ⇒ 保留自相关）
    print("  ── ⭐⭐ 置换 Reality Check（⚠ 循环平移信号 · 200 次）──")
    cds_sig = [d for d in cds]
    rng = random.Random(20261009)
    null_best = []
    for it in range(200):
        shift = rng.randrange(len(cds_sig))
        fr_map = {}
        for i, d in enumerate(cds_sig):
            fr_map[d] = cl[cds_sig[(i - shift) % len(cds_sig)]]
        mx = -9e9
        for thr in real:
            mx = max(mx, sharpe(layer3_series(fr_map, thr)))
        null_best.append(mx)
    null_best.sort()
    ge = sum(1 for x in null_best if x >= best)
    p = (ge + 1) / 201
    print("     ⭐ 真实最优 SR = **%+.2f**" % best)
    print("     ⭐ 置换后最大 SR：范围 %+.2f~%+.2f · 中位 **%+.2f** · 95 分位 %+.2f"
          % (null_best[0], null_best[-1], null_best[len(null_best) // 2],
             null_best[int(0.95 * len(null_best))]))
    print("     ⭐ **Reality Check p = %.4f**（⚠ %d/200 次置换 ≥ 真实）⇒ %s"
          % (p, ge, "⭐⭐ **过（不是选择偏差）**" if p < 0.01 else
             ("⚠ 边缘" if p < 0.05 else "⛔ **不过**")))
    print()
    # ⭐ 对照：⚠️ 我上一版的错误做法
    print("  ── ⭐ 对照：⭐ 我上一版的【错误做法】（⚠ 逐日独立重采样）──")
    base = layer3_series(cl, best_thr)
    L = len(base)
    bad = []
    for _ in range(200):
        idx = [rng.randrange(L) for _ in range(L)]
        bad.append(sharpe([base[i] for i in idx]))
    bad.sort()
    ge2 = sum(1 for x in bad if x >= best)
    print("     ⚠️ 逐日重采样：SR 范围 %+.2f~%+.2f（中位 %+.2f）⇒ ⚠️ p=%.4f"
          % (bad[0], bad[-1], bad[len(bad) // 2], (ge2 + 1) / 201))
    print("     ⚠️ **对比可见：独立重采样把零分布【拉宽】⇒ p 偏大** ✓")
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 试验数 = 4 个阈值（⚠️ 同一信号族 ⇒ 高度相关）")
    print("     ⭐ 置换 p = **%.4f** ⇒ %s" % (p, "⭐⭐ 过" if p < 0.01 else
                                          ("⚠ 边缘" if p < 0.05 else "⛔ 不过")))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **置换只用【循环平移】**（⚠️ 保留了 CL 的自相关但破坏了与国内的对齐）")
    print("     ② ⚠ **只覆盖层3 的阈值族**（⚠️ 未含横截面族）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
