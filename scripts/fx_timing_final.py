# -*- coding: utf-8 -*-
"""⭐ 层 3 的最终时序推演（⚠ 修正我上一轮的错误方向）。"""
import sys
import warnings

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
import akshare as ak

d = ak.futures_foreign_hist(symbol="CL")
print("  ⭐ CL 实际最近收盘（⚠ akshare 日线）：")
for _, r in d.tail(4).iterrows():
    print("     %s open=%-8s close=%-8s" % (str(r["date"])[:10], r["open"], r["close"]))
print()
print("  ⭐⭐ 严格时序推演（⚠ 最终结论）：")
print()
print("  ⭐ 平台：现在 10-08 23:4x，tradeDate=20261009")
print("     ⇒ 今晚 = 【10-09 交易日的夜盘】")
print("     ⇒ 该日段 = 10-08 21:00 → 10-09 15:00")
print()
print("  ⭐ 夜盘 21:00 时，能拿到的最新【已完成】CL 收盘 = ?")
print("     ⭐ CL 10-07 收盘 = 88.92 ⇒ 实际时刻 ≈ 北京 10-08 凌晨 3 点")
print("     ⇒ ⭐ 早于 10-08 21:00 ⇒ ⭐ 可用")
print("     ⚠️ CL 10-08 收盘 = 93.05 ⇒ 时刻 ≈ 北京 10-09 凌晨 3 点")
print("     ⇒ ⛔ 晚于 10-08 21:00 ⇒ ⛔ 不可用（前视）")
print()
r0707 = 88.92 / 89.89 - 1.0
print("  ⭐⭐⭐ 所以对【10-09 交易日的夜盘】：")
print("     ⭐ 正确信号 = CL 10-07 收益 = %+.4f%%（前收 89.89）" % (r0707 * 100))
print("     ⭐ 方向 = %s" % ("做空" if r0707 < 0 else "做多"))
print("     ⛔ 我上一轮说的 CL +4.44%% ⇒ 做多【错了】（⚠️ 用了未完成的 10-08 值）")
print()
print("  ⭐⭐ 但 10-09 夜盘在 10-08 21:00 开始，现在 23:4x ⇒ 已过 2.7 小时")
print("     ⇒ ⚠️ 错过了 10-09 夜盘的起点 ⇒ ⛔ 今晚无法执行层 3")
print()
print("  ⭐ 下一次机会：⭐ 10-09 21:00（⚠️ 即下一个交易日的夜盘）")
print("     ⭐ 届时用 CL 10-09 收盘（⚠️ 时刻 ≈ 北京 10-10 凌晨 3 点）")
print("     ⇒ ⭐ 早于 10-09 21:00 ⇒ ⭐ 可用 ✓")
print("     ⚠️ 注：10-10 是周六 ⇒ 下一交易日可能是 10-12（周一）")
print("        ⇒ ⭐ 届时用 CL 10-09（周五）收盘 ⇒ ⭐ 仍可用 ✓")
print()
print("  ⭐⭐⭐ 所以层 3 的【正确交易规则】是：")
print("     ⭐ 每个交易日 D 的 21:00（即 D−1 的晚上），用 CL 在 D−2 的收盘")
print("        ⇒ 因为 CL 的 D−2 收盘时刻 ≈ 北京 D−1 凌晨 3 点 ⇒ 早于 D−1 21:00 ✓")
print("     ⭐ 等价表述：用【最近一个已收盘的 CL 交易日】")
