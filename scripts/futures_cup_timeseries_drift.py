# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 我从未测过的方向：⭐ **时序漂移**（⛔ 不是横截面）。

## 为什么（⚠ 由"跳空延续"推广）
⭐ **轮 45 发现**：⭐ **长假后跳空【延续】**（⚠ 次日 t=+1.82 · 5 日 **t=+1.96 · 胜率 71%**）✓
⚠️ **但我只在【44 个长假】上测过** ⇒ ⭐ **而"跳空"每天都发生** ⇒
⭐⭐ **所以该测【日度跳空】**（⚠ 样本大 ~100 倍）⇒ ⭐ **而且它是【时序】信号（可做绝对收益）** ✓
⚠️ **而我此前 47 轮【只测横截面】**（⚠ top−bottom ⇒ ⚠ 那只能做相对收益）✓

## ⚠ 信号（⚠ 严格时序：只用【已收盘】数据）
```
⭐ 跳空 = open(d) / close(d−1) − 1      （⚠ open(d) = 21:00(d−1) 夜盘开盘 ⇒ ⚠ 已知）
⭐ 日收益 = close(d) / open(d) − 1      （⚠ 持有段：21:00(d−1) → 15:00(d)）
⚠ 但按我的 S4 定论：⭐ 可交易的是 close(d)/close(d−1) − 1 ⇒ ⭐ 两个都算
```
⇒ ⭐ **判据**：⭐ **若跳空与日收益【同号】⇒ 延续 ∃ 边** ✓
"""
from __future__ import annotations

import argparse
import collections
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=str(CACHE))
    a = ap.parse_args()
    p = pathlib.Path(a.cache)
    if not p.exists():
        print("⛔ 无缓存：%s" % p)
        return 2
    cache = json.loads(p.read_text(encoding="utf-8"))
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        byvar["".join(ch for ch in c if ch.isalpha()).lower()].append(c)

    print("⭐⭐⭐⭐⭐ 时序漂移：跳空 ⇄ 日收益（⚠ 我从未测过的方向）")
    print("═" * 104)
    print("  ⭐ 信号 = `open(d)/close(d−1) − 1`（跳空）⇒ ⭐ 预测 `close(d)/open(d) − 1`（日段）")
    print("  ⭐ 判据：⭐ 同号 ⇒ **延续**；反号 ⇒ **反转**")
    print()
    print("  %-6s %7s %10s %10s %10s %10s %9s"
          % ("品种", "样本", "跳空均值", "日段均值", "相关", "t(相关)", "判定"))
    print("  " + "─" * 76)
    allg, allr = [], []
    for v, codes in sorted(byvar.items()):
        def key(c):
            n = c[len(v):]
            return (2000 + int(n[0]), int(n[1:])) if len(n) == 3 \
                else (2000 + int(n[:2]), int(n[2:]))
        rows, last = {}, None
        for c in sorted(codes, key=key):
            ds = [r for r in cache[c]["data"] if last is None or r[0] > last]
            for r in ds:
                rows[r[0]] = (r[1], r[4])       # (open, close)
            if ds:
                last = ds[-1][0]
        ds = sorted(rows)
        if len(ds) < 100:
            continue
        g, rr = [], []
        for i in range(1, len(ds)):
            pc = rows[ds[i - 1]][1]
            op, cl = rows[ds[i]]
            if not pc or not op or pc <= 0:
                continue
            gj = op / pc - 1.0
            rd = cl / op - 1.0
            if abs(gj) > 0.12 or abs(rd) > 0.12:
                continue
            g.append(gj)
            rr.append(rd)
        if len(g) < 80:
            continue
        n = len(g)
        mg, mr = sum(g) / n, sum(rr) / n
        cov = sum((x - mg) * (y - mr) for x, y in zip(g, rr))
        sg = math.sqrt(sum((x - mg) ** 2 for x in g))
        sr = math.sqrt(sum((y - mr) ** 2 for y in rr))
        corr = cov / (sg * sr) if sg * sr else 0.0
        t = corr * math.sqrt((n - 2) / max(1e-9, 1 - corr * corr)) if abs(corr) < 1 else 0.0
        vd = "⭐ 延续" if corr > 0.05 else ("⚠ 反转" if corr < -0.05 else "—")
        print("  %-6s %7d %+9.4f%% %+9.4f%% %+10.4f %+9.2f %9s"
              % (v, n, mg * 100, mr * 100, corr, t, vd))
        allg += g
        allr += rr
    print()
    if not allg:
        print("  ⛔ 无样本")
        return 3
    n = len(allg)
    mg, mr = sum(allg) / n, sum(allr) / n
    cov = sum((x - mg) * (y - mr) for x, y in zip(allg, allr))
    sg = math.sqrt(sum((x - mg) ** 2 for x in allg))
    sr = math.sqrt(sum((y - mr) ** 2 for y in allr))
    corr = cov / (sg * sr) if sg * sr else 0.0
    t = corr * math.sqrt((n - 2) / max(1e-9, 1 - corr * corr)) if abs(corr) < 1 else 0.0
    print("  ── ⭐⭐⭐ 合计（⚠ %d 个观测）──" % n)
    print("     ⭐ 跳空均值 %+.4f%% · 日段均值 %+.4f%% · 相关 **%+.4f** · t **%+.2f**"
          % (mg * 100, mr * 100, corr, t))
    print()
    # ⭐ 分位分组（⚠ 这才是可交易的）
    print("  ── ⭐⭐ 分组检验（⚠ 按跳空分位 ⇒ 看日段收益）──")
    srt = sorted(zip(allg, allr))
    q = n // 10
    print("     %-14s %10s %14s %14s" % ("跳空分位", "样本", "跳空均值", "⭐ 日段均值"))
    print("     " + "-" * 56)
    for k in range(10):
        seg = srt[k * q:(k + 1) * q] if k < 9 else srt[9 * q:]
        if not seg:
            continue
        a1 = sum(x for x, _ in seg) / len(seg)
        a2 = sum(y for _, y in seg) / len(seg)
        print("     %-14s %10d %+13.4f%% %+13.4f%%"
              % ("第 %d 分位" % (k + 1), len(seg), a1 * 100, a2 * 100))
    top = srt[int(0.9 * n):]
    bot = srt[:int(0.1 * n)]
    t1 = sum(y for _, y in top) / len(top)
    b1 = sum(y for _, y in bot) / len(bot)
    sd_t = math.sqrt(sum((y - t1) ** 2 for _, y in top) / max(len(top) - 1, 1))
    sd_b = math.sqrt(sum((y - b1) ** 2 for _, y in bot) / max(len(bot) - 1, 1))
    se = math.sqrt(sd_t ** 2 / len(top) + sd_b ** 2 / len(bot))
    print()
    print("     ⭐ 跳空最高 10%% ⇒ 日段 **%+.4f%%**；最低 10%% ⇒ 日段 **%+.4f%%**" % (t1 * 100, b1 * 100))
    print("     ⭐ **延续多空差 = %+.4f%% · t = %+.2f**" % ((t1 - b1) * 100, (t1 - b1) / se if se else 0))
    print("     ⚠ 成本（一次开平 2 腿）= %.4f%%" % (0.0054 * 2 * 0.5 * 100))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **只用无复权链**（⚠ %d 品种 · ~2.5 年）" % len(byvar))
    print("     ② ⚠ **未考虑日内**（⚠ `close/open` 是 21:00→15:00 的整段）")
    print("     ③ ⚠ **未剔换月日**（⚠ 换月跳空会污染）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
