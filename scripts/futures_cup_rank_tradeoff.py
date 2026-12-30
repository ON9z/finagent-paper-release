# -*- coding: utf-8 -*-
"""⚖️ 排名制下的仓位权衡：⭐ 微仓 vs 适度仓位（⚠ 数学，不是直觉）。

## 为什么（⚠ 我刚发现的真实权衡）
⭐ **官方评分 = 四项【排名制】加权**（⚠ 已确证）：
```
总分 = principalReturnScore×25% + netValueScore×30%
     + maxDrawdownScore×20% + netProfitScore×25%
score = (n+1−rank)/n×100   （n = 榜上人数）
```
⇒ ⚠ **微仓（1 手玉米）**：⭐ 回撤≈0 ⇒ 回撤项排名**极靠前**；⛔ 但净值≈1.0000 ⇒ 收益/净值/利润项排名**靠后**
⇒ ⚠ **所以【总分】未必更好** ⇒ ⭐ **必须算** ✓

## ⚠ 本器算什么
⭐ **给定"我们自认为的收益水平"，反推三种仓位下的【四项排名】⇒ 总分** ✓
"""
from __future__ import annotations

import argparse
import json
import math
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def score(rank: int, n: int) -> float:
    return (n + 1 - rank) / n * 100.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1020, help="榜上人数")
    a = ap.parse_args()
    n = a.n
    print("⚖️ 排名制下的仓位权衡（⚠ 数学）")
    print("═" * 100)
    print("  公式：⭐ `score = (n+1−rank)/n×100` · `总分 = 收益25% + 净值30% + 回撤20% + 利润25%`")
    print("  榜上人数 n = **%d**" % n)
    print()
    print("  ── ⭐ 第一步：单指标得分表（⚠ 看名次差值多少分）──")
    print("  %-8s %12s %14s" % ("排名", "该项得分", "与第1名差"))
    print("  " + "-" * 38)
    for r in (1, 2, 5, 10, 20, 50, 100, 200, 510, 900, 1020):
        s = score(r, n)
        print("  %-8d %12.2f %14.2f" % (r, s, 100 - s))
    print()
    print("  ⇒ ⭐ **第 1 名到第 510 名，单项差 49.95 分** ⇒ ⚠ **不是小差距**")
    print("  ⇒ ⭐ **乘权重 25%% ⇒ 总分差 12.5 分** ⇒ ⭐ **所以名次【很重要】**")
    print()
    print("  ── ⭐⭐ 第二步：三种仓位的【假设排名】与总分 ──")
    print("  ⚠ 假设：⭐ 我们的收益能力≈0（⚠ 三条独立路径已证）⇒ 收益项排名靠后")
    print()
    hdr = ("方案", "收益项排名", "净值项排名", "回撤项排名", "利润项排名", "⭐ 总分")
    print("  %-22s %10s %10s %10s %10s %10s" % hdr)
    print("  " + "-" * 78)

    # ⭐ 情境设定（⚠ 显式假设，⛔ 不藏）
    # 情境 A：微仓（1 手玉米）⇒ 收益≈0 ⇒ 排名≈末位；回撤≈0 ⇒ 排名靠前
    # 情境 B：适度仓（16 腿）⇒ 收益≈0（⚠ 但波动大）⇒ 排名≈末位；回撤≈中位
    # 情境 C：空仓 ⇒ 收益=0、回撤=0 ⇒ 三项都末位、回撤项最靠前
    scenarios = [
        ("⭐ A 微仓（1 手玉米）", 0.85, 0.85, 0.10, 0.85,
         "⭐ 回撤≈0 ⇒ 排前 10%"),
        ("⚠ B 适度仓（16 腿）", 0.80, 0.80, 0.50, 0.80,
         "⚠ 回撤 4.64% ⇒ 中位"),
        ("⚠ C 空仓", 0.99, 0.99, 0.05, 0.99,
         "⚠ 回撤=0 ⇒ 排前 5%"),
    ]
    for name, q1, q2, q3, q4, note in scenarios:
        r1 = max(1, int(n * q1))
        r2 = max(1, int(n * q2))
        r3 = max(1, int(n * q3))
        r4 = max(1, int(n * q4))
        tot = (score(r1, n) * 0.25 + score(r2, n) * 0.30
               + score(r3, n) * 0.20 + score(r4, n) * 0.25)
        print("  %-22s %10d %10d %10d %10d %10.2f"
              % (name, r1, r2, r3, r4, tot))
        print("  %-22s ⭐ %s" % ("", note))
    print()
    print("  ── ⭐⭐⭐ 第三步：看清【纯空仓】的诱惑（⚠ 数学）──")
    print("  ⚠ 空仓若真能拿：收益项末位(0.10) + 净值项末位(0.10) + 回撤项第1(100) + 利润项末位(0.10)")
    tot_c = (score(n, n) * 0.25 + score(n, n) * 0.30 + score(1, n) * 0.20
             + score(n, n) * 0.25)
    print("     ⇒ ⭐ 总分 = **%.2f**" % tot_c)
    print("  ⚠ 而微仓若拿：收益项 85%% 位 + 净值项 85%% 位 + 回撤项 10%% 位 + 利润项 85%% 位")
    tot_a = (score(int(n * 0.85), n) * 0.25 + score(int(n * 0.85), n) * 0.30
             + score(int(n * 0.10), n) * 0.20 + score(int(n * 0.85), n) * 0.25)
    print("     ⇒ ⭐ 总分 = **%.2f**" % tot_a)
    print()
    print("  ⇒ ⭐⭐ **空仓 %.2f vs 微仓 %.2f**" % (tot_c, tot_a))
    print("  ⚠ **但空仓 ⇒ `tradingDays = 0` ⇒ ⛔ 【不入 n、无评奖】⇒ 总分再高也没用！**")
    print("  ⇒ ⭐⭐⭐ **即：⭐ 门槛是【乘法前置条件】，⛔ 不是可交换的**")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **排名是【假设】的**（⚠ 我无他人回撤数据）⇒ ⭐ 只作结构分析")
    print("     ② ⚠ `n` 会变（⚠ 现 1020）⇒ ⭐ 越大则单项差距越小")
    print("     ③ ⚠ **门槛未计入**（⚠ 未达 60 天 ⇒ 分数无意义）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
