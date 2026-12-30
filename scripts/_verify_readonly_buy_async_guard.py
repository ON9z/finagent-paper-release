"""运行时验证 BUY async 挂单 READ_ONLY 闸 (09-15 #342 补修, 测量>断言)。

决策2 只修了 3 处 SELL 直写, 漏了 main_paper BUY 的 async 挂单路径
(trading_daemon.py:1607 place_limit_order / 1616 place_batch_orders 直写 pending_orders)。
本脚本验证新增闸(:1600 `if FAST_TRACK_READ_ONLY and portfolio_name in FAST_TRACK_ACCOUNTS: continue`)
真拦截, 而不是只验语法。

与 _verify_readonly_sell_guards.py 的差异: SELL 闸在独立方法内(可 __new__ stub 调整个方法),
BUY 闸是 _execute_trading_cycle 信号循环里的内联 continue(触发整个循环太重, 不划算)。
所以这里用「运行时依赖真值 + 结构定位」双证: 闸的语义是 `flag and name in set → continue`,
唯一失败模式是 (a) flag 运行时为 False / (b) name 不在 set / (c) 闸在 async 调用之后。
三项逐一运行时/结构证伪。
"""
import sys
import ast
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    if sys.stdout.encoding != 'utf-8':
        sys.stdout.reconfigure(encoding='utf-8')

    import src.agent.trading_daemon as td

    # (a) 运行时: 闸的两个依赖真值
    flag = td.FAST_TRACK_READ_ONLY
    accounts = td.FAST_TRACK_ACCOUNTS
    print(f"FAST_TRACK_READ_ONLY = {flag!r}")
    print(f"FAST_TRACK_ACCOUNTS  = {accounts!r}")

    # (b) 对照: 闸条件对两个账户为 True, 对非账户为 False
    def gate(name):
        return flag and name in accounts

    cases = [
        ("main_paper", True),
        ("portfolio_2", True),
        ("other_acct", False),   # 对照: 非研究轨账户不触发, 证明确实「按账户闸」
    ]
    print(f"\n{'账户':<14} {'闸触发(应)':<12} {'实际'}")
    for name, expect in cases:
        got = gate(name)
        print(f"{name:<14} {str(expect):<12} {got}")
        assert got is expect, f"闸条件对 {name} 期望 {expect}, 实际 {got}"

    # (c) 结构: 闸在 async 挂单调用之前(源码行号, 不靠 AST dump 字符串)
    src = open(td.__file__, encoding="utf-8").read().splitlines()

    # 有 4 处同名 READ_ONLY 闸(3 SELL + 1 BUY async), 精确定位 BUY async 那个:
    # 它的前一行注释含「async 挂单」, 且下一非空行是 continue。
    guard_lines = [i for i, line in enumerate(src, 1)
                   if "FAST_TRACK_READ_ONLY and portfolio_name in FAST_TRACK_ACCOUNTS" in line]
    guard_line = None
    for g in guard_lines:
        prev = src[g - 2].strip() if g >= 2 else ""  # 前一行(1-indexed → 上一行是 g-2)
        if "async" in prev:
            guard_line = g
            break
    async_lines = [i for i, line in enumerate(src, 1)
                   if "place_limit_order(" in line or "place_batch_orders(" in line]

    # 闸的下一非空行应是 continue(证明闸体是拦截而非空转)
    assert guard_line is not None, f"未找到 BUY async 闸(候选行 {guard_lines})"
    nxt = next((src[j].strip() for j in range(guard_line, min(guard_line + 3, len(src) + 1))), "")
    print(f"\n闸行号 = {guard_line} (候选 {guard_lines}), 下一非空行 = {nxt!r}")
    assert nxt == "continue", f"闸后应是 continue, 实际 {nxt!r}"

    print(f"async 挂单调用行号 = {sorted(async_lines)}")
    assert async_lines, "未找到 place_limit_order/place_batch_orders 调用"
    assert all(guard_line < ln for ln in async_lines), \
        f"闸({guard_line})必须在 async 调用({async_lines})之前"

    print("\nRESULT: ALL_PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
