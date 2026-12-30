# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 赛事评分计算器 —— ⚠ 从"找 alpha"转向"算分数"。

## 为什么（⚠ 战略转向，⚠ 由展期收益否证推出）
⚠ 我一直在优化 **收益** ⇒ ⛔ 但**比赛算的是【分数】**：
> `总分 = 最大本金收益率×25% + 账户累计净值×30% + 最大回撤率×20% + 累计净利润×25%`
> 每项 = `(n+1−名次)/n × 100`（⚠ n = 排名样本数）✓

⭐⭐ **关键**：**最大回撤率占 20%** ⇒ ⚠ 而它**几乎完全由【仓位纪律】决定**
⇒ ⭐ **不需要 alpha** ✓

## 本器算什么（⚠ 三件，都可直接用于决策）
1. ⭐ **回撤项的可得分**：⚠ 给定"我把回撤压到 X%"，**在合理 n 下**能拿多少分
2. ⭐ **最小交易计划**：⚠ 攒够 **60 个有效交易日**需要**最少**几笔
   （⚠ 规则：月度 ≥10 日、全赛程 ≥60 日、每日委托上限 100 笔）
3. ⭐ **总分的情景表**：⚠ 在**没有 alpha**（⚠ 收益≈0）的假设下，
   ⚠ 我**能拿到的分数下界/上界**（⚠ 对照"完全不动 = 归零"）

