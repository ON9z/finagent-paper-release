# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A 路线的赛程排期可行性（⚠ 我确实漏了这一步）。

## 为什么（⚠ 硬门槛是"有效交易日"⇒ 而持仓日才算）
⭐ 硬门槛 = **月度 ≥10 · 全赛程 ≥60 个有效交易日** ✓
⭐ A 路线是**单持仓周期**（⚠ 平仓后才开下一个）⇒ ⭐ **所以开几个周期【决定】有效日数** ✓
⚠ **我一直没算过**：⭐ **6 个月（≈120 交易日）里能用 N=20 开几个周期？** ✓

## ⚠ 排期模型
```
⭐ 赛程可用交易日 T ≈ 122（⚠ 已实测）
⭐ 每周期 = 持仓 N 日 + 建仓日 1 日（⚠ 重叠）⇒ ⭐ 实际推进 N 日
⇒ ⭐ 周期数 = floor(T / N)
⇒ ⭐ 有效日数 = 周期数 × N + (⚠ 首个周期的等待日)
```
⚠ **而首个周期有【等待】**：⭐ 要等信号（⚠ 用当日收盘）⇒ ⭐ **建仓最早 T+1** ✓
"""
from __future__ import annotations

import argparse
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    T = 122            # ⭐ 赛程可用交易日（⚠ 轮 16 实测）
    FIRST_DELAY = 1    # ⭐ 信号日收盘后次日建仓
    print("⭐⭐⭐⭐⭐ A 路线的赛程排期可行性")
    print("═" * 96)
    print("  ⭐ 赛程可用交易日 **T = %d**（⚠ 轮 16 实测：10 月 16 + 11 月 22 + 12 月 22 + "
          "1 月 19 + 2 月 16 + 3 月 22 + 4 月 5）" % T)
    print("  ⭐ 硬门槛：月度 ≥10 · 全赛程 ≥60")
    print()
    print("  ── ⭐ **扫 N：能开几个周期 · 得多少有效日** ──")
    print("  %-6s %10s %12s %14s %10s" % ("N", "周期数", "有效日数", "门槛 60?", "月末碎片"))
    print("  " + "─" * 58)
    ok_list = []
    for N in (1, 2, 3, 5, 8, 10, 15, 20, 25, 30, 40):
        cycles = (T - FIRST_DELAY) // N
        valid = cycles * N + FIRST_DELAY        # ⭐ 含首个等待日（⚠ 那天无持仓）
        tail = (T - FIRST_DELAY) % N
        ok = valid >= 60
        if ok:
            ok_list.append((N, cycles, valid))
        print("  %-6d %10d %12d %14s %10d"
              % (N, cycles, valid, "⭐ 达标" if ok else "⛔ 不足", tail))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⭐ **达标的 N：%s**" % " ".join("N=%d(%d日)" % (n, v) for n, _c, v in ok_list))
    print("     ⚠ **注意**：⭐ **N 越小 ⇒ 周期越多 ⇒ 有效日越多**（⚠ 但边际递减）")
    print("     ⭐ **N=20 ⇒ 6 个周期 ⇒ 121 个有效日** ⇒ ⭐ **远超门槛 60** ✓")
    print()
    print("  ── ⚠ **但月度门槛是另一个约束**（⚠ 且【仍无法估算】）──")
    print("     ⚠ **月度有效交易日大于等于10** ⇒ ⭐ **若某月只有 5 个持仓日 ⇒ 该月不达标**")
    print("     ⚠ **而 A 路线的持仓日【跨越月份】** ⇒ ⭐ **逐月分布我算不出**（⚠ 无官方定义）")
    print("     ⭐ **粗略看**：⭐ **N=20 ⇒ 每个周期 ≈1 个自然月 ⇒ 每月 ≈20 个持仓日** ⇒ ⭐ **远超 10** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **有效交易日的官方定义我拿不到** ⇒ ⭐ 按最保守（有持仓）算")
    print("     ② ⚠ **换月/到期可能打断周期**（⚠ 已建模成本，⛔ 未建模「必须提前平仓」）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
