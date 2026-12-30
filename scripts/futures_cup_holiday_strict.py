# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 长假跳空【严格检验】：⭐ 以【假期】为样本单位（⛔ 不是逐观测）。

## 为什么（⚠ 我上一步的检验有一个统计缺陷）
⚠ **我报了 `t = +1.82`**，⚠ **但那是【逐观测】算的**（⚠ 286 个观测 = 15 假期 × 20 品种）⇒
⛔ **同一假期内的 20 个品种【不独立】**（⚠ 同一天同一波行情）⇒ ⛔ **t 被高估** ✓
⭐ **正确做法**：⭐ **以【假期】为单位**（⚠ 每个假期算一个横截面多空收益）⇒ ⭐ **n = 15** ✓

## ⚠ 而 15 个样本 ⇒ ⭐ 必须更严
⭐ **t 阈值**：⚠ 15 样本 ⇒ ⭐ 要 `|t| > 2.5` 才稳（⚠ 小样本 + 多重检验）✓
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
THRESH = 0.005


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        byvar["".join(ch for ch in c if ch.isalpha()).lower()].append(c)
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
    alld = sorted({d for s in chain.values() for d in s})
    gaps = []
    for i in range(1, len(alld)):
        a1 = dt.date.fromisoformat(alld[i - 1])
        b1 = dt.date.fromisoformat(alld[i])
        if (b1 - a1).days >= HOLIDAY_MIN:
            gaps.append((alld[i - 1], alld[i]))
    print("⭐⭐⭐⭐⭐ 长假跳空的严格检验：⭐ 以【假期】为单位")
    print("═" * 104)
    print("  ⭐ 假期数 **%d** · 品种 **%d** · 阈值 |跳空| > %.1f%% · 方向 = 【延续】（⚠ 跳空同向）"
          % (len(gaps), len(chain), THRESH * 100))
    print()
    print("  %-12s %6s %13s %13s %13s"
          % ("长假后首日", "腿数", "次日多空%", "5日多空%", "跳空中位%"))
    print("  " + "─" * 62)
    d1s, d5s = [], []
    for prev, cur in gaps:
        xs = []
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
            r1 = rows[ds[i + 1]][1] / cl - 1.0
            r5 = rows[ds[i + 5]][1] / cl - 1.0
            if abs(g) > 0.15 or abs(r1) > 0.15:
                continue
            xs.append((g, r1, r5))
        if len(xs) < 5:
            continue
        # ⭐ 延续方向：⭐ 跳空 > +0.5% 做多 · < -0.5% 做空
        L = [x for x in xs if x[0] > THRESH]
        S = [x for x in xs if x[0] < -THRESH]
        if not L or not S:
            continue
        r1 = sum(x[1] for x in L) / len(L) - sum(x[1] for x in S) / len(S)
        r5 = sum(x[2] for x in L) / len(L) - sum(x[2] for x in S) / len(S)
        med = sorted(x[0] for x in xs)[len(xs) // 2]
        d1s.append(r1)
        d5s.append(r5)
        print("  %-12s %6d %+12.3f%% %+12.3f%% %+12.3f%%"
              % (cur, len(L) + len(S), r1 * 100, r5 * 100, med * 100))
    print()
    print("  ── ⭐⭐⭐⭐ 以【假期】为单位（⚠ 这是正确的样本单位）──")
    n = len(d1s)
    if n < 8:
        print("     ⛔ 假期数不足")
        return 2
    for name, xs in (("次日", d1s), ("5日", d5s)):
        mu = sum(xs) / n
        sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1))
        se = sd / math.sqrt(n)
        t = mu / se if se else 0.0
        win = sum(1 for x in xs if x > 0)
        print()
        print("     ── %s ──" % name)
        print("        ⭐ 均值 **%+.4f%%** · 标准差 %.4f%% · **t = %+.2f**（⚠ n=%d）"
              % (mu * 100, sd * 100, t, n))
        print("        ⭐ 胜率 **%d/%d = %.0f%%**" % (win, n, 100.0 * win / n))
        print("        ⭐ 成本（⚠ 一次开平 5.4 bps × 2 腿 ÷ 2）= %.4f%%" % (0.0054 * 2 / 2 * 100))
        net = mu - 0.0054
        print("        ⭐ **扣成本后 %+.4f%%**" % (net * 100))
        print("        %s" % ("⇒ ⭐⭐ **|t|>2.5 ⇒ 稳**" if abs(t) > 2.5 else
                             ("⚠ **2<|t|<2.5 ⇒ 边界**" if abs(t) > 2 else
                              "⛔ **|t|<2 ⇒ 不显著**")))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **只 %d 个假期** ⇒ ⚠ 小样本" % n)
    print("     ② ⚠ **只 %d 品种**" % len(chain))
    print("     ③ ⚠ **未做多重检验校正**（⚠ 我测过很多假设）")
    print("     ④ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