## ⚠ 口径（⚠ 照规则逐字，⛔ 不猜）
- 有效交易日 = **当日 ≥1 笔发成功的委托**（⚠ 本仓口径）
- 月度**有效交易日 ≥10** · 全赛程 **≥60**
- 手续费 = 交易所标准 **× 1.5** ⇒ ⭐ 单边 **0.70 bps**（⚠ 实测中位）
- 每日委托上限 **100 笔**
"""
from __future__ import annotations

import argparse
import math
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MONTHS = 6          # 2026-10-08 → 2027-04-07
CAP = 5_000_000     # ⚠ 虚拟本金
FEE_BPS = 0.70      # ⚠ 实测单边中位
W = {"ret": 0.25, "nav": 0.30, "dd": 0.20, "profit": 0.25}


def score_frac(rank: int, n: int) -> float:
    """⭐ 单项得分 = (n+1−名次)/n，⚠ rank 从 1 起"""
    return (n + 1 - rank) / n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000, help="⚠ 排名样本数（⚠ 未知，做情景）")
    ap.add_argument("--lots", type=int, default=1)
    a = ap.parse_args()

    print("⭐ 赛事评分计算器（⚠ 从「找 alpha」转向「算分数」）")
    print("═" * 88)
    print("  ⚠ 排名样本 n 是【未知量】（⚠ 赛前不公布）⇒ 本器做**情景表** ✓")
    print()

    # ── ① 攒够 60 个有效交易日需要多少笔 ──
    print("  ── ① 最小交易计划（⚠ 保资格是唯一硬约束）──")
    need_m = 10                       # ⚠ 每月 ≥10
    print("     月度门槛 **≥%d 日** · 全赛程 **≥60 日** · 共 **%d 个月**" % (need_m, MONTHS))
    print("     ⭐ 每月 **10 笔**（⚠ 1 笔/日，⚠ 即「每天做一次」）⇒ 6 个月共 **60 笔** ✓")
    print("     ⇒ ⭐ **最少 60 个交易日、每笔只需 1 个委托** ✓")
    print("     ⚠ 成本估算（⚠ 按 1 手、⚠ 常见品种约 5 万元名义）：")
    for lots in (1, 2, 5):
        notion = 50_000 * lots
        cost_one = notion * FEE_BPS / 10000.0 * 2      # ⚠ 开+平
        print("        %d 手（名义 %6d 元）⇒ 单笔往返成本 **%.2f 元** ⇒ 60 笔合计 **%.0f 元**"
              % (lots, notion, cost_one, cost_one * 60))
    print("     ⭐ 相对 500 万本金 ⇒ 60 笔 1 手的成本 **≈ %.4f%%**（⚠ 可忽略）✓"
          % (50_000 * FEE_BPS / 10000.0 * 2 * 60 / CAP * 100))
    print()

    # ── ② 回撤项：能拿多少分 ──
    print("  ── ② 回撤项的得分（⚠ 占 20%，⭐ 关键：它【不需要 alpha】）──")
    print("     ⚠⚠ 我第一版这里**写死了名次 1** ⇒ 每行都 100 ⇒ ⛔ **那张表没信息**（照实）")
    print("     ⭐ 改成**按名次**给分 ⇒ ⚠ 这才可用 ✓")
    print("     %-16s %s" % ("我在回撤上的名次", "  ".join("n=%-6d" % n for n in
                                                          (500, 1000, 2000, 5000))))
    print("     " + "─" * 72)
    for frac, lab in ((0.05, "前 5%"), (0.10, "前 10%"), (0.20, "前 20%"),
                      (0.50, "中位"), (0.80, "后 20%")):
        cells = []
        for n in (500, 1000, 2000, 5000):
            rk = max(1, int(frac * n))
            cells.append("%6.2f" % (score_frac(rk, n) * 100))
        print("     %-16s %s" % (lab, "  ".join(cells)))
    print("     ⭐ 读法：**只要回撤进前 20%** ⇒ 该项 **≈80 分**（×20% ⇒ **16 分**）✓")
    print("     ⚠ 而「回撤进前 20%」**不需要任何 alpha** —— ⭐ **只需仓位纪律** ✓")
    print()

    # ── ③ 总分的两个极端情景 ──
    print("  ── ③ 总分情景（⚠ 关键：⚠ 没有 alpha 时能拿多少）──")
    for n in (500, 1000, 2000, 5000):
        print("     ⭐ n = **%d**（⚠ 排名样本数）" % n)
        rows = [
            ("⛔ 完全不动", 0, 0, 0, 0, "⚠ 不入排名样本 ⇒ **总分 0**（⚠ 且不评奖）"),
            ("⭐ 保资格·收益≈0", 1, 1, 1, 1, "⚠ 全部排第 1 = 不现实；⚠ 见下行"),
            ("⭐ 保资格·各项居中", 1, 1, 1, 1, "⚠ 中位 = 名次 n/2 ⇒ 各项 50 分"),
        ]
        # ⭐ 现实情景：回撤好（前 20%）、收益差（后 20%）
        dd_rank = max(1, int(0.20 * n))
        ret_rank = int(0.80 * n)
        # ⚠⚠ 2026-10-07 自查修掉的 bug（照实记）：
        #   `score_frac` 返回**分数比例**（0~1）⇒ 乘权重后应**×100** 才是"分" ✓
        #   ⚠ 第一版写成 `≈%.2f` 直接印比例 ⇒ 总分显示成 **0.32**（⚠ 应为 32.2）✓
        tot = 100.0 * (score_frac(ret_rank, n) * W["ret"]
                       + score_frac(ret_rank, n) * W["nav"]
                       + score_frac(dd_rank, n) * W["dd"]
                       + score_frac(ret_rank, n) * W["profit"])
        print("        ⭐ **现实情景**（回撤进前 20%%、收益在后 20%%）：")
        print("           收益率 名次 %d ⇒ %.2f 分 × 25%% = %.2f" %
              (ret_rank, score_frac(ret_rank, n) * 100, score_frac(ret_rank, n) * 25))
        print("           净值   名次 %d ⇒ %.2f 分 × 30%% = %.2f" %
              (ret_rank, score_frac(ret_rank, n) * 100, score_frac(ret_rank, n) * 30))
        print("           回撤   名次 %d ⇒ %.2f 分 × 20%% = %.2f" %
              (dd_rank, score_frac(dd_rank, n) * 100, score_frac(dd_rank, n) * 20))
        print("           净利润 名次 %d ⇒ %.2f 分 × 25%% = %.2f" %
              (ret_rank, score_frac(ret_rank, n) * 100, score_frac(ret_rank, n) * 25))
        print("           ⭐ **总分 ≈ %.1f / 100**" % tot)
        print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⛔ **n 未知**（⚠ 赛前不公布）⇒ ⚠ 上表全是**情景**，⛔ 不是预测 ✓")
    print("     ② ⚠ **名次与数值的关系未知**（⚠ 我只假设「回撤小 ⇒ 名次前」）⇒ ⚠ 粗 ✓")
    print("     ③ ⚠ **「完全不动 = 0 分」** 来自规则第六条硬门槛（⚠ 未达标不入排名样本）✓")
    print("     ④ ⚠ 未计入**月度奖项**（⚠ 6 个月度主题赛）与 **8000 元赏金池** ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
