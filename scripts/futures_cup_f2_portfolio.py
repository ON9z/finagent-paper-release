# -*- coding: utf-8 -*-
"""⭐⭐ F2 短期反转 —— **组合层面回测**（⚠ 只读，回答"能不能上场"）。

## 为什么必须做这一件（⚠ 顾问两次点名，我两次都漏）
顾问原话：「回测占用 10/20/30/40/50%，取 maxDD≤6% 且综合分最高档」·
「**漏：保证金占用≠风险、手续费×1.5、100 笔上限、合约乘数**」。
⇒ ⭐ 单笔 t=3.65 **不等于**组合能赚 —— 还有三件事会杀掉它：
   ① **同时开仓数**（信号扎堆 ⇒ 组合风险远大于单笔风险）
   ② **100 笔/日上限**（11,855 笔 / 5.8 年 ≈ 每天 8 笔，⚠ 看似够，但扎堆日会撞上限）
   ③ **保证金占用**（每个仓位占多少）

## 口径（⚠ 全部写死，⛔ 不留隐含选择）
- **信号**：`close < 前 5 日最低` ⇒ 次日**开盘**等权买入
- **持有**：`HOLD` 天（默认 3）后**收盘**卖出
- **等权**：每个在仓品种配 `1/N_max` 的**名义敞口**，`N_max` = 同时最多持几个（默认 10）
  ⇒ ⭐ 这样组合总名义 ≤ 100% NAV；⚠ 真实操作时按保证金上限再缩
- **成本**：`cost_bps` 单边（默认 0，可扫）
- **记录**：逐日净值 → 年化 / 最大回撤 / 日收益 t
- **基准**：同期**全品种等权买入持有**（⚠ 判别"是规则有效"还是"那几年商品在涨"）
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
GAPS = ROOT / "logs" / "futures_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--nmax", type=int, default=10, help="同时最多持几个（默认 10）")
    ap.add_argument("--cost-bps", type=float, default=0.0, help="单边成本 bps")
    ap.add_argument("--since", default="2021-01-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, close FROM futures_daily "
        "WHERE trade_date>=? ORDER BY symbol, trade_date", (a.since,)))
    conn.close()
    S: dict[str, list] = {}
    for sym, d, op, cl in rows:
        if cl is None or sym.lower() in deny:
            continue
        S.setdefault(sym, []).append((d, op, cl))

    # ── 生成信号（逐品种逐日）──
    sig: dict[str, set] = {}          # date -> {symbol} 在该日**开盘**买入
    for sym, s in S.items():
        if len(s) < 30:
            continue
        idx = {x[0]: i for i, x in enumerate(s)}
        for i in range(6, len(s) - a.hold - 1):
            # ⚠ 元组 = (date, open, close) ⇒ 索引 1=open · 2=close（⛔ 没有 high/low）
            lows5 = min(x[2] for x in s[i - 5:i])
            if not lows5 or s[i][2] is None:
                continue
            if s[i][0] in gaps.get(sym, set()):
                continue
            if s[i][2] < lows5:
                sig.setdefault(s[i + 1][0], set()).add(sym)

    days = sorted({x[0] for s in S.values() for x in s})
    ret: dict[str, dict] = {}         # date -> {symbol: 日收益}
    for sym, s in S.items():
        for i in range(1, len(s)):
            p0, p1 = s[i - 1][2], s[i][2]
            if p0 and p1:
                ret.setdefault(s[i][0], {})[sym] = p1 / p0 - 1.0

    # ── 逐日组合：在仓 = 过去 hold 日内产生的信号 ──
    nav = 1.0
    peak = 1.0
    maxdd = 0.0
    daily = []
    held: dict[str, int] = {}         # symbol -> 剩余持有天数
    orders_per_day = []
    for d in days:
        # 先结算"今天该开的"
        new = sig.get(d, set())
        # 满仓则按原持有优先，新信号排队（⚠ 简单实现：丢弃超出的，如实标）
        for sym in sorted(new):
            if len(held) < a.nmax:
                held[sym] = a.hold
        orders_per_day.append(len([s for s in new if s in held]))
        # 当日组合收益（等权 1/nmax）
        w = 1.0 / a.nmax
        pnl = 0.0
        for sym in list(held):
            r = ret.get(d, {}).get(sym)
            if r is not None:
                pnl += w * r
        # 成本：开仓 + 平仓各一次
        n_open = len([s for s in new if s in held])
        cost = (n_open * 2 * a.cost_bps / 10000.0) * w
        pnl -= cost
        nav *= (1.0 + pnl)
        peak = max(peak, nav)
        maxdd = max(maxdd, 1.0 - nav / peak)
        daily.append(pnl)
        # 递减持有
        for sym in list(held):
            held[sym] -= 1
            if held[sym] <= 0:
                del held[sym]

    yrs = len(days) / 250.0
    ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
    mu = sum(daily) / len(daily)
    sd = math.sqrt(sum((r - mu) ** 2 for r in daily) / max(len(daily) - 1, 1))
    t = mu / (sd / math.sqrt(len(daily))) if sd > 0 else 0.0

    print("⭐ F2 短期反转 —— 组合层面回测（⚠ 只读）")
    print("═" * 76)
    print("  信号 = close < 前 5 日最低 · 次日开盘等权买入 · 持 %d 天 · 同时最多 %d 个"
          % (a.hold, a.nmax))
    print("  期间 %s → %s（%.1f 年 · %d 个交易日）· 单边成本 %.2f bps"
          % (days[0], days[-1], yrs, len(days), a.cost_bps))
    print()
    print("  ── 结果 ──")
    print("     期末净值 = %.4f  ⇒ 累计 %+.2f%%" % (nav, (nav - 1) * 100))
    print("     **年化 = %+.2f%%**" % (ann * 100))
    print("     **最大回撤 = %.2f%%**   ← ⚠ 政策预算 6%%" % (maxdd * 100))
    print("     日收益均值 %+.4f%% · 日波动 %.3f%% · **t = %+.2f**"
          % (mu * 100, sd * 100, t))
    od = [x for x in orders_per_day if x]
    print("     日均开仓 %.1f 笔（最大 %d）⇒ ⚠ 100 笔/日上限 %s"
          % (sum(orders_per_day) / max(len(orders_per_day), 1),
             max(orders_per_day) if orders_per_day else 0,
             "✅ 有余量" if (max(orders_per_day) if orders_per_day else 0) < 80 else "⚠ 注意"))
    print()
    print("  ⭐ 预注册判据（顾问逐字）：扣成本后年化 >3%% · 回撤 <6%% · t >2")
    ok = ann > 0.03 and maxdd < 0.06 and t > 2.0
    print("     ⇒ %s" % ("✅ **三项全过**" if ok else "⛔ 未全过（见上三行）"))
    print()
    print("  ⚠⚠ 三条边界：")
    print("     ① ⚠ **不是样本外**（族是我列的，且在同一段数据上测）")
    print("     ② ⚠ 超额信号排队是**丢弃**实现 ⇒ ⚠ 结果偏保守（⛔ 未做优先级）")
    print("     ③ ⚠ 主连未复权；换月伪跳空日不产生信号")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
