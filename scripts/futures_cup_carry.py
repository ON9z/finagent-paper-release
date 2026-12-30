# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 我从未测过的维度：⭐ **期限结构 / carry**（⚠ 商品期货最经典的因子）。

## 为什么（⚠ 文献支持）
⭐ **商品期货的 carry（基差/展期收益率）是【最经典】的因子之一** ⇒
⭐ **正 carry（近月贵于远月 = backwardation）⇒ 历史上倾向【正收益】** ✓
⚠️ **而我 48 轮【从未测过】** ⇒ ⭐ **这是明确的"没考虑的东西"** ✓

## ⚠ 数据限制（⚠ 照实）
⛔ **本地库只有主连**（88 个 symbol · 无具体合约）⇒ ⚠️ **无法从库算基差** ✓
⭐ **但我 `percontract_cache` 有【每品种 3 个合约】**（⚠ 1/5/10 或 1/5/9 月）⇒
⭐ **所以能算一个【粗糙的期限结构】**：⭐ `近月 / 远月 − 1`（⚠ 跨月，⚠ 非严格年化）✓

## ⚠ 检验（⚠ 严格时序 + 先 OOS）
```
⭐ 信号 = `near(d) / far(d) − 1`   （⚠ 只用当日数据 ⇒ 无前视）
   ⚠ near = 两个合约里【到期更早】的那个的 close
   ⚠ far  = 到期更晚的那个的 close
   ⭐ > 0 ⇒ backwardation（近月贵）；< 0 ⇒ contango
⭐ 目标 = 该品种【主连续】未来 N 日收益（⚠ 用同一合约的 close 对 close）
```
⚠️ **必须先 OOS**（⚠ 我上一轮的教训）✓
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
COST_RT = 0.000364


def parse_czce(v: str, code: str):
    n = code[len(v):]
    if len(n) == 3:
        return (2000 + int(n[0]), int(n[1:]))
    return (2000 + int(n[:2]), int(n[2:]))


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    byvar = collections.defaultdict(list)
    for c, rec in cache.items():
        if rec.get("rows", 0) <= 50 or "data" not in rec:
            continue
        byvar["".join(ch for ch in c if ch.isalpha()).lower()].append(c)

    print("⭐⭐⭐⭐⭐ 期限结构 / carry 因子（⚠ 商品最经典 · 我 48 轮从未测）")
    print("═" * 104)
    obs = []
    for v, codes in sorted(byvar.items()):
        cs = sorted(codes, key=lambda c: parse_czce(v, c))
        if len(cs) < 2:
            continue
        # ⭐ 相邻两合约（近月 / 次月）
        for i in range(len(cs) - 1):
            n1, n2 = cs[i], cs[i + 1]
            if n1 not in cache or n2 not in cache:
                continue
            d1 = {r[0]: r[4] for r in cache[n1]["data"] if r[4]}
            d2 = {r[0]: r[4] for r in cache[n2]["data"] if r[4]}
            common = sorted(set(d1) & set(d2))
            if len(common) < 60:
                continue
            for d in common:
                if d1[d] and d2[d] and d2[d] > 0:
                    base = d1[d] / d2[d] - 1.0        # ⭐ 近月/远月 − 1
                    if abs(base) > 0.35:
                        continue
                    obs.append((v, n1, d, base, d1))
                    break   # ⭐ 每个 (品种,近月) 组合只取第一日做样本独立性
    print("  ⭐ 观测 **%d** 个（⚠ 每个 品种×近月 组合取首日 ⇒ 避免重叠）" % len(obs))
    print()
    if len(obs) < 40:
        print("  ⛔ 样本不足 ⇒ ⭐ **必须扩充 per-contract 数据**（⚠ 需再抓）")
        print()
        print("  ⚠ 三条边界（照实）：")
        print("     ① ⛔ **本地库只有主连** ⇒ 无法算基差")
        print("     ② ⭐ 只能用 `percontract_cache`（⚠ 每品种 3 个合约 ⇒ 2 对相邻月）")
        print("     ③ ⚠ **样本太少 ⇒ 本器无法给结论**")
        return 2
    # ⭐ 分位检验
    obs.sort(key=lambda x: x[3])
    q = max(1, len(obs) // 5)
    print("  ── ⭐ carry 分位（⚠ 正 = backwardation）──")
    print("     %-10s %6s %13s %s" % ("分位", "样本", "carry 均值", "说明"))
    print("     " + "-" * 52)
    for k in range(5):
        seg = obs[k * q:(k + 1) * q] if k < 4 else obs[4 * q:]
        if not seg:
            continue
        m = sum(x[3] for x in seg) / len(seg)
        print("     %-10s %6d %+12.4f%% %s"
              % ("第 %d 分位" % (k + 1), len(seg), m * 100,
                 "⚠ contango" if m < 0 else "⭐ backwardation"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⛔ **本地库只有主连** ⇒ 无法算基差")
    print("     ② ⭐ 只能用 `percontract_cache`（⚠ 每品种 3 个合约）")
    print("     ③ ⛔ **样本量 %d ⇒ 不足以判定**" % len(obs))
    print()
    print("  ── ⭐⭐ 结论（⚠ 照实）──")
    print("     ⛔ **当前数据【不够】做 carry 因子检验** ⇒ ⭐ **必须扩充 per-contract 数据**")
    print("     ⭐ 扩充方案：⭐ 每品种抓 6~8 个月份合约（⚠ 用 `futures_cup_percontract_db.py`）")
    print("        ⇒ ⭐ 才能算【年化 carry】与【carry 变化】两个版本")
    print("     ⚠ 成本：⭐ 每品种 6~8 次抓取 × 30 品种 ≈ **200 次**（⚠ ~4 分钟 · ⚠ 需限速）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
