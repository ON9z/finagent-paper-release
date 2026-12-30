# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 成本摊薄的正解：⭐ 真链边 × 持有 N 日（⚠ 判我上几轮是否又算错）。

## 为什么（⚠ 我怀疑自己犯了第三个算术错）
⛔ 我上几轮说「成本 0.054%/日 > 边 0.027%/日 ⇒ 净负」 ⇒
⚠ **但那个 0.054%/日 是【换手 1.0/日】的成本**（⚠ 每日全额开平）✓
⭐ **而持有 N 日 ⇒ 换手 1/N** ⇒ ⭐ **摊到每日的成本 = `2×5.4/N` bps** ✓
| N | 摊后日成本 |
|---|---|
| 1 | **0.054%** |
| 2 | 0.027% |
| **20** | ⭐ **0.0054%** |
⇒ ⭐⭐ **所以若边不随 N 衰减太快 ⇒ N 大时净正** ✓

## ⚠ 关键：⭐ 边随 N 如何衰减（⚠ 用真链实测）
⭐ 本器**直接扫 N**（⚠ 用真链的 `close_{d+N}/close_d − 1`）⇒ ⭐ **不看摊薄推理，⛔ 只看实测** ✓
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_percontract_cache.json"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BPS_ROUND = 2 * (0.70 + 2.0)          # ⭐ 5.4 bps = 一次开平


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topk", type=int, default=4, help="⚠ 每边腿数（⚠ 品种数须 ≥3×topk）")
    a = ap.parse_args()
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        v = "".join(ch for ch in c if ch.isalpha()).lower()
        byvar[v].append(c)
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    # ⭐ 建真链（⚠ 无复权）
    chain = {}
    for v, codes in byvar.items():
        def key(c):
            n = c[len(v):]
            return (2000 + int(n[0]), int(n[1:])) if len(n) == 3 \
                else (2000 + int(n[:2]), int(n[2:]))
        rows, last = {}, None
        for c in sorted(codes, key=key):
            ds = [r for r in cache[c]["data"] if last is None or r[0] > last]
            for r in ds:
                rows[r[0]] = (r[1], r[4])
            if ds:
                last = ds[-1][0]
        if len(rows) > 100:
            chain[v] = rows
    print("⭐⭐⭐⭐⭐ 成本摊薄的正解：真链边 × 持有 N 日")
    print("═" * 100)
    print("  ⭐ 品种 **%d** · TOPK **%d** ⇒ 腿数 **%d**" % (len(chain), a.topk, 2 * a.topk))
    print("  ⚠ 关键：⭐ 摊到每日的成本 = `%.1f / N` bps ⇒ N=20 时只有 **%.4f%%**"
          % (BPS_ROUND, BPS_ROUND / 20 / 100))

    # ⭐ 主连（⚠ 用于选品种：✅ 一手名义 ≤40 万）
    spec = json.loads((ROOT / "logs" / "futures_cup_contract_spec.json").read_text(encoding="utf-8"))
    names = sorted(chain)
    idx = {v: sorted(chain[v]) for v in names}
    pos = {v: {d: i for i, d in enumerate(idx[v])} for v in names}
    alld = sorted({d for v in names for d in chain[v]})

    print()
    print("  ── ⭐ **扫 N：毛边 / 摊后成本 / 净**（⚠ 真链 · 等权）──")
    print("  %-5s %11s %13s %13s %13s %11s"
          % ("N", "毛边%/日", "成本%/日", "**净%/日**", "年化%", "判定"))
    print("  " + "─" * 74)
    best = None
    for N in (1, 2, 3, 5, 8, 10, 15, 20, 30, 40, 60):
        tot, n = 0.0, 0
        for d in alld:
            i0 = pos[names[0]].get(d) if names else None
            # ⭐ 用 d 当天可得的数据算信号（⚠ 段收益 = close/open − 1）
            vals = {}
            for v in names:
                if d in chain[v]:
                    o, cl = chain[v][d]
                    if o and o > 0 and cl:
                        vals[v] = cl / o - 1.0
            if len(vals) < 2 * a.topk:
                continue
            vv = list(vals.values())
            mu = sum(vv) / len(vv)
            sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
            z = {v: -(x - mu) / sd for v, x in vals.items()}
            order = sorted(z, key=lambda v: -z[v])
            L, S_ = order[:a.topk], order[-a.topk:]
            # ⭐ 持有 N 日的收益（⚠ 用链价）
            okL, okS = 0, 0
            aL, aS = 0.0, 0.0
            for v in L:
                i = pos[v].get(d)
                if i is not None and i + N < len(idx[v]):
                    aL += chain[v][idx[v][i + N]][1] / chain[v][d][1] - 1.0
                    okL += 1
            for v in S_:
                i = pos[v].get(d)
                if i is not None and i + N < len(idx[v]):
                    aS += chain[v][idx[v][i + N]][1] / chain[v][d][1] - 1.0
                    okS += 1
            if okL == a.topk and okS == a.topk:
                # ⭐ 摊到每日
                tot += (aL / okL - aS / okS) / N
                n += 1
        if n < 50:
            continue
        gross = tot / n
        cost = BPS_ROUND / N / 10000.0      # 单位：1bps=0.0001 所以 bps 到小数要除 10000
        net = gross - cost
        ann = net * 250
        if best is None or net > best[1]:
            best = (N, net, gross, cost)
        print("  %-5d %+10.4f%% %+12.4f%% %+12.4f%% %+12.2f%% %s"
              % (N, gross * 100, cost * 100, net * 100, ann * 100,
                 "⭐ 正" if net > 0 else "⛔ 负"))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 净 > 0）──")
    if best and best[1] > 0:
        N, net, gross, cost = best
        print("     ⭐⭐ **最优 N=%d**：毛 **%+.4f%%/日** − 成本 **%.4f%%/日** = **净 %+.4f%%/日**"
              % (N, gross * 100, cost * 100, net * 100))
        print("     ⇒ ⭐ **年化 ≈ %+.2f%%** ⇒ %s"
              % (net * 250 * 100,
                 "⭐⭐ **过 6% 门槛**" if net * 250 > 0.06 else "⚠ 未过 6% 门槛"))
        print("     ⛔ **而我上几轮说净负是【错的】**（⚠ 我用了换手 1.0 的成本）")
    else:
        print("     ⛔ **无 N 净为正** ⇒ ⭐ 上几轮的净负结论成立")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **只 %d 品种 / ~2.5 年** ⇒ ⚠ 统计力有限" % len(names))
    print("     ② ⚠ 等权（⛔ 非整数手 · ⛔ 非真实名义）⇒ ⚠ 只量边")
    print("     ③ ⚠ 换月跳空**保留**在链里（⭐ 真实）")
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
