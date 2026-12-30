# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 我从未测过的因素：⭐ **长假后跳空的可预测性**（⚠ 今天正命中）。

## 为什么（⚠ 由今天的实况推出）
⭐ **2026-10-08（国庆 8 天休市后首日）能化系暴涨 6.9~10.2%**（⚠ 实测）⇒
⚠️ **而我【从未测过】"长假后跳空 + 后续收益"这个组合** ✓
⭐ **数据里有 44 次长假**（⚠ 间隔 ≥5 自然日）⇒ ⭐ **样本够检验** ✓

## ⚠ 两个可检验假设
| # | 假设 | 检验 |
|---|---|---|
| **H1** | ⭐ **长假后跳空【反转】** | ⭐ `跳空` 与 `后续收益` 负相关 |
| **H2** | ⭐ **长假后跳空【延续】** | ⭐ 正相关 |
| **H0** | ⛔ **无关系** | ⭐ 相关 ≈ 0 |

## ⚠ 数据源（⚠ 用无复权的逐合约链 · 避免复权污染）
⭐ 用 `logs/futures_cup_percontract_cache.json`（⚠ 208 合约 / 20 品种）✓
⭐ **跳空** = `open(长假后首日) / close(长假前最后日) − 1`（⚠ `open` = 21:00 夜盘开盘）✓
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_percontract_cache.json"
HOLIDAY_MIN = 5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-n", type=int, default=25)
    a = ap.parse_args()
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        byvar["".join(ch for ch in c if ch.isalpha()).lower()].append(c)
    # ⭐ 建无复权链（⚠ 同轮 27 的做法）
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
                rows[r[0]] = (r[1], r[4])          # ⭐ (open, close)
            if ds:
                last = ds[-1][0]
        if len(rows) > 100:
            chain[v] = rows
    print("⭐⭐⭐⭐⭐ 长假后跳空的可预测性（⚠ 我从未测过的因素）")
    print("═" * 104)
    print("  ⭐ 品种 **%d** · 长假定义 = ⭐ 交易日间隔 ≥ **%d** 自然日"
          % (len(chain), HOLIDAY_MIN))

    # ⭐ 找长假后首日（⚠ 用任一品种的日期轴）
    alld = sorted({d for s in chain.values() for d in s})
    gaps = []
    for i in range(1, len(alld)):
        a1 = dt.date.fromisoformat(alld[i - 1])
        b1 = dt.date.fromisoformat(alld[i])
        if (b1 - a1).days >= HOLIDAY_MIN:
            gaps.append((alld[i - 1], alld[i]))
    print("  ⭐ 长假后首日 **%d** 个" % len(gaps))
    print()
    print("  ── ⭐ 每个长假后的横截面（⚠ 跳空 vs 后续收益）──")
    print("  %-12s %5s %14s %14s %14s"
          % ("长假后首日", "品种", "跳空均值%", "次日收益%", "5日收益%"))
    print("  " + "─" * 66)
    allgap, allr1, allr5 = [], [], []
    for prev, cur in gaps:
        gs, r1s, r5s = [], [], []
        for v, rows in chain.items():
            ds = sorted(rows)
            if cur not in rows or prev not in rows:
                continue
            i = ds.index(cur)
            if i < 1 or i + 5 >= len(ds):
                continue
            pc = rows[prev][1]
            op, cl = rows[cur]
            if not pc or not op:
                continue
            g = op / pc - 1.0
            # ⭐ 后续收益（⚠ 从长假后首日【收盘】算 ⇒ 可交易）
            r1 = rows[ds[i + 1]][1] / cl - 1.0
            r5 = rows[ds[i + 5]][1] / cl - 1.0
            if abs(g) > 0.15 or abs(r1) > 0.15:
                continue
            gs.append(g)
            r1s.append(r1)
            r5s.append(r5)
        if len(gs) < 5:
            continue
        g, r1, r5 = sum(gs) / len(gs), sum(r1s) / len(r1s), sum(r5s) / len(r5s)
        allgap += gs
        allr1 += r1s
        allr5 += r5s
        print("  %-12s %5d %+13.3f%% %+13.3f%% %+13.3f%%"
              % (cur, len(gs), g * 100, r1 * 100, r5 * 100))
    print()
    print("  ── ⭐⭐⭐ 合计（⚠ 逐观测，不是逐假期均值）──")
    n = len(allgap)
    print("     ⭐ 观测数 **%d**（⚠ %d 个长假 × 品种）" % (n, len(gaps)))
    if n < a.min_n:
        print("     ⛔ 样本不足")
        return 2
    for name, ys in (("次日收益", allr1), ("5日收益", allr5)):
        mg = sum(allgap) / n
        my = sum(ys) / n
        cov = sum((p - mg) * (q - my) for p, q in zip(allgap, ys))
        sg = sum((p - mg) ** 2 for p in allgap) ** 0.5
        sy = sum((q - my) ** 2 for q in ys) ** 0.5
        corr = cov / (sg * sy) if sg * sy else 0.0
        # ⭐ 分组：跳空为正 vs 为负
        pub = [y for g, y in zip(allgap, ys) if g > 0.005]
        pdn = [y for g, y in zip(allgap, ys) if g < -0.005]
        print()
        print("     ── %s ──" % name)
        print("        ⭐ 跳空 vs 收益相关 = **%+.4f**（⚠ 负 ⇒ 反转 · 正 ⇒ 延续）" % corr)
        print("        ⭐ **跳空 >+0.5%% 的 %d 个** ⇒ 平均后续 **%+.3f%%**"
              % (len(pub), 100 * sum(pub) / len(pub) if pub else 0))
        print("        ⭐ **跳空 <-0.5%% 的 %d 个** ⇒ 平均后续 **%+.3f%%**"
              % (len(pdn), 100 * sum(pdn) / len(pdn) if pdn else 0))
        if pub and pdn:
            sp = sum(pub) / len(pub) - sum(pdn) / len(pdn)
            # ⭐ 差的标准误
            vp = sum((y - sum(pub) / len(pub)) ** 2 for y in pub) / max(len(pub) - 1, 1)
            vn = sum((y - sum(pdn) / len(pdn)) ** 2 for y in pdn) / max(len(pdn) - 1, 1)
            se = math.sqrt(vp / len(pub) + vn / len(pdn))
            t = sp / se if se else 0.0
            print("        ⭐ **多空差 = %+.3f%% / t = %+.2f**" % (sp * 100, t))
            if abs(t) > 2:
                print("        ⇒ ⭐⭐ **显著（|t|>2）**")
            else:
                print("        ⇒ ⚠ **不显著（|t|<2）**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **只 %d 个长假**（⚠ 样本有限）" % len(gaps))
    print("     ② ⚠ **只 %d 品种**（⚠ 无复权链的极限）" % len(chain))
    print("     ③ ⚠ **未扣成本**（⚠ 但长假次数少 ⇒ 成本占比可算）")
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
