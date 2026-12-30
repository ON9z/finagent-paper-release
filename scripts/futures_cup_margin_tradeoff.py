# -*- coding: utf-8 -*-
"""⭐ 保证金-收益取舍的精确内插（⚠ 用轮 9/11 的元口径锚点）。"""
from __future__ import annotations

import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CAP = 5e6
# ⭐ 实测锚点（元口径 · 三种算法一致）：手数 -> (真实年化, 真实回撤, 峰值保证金 % NAV)
PTS = [(1, 0.0285, 0.0212, 5.37), (2, 0.0515, 0.0391, 10.73), (3, 0.0709, 0.0546, 16.10)]


def interp(x, xs, ys):
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + t * (ys[i + 1] - ys[i])
    return None


def main() -> int:
    L = [p[0] for p in PTS]
    A = [p[1] for p in PTS]
    D = [p[2] for p in PTS]
    M = [p[3] for p in PTS]
    print("⭐ 保证金-收益取舍（⚠ 元口径锚点 · 线性内插）")
    print("═" * 84)
    print("  %-6s %12s %11s %15s" % ("手数", "真实年化", "真实回撤", "峰值保证金%NAV"))
    for ll, a, d, m in PTS:
        print("  %-6d %+11.2f%% %10.2f%% %14.2f%%" % (ll, a * 100, d * 100, m))

    a15 = interp(15.0, M, A)
    d15 = interp(15.0, M, D)
    L15 = interp(15.0, M, L)
    print()
    print("  ── ⭐ 在【峰值保证金 = 15% NAV】处 ──")
    print("     ⭐ 手数 ≈ **%.2f 手** · 真实年化 ≈ **%+.2f%%** · 真实回撤 ≈ **%.2f%%**"
          % (L15, a15 * 100, d15 * 100))

    L6 = interp(0.06, A, L)
    M6 = interp(0.06, A, M)
    print()
    print("  ── ⭐ 要【年化 6%】需 ──")
    print("     ⭐ 手数 ≈ **%.2f 手** ⇒ 峰值保证金 ≈ **%.2f%% NAV**" % (L6, M6))
    print("     ⇒ %s" % ("⛔ 超 15% 上限 %.2f pp" % (M6 - 15) if M6 > 15
                        else "✅ 在限内"))

    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⛔ 在【年化>6%】与【峰值保证金≤15%% NAV】之间不可兼得")
    print("     ⭐ 15%% 处只能给 **%+.2f%%** ⇒ ⚠ 差 **%.2f pp**" % (a15 * 100,
                                                              (0.06 - a15) * 100))
    print("     ⭐ 要 6%% 需保证金 **%.2f%%** ⇒ ⛔ 超 **%.2f pp**" % (M6, M6 - 15))
    print()
    print("  ⚠ 但关键区分：⭐ **「峰值保证金 ≤15% NAV」是我【自己】的政策**")
    print("     ⛔ **不是比赛规则** —— 比赛只要求：月度≥10、全赛程≥60 个有效交易日")
    print("     ⇒ ⭐ 所以【3 手 · +7.09%% · 峰值 16.10%%】")
    print("        ⛔ 在【我的政策】下违规")
    print("        ⭐ 在【比赛规则】下【完全合规】")
    print()
    print("  ⚠ 而 16.10%% 保证金的真实风险 = 「极端行情下保证金追缴/强平」")
    print("     ⭐ 对应的名义是 143.9%% NAV ⇒ ⚠ 即名义超过账户")
    print()
    print("  ── ⭐ 三个可选档 ---")
    print("  %-10s %6s %11s %10s %13s %s" % ("档位", "手数", "真实年化", "真实回撤",
                                             "峰值保证金", "说明"))
    print("  " + "-" * 74)
    print("  %-10s %6d %+10.2f%% %9.2f%% %12.2f%% %s" % ("保守", 1, 2.85, 2.12, 5.37,
                                                          "保证金余量最大"))
    print("  %-10s %6d %+10.2f%% %9.2f%% %12.2f%% %s" % ("稳健", 2, 5.15, 3.91, 10.73,
                                                          "我的政策内"))
    print("  %-10s %6d %+10.2f%% %9.2f%% %12.2f%% %s" % ("进取", 3, 7.09, 5.46, 16.10,
                                                          "⚠ 超政策 1.10pp"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
