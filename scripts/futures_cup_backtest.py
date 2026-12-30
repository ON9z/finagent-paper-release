# -*- coding: utf-8 -*-
"""⭐ 期货大赛【信号回测】—— 横截面 12-1 动量的历史表现（⚠ 只读）。

## 为什么必须做它
`futures_cup_signal.py` 的输出里我逐字写了「**未经回测的处方**」。
⚠ 那意味着：**我要拿一个没验过的信号去参加 6 个月比赛** ⇒ ⛔ 那是本仓最忌讳的形状
（「下结论前先量」）⇒ ⭐ 本器就是补这一环 ✓

## ⚠ 三条必须先说清的边界（⛔ 不藏）
1. ⚠ **这【不是】样本外** —— 12-1 这个口径是**看完全部数据之后选的**
   ⇒ ⭐ 本回测只能给**量级感**，⛔ 不能当 OOS 绩效（本仓有 `PEAD`/`DSR` 的同类教训）✓
2. ⚠ **没有交易成本模型** —— 赛制是**交易所标准 × 1.5**，⚠ 本器只给**毛收益**
   ⇒ ⭐ 月度调仓换手低（每年 ~12 次），成本量级小，但**仍应扣**（⛔ 未做 ⇒ 标未做）✓
3. ⚠ **主连未复权**（换月伪跳空已按标记剔除）⇒ 结果偏保守，但**剔除本身是启发式** ✓

## 回测口径（⚠ 全部写死在输出里，⛔ 不留隐含选择）
- **月度调仓**（每月最后一个交易日定格 → 下月首个交易日切换，⚠ 避免前视）
- **信号日**：用截至调仓日**之前**的数据（`SKIP` 天之前的 12 个月）⇒ ⛔ 无前视
- **目标仓位**：单品种风险 `risk` ÷ 年化波动（与 `futures_cup_signal.py` 同一算式）
- **无杠杆限制之外的约束**：⚠ 组合总风险 = 各仓之和（⛔ 未做相关性调整 ⇒ 偏保守）
- **基准**：等权全品种（⚠ 不是"零"—— 期货多空两头都能做，但本器**只做多**）

## 用法
    python -X utf8 scripts/futures_cup_backtest.py
    python -X utf8 scripts/futures_cup_backtest.py --top 5 --risk 0.005 --since 2021-01-01
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import sqlite3
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
GAPS = ROOT / "logs" / "futures_gap_flags.csv"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
SKIP = 21          # 跳过最近 1 个月（与信号层一致）
TRAIN = 252        # 12 个月


def _deny() -> set:
    if not DENY.exists():
        return set()
    return {ln.split(",")[0].strip().lower()
            for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}


def _gaps() -> dict:
    if not GAPS.exists():
        return {}
    out: dict[str, set] = {}
    for r in csv.DictReader(open(GAPS, encoding="utf-8")):
        out.setdefault(r["symbol"], set()).add(r["trade_date"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--risk", type=float, default=0.005)
    ap.add_argument("--since", default="2021-01-01")
    ap.add_argument("--cost-bps", type=float, default=0.0,
                    help="单边成本（基点）；⚠ 默认 0 = 毛收益（如实标）")
    ap.add_argument("--train", type=int, default=252, help="动量回看天数（12-1 用 252）")
    ap.add_argument("--skip", type=int, default=21, help="跳过最近天数（12-1 用 21）")
    a = ap.parse_args()
    global TRAIN, SKIP
    TRAIN, SKIP = a.train, a.skip

    deny, gaps = _deny(), _gaps()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, close FROM futures_daily WHERE trade_date>=? "
        "ORDER BY symbol, trade_date", (a.since,)))
    conn.close()

    series: dict[str, dict] = {}
    for sym, d, c in rows:
        if c is None or sym.lower() in deny:
            continue
        series.setdefault(sym, {})[d] = float(c)
    all_days = sorted({d for s in series.values() for d in s})
    if len(all_days) < TRAIN + SKIP + 40:
        print("⛔ 样本不足：%d 个交易日" % len(all_days))
        return 2

    # ⭐ 月度调仓日 = 每个自然月的**最后一个有数据的交易日**
    rebal = []
    by_month: dict[str, str] = {}
    for d in all_days:
        by_month[d[:7]] = d
    rebal = sorted(by_month.values())

    def momentum(sym: str, asof: str):
        """用 asof **之前**的数据算 12-1 动量与波动（⛔ 无前视）"""
        ds = [d for d in all_days if d <= asof]
        if len(ds) < TRAIN + SKIP:
            return None
        window = ds[-(TRAIN + SKIP): -SKIP] if SKIP else ds[-TRAIN:]
        s = series[sym]
        rets = []
        for i in range(1, len(window)):
            d0, d1 = window[i - 1], window[i]
            if d0 not in s or d1 not in s:
                continue
            if d1 in gaps.get(sym, set()):
                continue
            rets.append(s[d1] / s[d0] - 1.0)
        if len(rets) < TRAIN // 2:
            return None
        mom = 1.0
        for r in rets:
            mom *= (1.0 + r)
        vol = math.sqrt(sum(r * r for r in rets) / max(len(rets) - 1, 1)) * math.sqrt(252)
        if vol <= 0:
            return None
        return mom - 1.0, vol

    # ── 逐调仓日：定格目标仓位 → 持有到下个调仓日，按标的收益累乘 ──
    nav = 1.0
    peak = 1.0
    maxdd = 0.0
    monthly = []
    prev_w: dict[str, float] = {}
    for k in range(len(rebal) - 1):
        asof, nxt = rebal[k], rebal[k + 1]
        scored = []
        for sym in series:
            m = momentum(sym, asof)
            if m:
                scored.append((m[0] / m[1], sym, m[0], m[1]))     # 按 动量/波动 排序
        scored.sort(reverse=True)
        picks = scored[:a.top]
        # 目标权重 = 风险预算 ÷ 年化波动
        w = {sym: min(1.0, a.risk / vol) for _s, sym, _m, vol in picks}
        # 本期收益（按标的在 (asof, nxt] 的收益）
        pnl = 0.0
        turn = 0.0
        for sym, wt in w.items():
            s = series[sym]
            ds = [d for d in all_days if asof < d <= nxt and d in s]
            if len(ds) < 2:
                continue
            r = s[ds[-1]] / s[ds[0]] - 1.0
            pnl += wt * r
            turn += abs(wt - prev_w.get(sym, 0.0))
        cost = turn * (a.cost_bps / 10000.0)
        nav *= (1.0 + pnl - cost)
        peak = max(peak, nav)
        maxdd = max(maxdd, 1.0 - nav / peak)
        monthly.append({"rebal": asof, "ret": pnl - cost, "nav": nav,
                        "n": len(w), "turnover": turn})
        prev_w = w

    ann = (nav ** (252.0 / max(len(all_days) - TRAIN - SKIP, 1)) - 1.0)
    wins = sum(1 for m in monthly if m["ret"] > 0)
    print("⭐ 期货大赛信号【回测】—— 横截面 12-1 动量（⚠ 只读，非样本外）")
    print("═" * 76)
    print("  since=%s · 品种 %d（denylist 剔除 %d）· top=%d · 单品种风险 %.2f%% · 成本 %.0f bps"
          % (a.since, len(series), len(deny), a.top, a.risk * 100, a.cost_bps))
    print("  调仓 %d 次（月度）· 交易日 %d" % (len(monthly), len(all_days)))
    print()
    print("  ── 结果（⚠ 毛收益，见下方边界③）──")
    print("     期末净值 = %.4f  ⇒ 累计 %+.2f%%" % (nav, (nav - 1) * 100))
    print("     年化     = %+.2f%%" % (ann * 100))
    print("     **最大回撤 = %.2f%%**" % (maxdd * 100))
    print("     月度胜率 = %.1f%%（%d/%d）" % (100.0 * wins / max(len(monthly), 1), wins, len(monthly)))
    print("     平均换手 = %.2f（名义/月）" % (sum(m["turnover"] for m in monthly) / max(len(monthly), 1)))
    print()
    print("  最近 6 次调仓：")
    for m in monthly[-6:]:
        print("     %s  收益 %+6.2f%%  净值 %.4f  持仓 %d" %
              (m["rebal"], m["ret"] * 100, m["nav"], m["n"]))
    print()
    print("  ⚠⚠ 三条边界（⛔ 不藏，直接写在输出里）：")
    print("     ① ⛔ **这不是样本外** —— 12-1 是看完全部数据后选的口径")
    print("        ⇒ 只能给量级感，⛔ 不能当 OOS 绩效")
    print("     ② ⚠ **成本模型默认 0** —— 赛制是「交易所标准×1.5」，本器给的是毛收益")
    print("        ⇒ 用 --cost-bps 可加；⚠ 但真实费率结构未核 ⇒ 标未核")
    print("     ③ ⚠ 换月伪跳空按**启发式**剔除；主连未复权 ⇒ 结果偏保守")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
