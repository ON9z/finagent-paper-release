"""实盘记录账本 (Track B 半自动) — 与纸面 execution_track 平行的「真金」账本。

为什么独立: 纸面 execution_track 是「日历触发 → 真金指令」的决策轨道, 成交价用模型/收盘价;
实盘账本记录【真实成交价 / 滑点 / 真实佣金 / 印花 / 过户】, 用来暴露纸面成本模型没有的三层
(滑点 / 冲击 / 心理), 反哺 fee_calculator / 成本模型常量 (见 [[finagent-cost-model-correction]])。

券商不对散户开实盘 API → 半自动: 系统出指令(execution_pipeline 真金指令 + Notifier push),
人肉在券商终端下单, 再把真实成交录进本账本 (record/repo/settle)。

用法:
  python -m src.agent.live_track record BUY 511010 100 102.45 --signal 102.40 --commission 0.10 --date 2026-09-07
  python -m src.agent.live_track record SELL 600000 500 12.34 --signal 12.40 --stamp 6.17 --date 2026-09-07
  python -m src.agent.live_track repo GC001 50000 1.8 --days 1 --maturity 2026-09-08 --date 2026-09-07
  python -m src.agent.live_track settle --date 2026-09-08      # T+1 滚转 + 逆回购兑付 + 分红入账
  python -m src.agent.live_track report                        # 持仓 + 真实滑点/费用汇总
  python -m src.agent.live_track reset                         # 清空重来(测试)
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import ExecutionLedger
from src.simulation.fee_calculator import calculate_total_fee

LIVE_ACCOUNT = "live_track"
LIVE_INIT_CASH = float(os.environ.get("LIVE_INIT_CASH", "50000"))


def _led() -> ExecutionLedger:
    return ExecutionLedger(LIVE_ACCOUNT, LIVE_INIT_CASH)


def _record(action: str, symbol: str, qty: float, fill_price: float, asof: str,
            signal_price: float | None, commission: float | None, stamp: float | None,
            transfer: float | None, note: str) -> str:
    """录一笔真实成交。费用缺省时回退模型费率(calculate_total_fee)并提示。"""
    action = action.upper()
    amount = round(float(fill_price) * float(qty), 2)
    if commission is None and stamp is None and transfer is None:
        m = calculate_total_fee(amount, symbol, action)
        commission, stamp, transfer = m["commission"], m["stamp_tax"], m["transfer_fee"]
        note2 = "(费用用模型费率)"
    else:
        commission = commission or 0.0
        stamp = stamp or 0.0
        transfer = transfer or 0.0
        note2 = ""
    r = _led().record_fill(action, symbol, qty, fill_price, asof,
                           signal_price=signal_price, commission=commission,
                           stamp_tax=stamp, transfer_fee=transfer, note=note)
    if not r.get("ok"):
        return f"✗ {r.get('reason')}"
    slip = f" 滑点{r['slippage_bps']:+.2f}bp" if r.get("slippage_bps") is not None else " 滑点—"
    return (f"✓ {action} {symbol} {qty:g}股 @¥{fill_price:.2f} "
            f"费¥{commission + stamp + transfer:.2f}{slip}{note2}")


def _repo(symbol: str, amount: float, rate: float, days: int, maturity: str, asof: str) -> str:
    r = _led().repo(symbol, amount, rate, days, maturity, asof)
    if not r.get("ok"):
        return f"✗ {r.get('reason')}"
    return f"✓ 逆回购 {symbol} ¥{amount:,.0f} {days}天 @{rate}% 到期{maturity}"


def _settle(asof: str) -> str:
    r = _led().settle(asof)
    nd = len(r.get("dividends", []) or [])
    nr = len(r.get("repos", []) or [])
    return f"✓ 结算 {asof}: 分红{nd}笔 逆回购兑付{nr}笔 (T+1 已滚转)"


def _report() -> str:
    led = _led()
    snap = led.snapshot()
    slip = led.slippage_report()
    lines = [f"══ 实盘账本 {LIVE_ACCOUNT} ══",
             f"现金 ¥{snap['cash']:,.2f}  冻结 ¥{snap['frozen']:,.2f}  "
             f"(初始 ¥{snap['initial_cash']:,.0f})"]
    pos = snap["positions"]
    if pos:
        lines.append("持仓:")
        for p in pos:
            lines.append(f"  · {p['symbol']} {p['qty']:g}股 成本¥{p['avg_cost']:.4f} "
                         f"可卖{p['available_qty']:g}")
    else:
        lines.append("持仓: (空)")
    repos = snap["open_repos"]
    if repos:
        lines.append("未到期逆回购:")
        for r in repos:
            lines.append(f"  · {r['symbol']} ¥{r['amount']:,.0f} @{r['rate']}% {r['days']}天 到期{r['maturity']}")
    lines.append("")
    lines.append(f"── 真实滑点/费用 (共 {slip['n']} 笔成交) ──")
    lines.append("(滑点符号: BUY>0=买贵 / SELL<0=卖贱, 均为劣于信号价)")
    avg = slip["avg_slippage_bps"]
    signed = slip["avg_signed_slippage_bps"]
    lines.append(f"平均|滑点| {avg:+.2f}bp (执行成本)" if avg is not None else "平均|滑点| —")
    if signed is not None:
        lines.append(f"方向偏倚 {signed:+.2f}bp (系统性买贵/卖贱)")
    lines.append(f"总佣金 ¥{slip['total_commission']:.2f}  总印花 ¥{slip['total_stamp_tax']:.2f}  "
                 f"总过户 ¥{slip['total_transfer_fee']:.2f}  总成交额 ¥{slip['total_amount']:,.2f}")
    if slip["fills"]:
        lines.append("逐笔:")
        for f in slip["fills"]:
            sig = f"信号¥{f['signal_price']:.2f} " if f["signal_price"] is not None else "信号— "
            sl = f"{f['slippage_bps']:+.2f}bp" if f["slippage_bps"] is not None else "—"
            lines.append(f"  · {f['ts']} {f['action']} {f['symbol']} {f['qty']:g}股 "
                         f"成交¥{f['fill_price']:.2f} ({sig}{sl}) 费¥"
                         f"{f['commission'] + f['stamp_tax'] + f['transfer_fee']:.2f}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(prog="live_track", description="实盘记录账本 (Track B 半自动)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("record", help="录一笔真实成交 BUY/SELL")
    r.add_argument("action", choices=["BUY", "SELL"])
    r.add_argument("symbol")
    r.add_argument("qty", type=float)
    r.add_argument("fill_price", type=float)
    r.add_argument("--signal", type=float, default=None, help="纸面信号价(算滑点)")
    r.add_argument("--commission", type=float, default=None)
    r.add_argument("--stamp", type=float, default=None)
    r.add_argument("--transfer", type=float, default=None)
    r.add_argument("--date", default=date.today().isoformat(), help="交易日 YYYY-MM-DD")
    r.add_argument("--note", default="")

    p = sub.add_parser("repo", help="录一笔逆回购成交")
    p.add_argument("symbol", default="GC001", nargs="?")
    p.add_argument("amount", type=float)
    p.add_argument("rate", type=float)
    p.add_argument("--days", type=int, default=1)
    p.add_argument("--maturity", required=True, help="到期自然日 YYYY-MM-DD")
    p.add_argument("--date", default=date.today().isoformat())

    s = sub.add_parser("settle", help="结算: T+1滚转 + 逆回购兑付 + 分红入账")
    s.add_argument("--date", default=date.today().isoformat())

    sub.add_parser("report", help="持仓 + 真实滑点/费用汇总")
    sub.add_parser("reset", help="清空 live_track 账户(测试)")

    args = ap.parse_args()
    if args.cmd == "record":
        print(_record(args.action, args.symbol, args.qty, args.fill_price, args.date,
                      args.signal, args.commission, args.stamp, args.transfer, args.note))
    elif args.cmd == "repo":
        print(_repo(args.symbol, args.amount, args.rate, args.days, args.maturity, args.date))
    elif args.cmd == "settle":
        print(_settle(args.date))
    elif args.cmd == "report":
        print(_report())
    elif args.cmd == "reset":
        _led().reset()
        print(f"✓ 已清空 {LIVE_ACCOUNT} 账户")


if __name__ == "__main__":
    main()
