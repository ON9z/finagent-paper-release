"""配置引擎(风险预算版) — 总纲① 的「活决策层」。

复用 allocation_backtester 的篮子/价格/成本/恐慌基础设施, 只替换【权重决策层】:
  写死 80/20 → 波动率目标驱动的动态权重(见 risk_budget.py)。

框架(用户 09-06 拍板): 波动率目标 7% / 逆波动率 / 季度主 + 月度硬触发 / 回撤 15% 降仓。

用法:
  python -m src.agent.allocation_engine --start 2020-12-01 --end 2021-06-30   # 冒烟
  python -m src.agent.allocation_engine                                      # 全量 2018-2026
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

from src.agent import risk_budget as rb
from src.agent.allocation_backtester import (
    bootstrap_baskets, load_prices, load_etf, load_bond, panic_signal_dates,
    quarter_ends, _conn, _metrics, _fmt_pct, stock_trade_cost, etf_trade_cost,
    LOT, TRADING_DAYS, INITIAL_CAPITAL, CACHE, PANIC_ETF, PANIC_SIGMA,
    PANIC_HOLD_DAYS, PANIC_PCT, IPO_SH_YIELD, IPO_SZ_YIELD, IPO_MULT, CASH_YIELD,
    BOND_ETF, BOND_DIV_YIELD,
)

REPORT = r"C:/Users/<USER>\finagent\docs\allocation-engine-riskbudget-report.md"
EQ_VOL_PROXIES = ("000922", "930955", "000300")   # 红利低波指数优先, 退沪深300


def load_equity_vol(calendar: list[str]) -> pd.Series:
    """权益波动率代理: 红利低波指数(000922/930955) 优先, 退沪深300(000300)。

    返回与 calendar 对齐的 250 日滚动年化波动率序列(至少 60 日起算)。
    """
    c = _conn()
    for code in EQ_VOL_PROXIES:
        s = pd.read_sql_query(
            "SELECT date, close FROM index_daily WHERE code=? AND close>0 ORDER BY date",
            c, params=(code,)).set_index("date")["close"]
        if len(s) > 250:
            c.close()
            # 在完整历史上算滚动波动率(避免 reindex 截断导致窗口前 60 天 NaN), 再对齐 calendar
            ret = s.pct_change()
            vol = ret.rolling(250, min_periods=60).std() * np.sqrt(TRADING_DAYS)
            return vol.reindex(calendar).ffill()
    c.close()
    raise RuntimeError(f"无可用权益波动率代理指数: {EQ_VOL_PROXIES}")


def month_ends(start: str, end: str) -> list[str]:
    """每月最后一个交易日(daily_basic_monthly 每月一行)。"""
    c = _conn()
    rows = c.execute(
        "SELECT DISTINCT trade_date FROM daily_basic_monthly WHERE trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date", (start, end)).fetchall()
    c.close()
    return [r[0] for r in rows]


class RiskBudgetBacktester:
    def __init__(self, *, start="2018-02-28", end="2026-08-31", initial=INITIAL_CAPITAL,
                 target_vol=rb.TARGET_VOL, max_equity=rb.MAX_EQUITY,
                 bond_structural=rb.BOND_STRUCTURAL, drift_tol=rb.DRIFT_TOL,
                 dd_threshold=rb.DD_THRESHOLD, dd_scale=rb.DD_EQUITY_SCALE,
                 ipo_sh=IPO_SH_YIELD, ipo_sz=IPO_SZ_YIELD, ipo_mult=IPO_MULT,
                 cash_yield=CASH_YIELD, panic_sigma=PANIC_SIGMA, panic_hold=PANIC_HOLD_DAYS,
                 panic_pct=PANIC_PCT, cache=CACHE):
        self.start = start
        self.end = end
        self.initial = initial
        self.target_vol = target_vol
        self.max_equity = max_equity
        self.bond_structural = bond_structural
        self.drift_tol = drift_tol
        self.dd_threshold = dd_threshold
        self.dd_scale = dd_scale
        self.ipo_sh = ipo_sh
        self.ipo_sz = ipo_sz
        self.ipo_mult = ipo_mult
        self.cash_yield = cash_yield
        self.panic_sigma = panic_sigma
        self.panic_hold = panic_hold
        self.panic_pct = panic_pct
        self.cache = cache

    def run(self):
        c = _conn()
        cal = [r[0] for r in c.execute(
            "SELECT DISTINCT date FROM stock_daily WHERE code=? AND date BETWEEN ? AND ? ORDER BY date",
            (PANIC_ETF, self.start, self.end)).fetchall()]
        c.close()
        if len(cal) < 2:
            raise RuntimeError(f"日历空: {self.start}~{self.end}")

        quarters = [q for q in quarter_ends(self.start, self.end) if q >= "2020-12-01"]
        baskets = {}
        if os.path.exists(self.cache):
            baskets = json.load(open(self.cache, encoding="utf-8"))
        baskets = {q: baskets[q] for q in quarters if q in baskets and baskets.get(q)}
        all_codes = sorted({cd for b in baskets.values() for cd in (b["沪"] + b["深"])})
        if not all_codes:
            raise RuntimeError("无篮子: 先跑 allocation_backtester --bootstrap")

        prices = load_prices(cal, all_codes)
        etf = load_etf(cal)
        bond = load_bond(cal)
        evol = load_equity_vol(cal)
        sig_dates = set(panic_signal_dates(cal, self.panic_sigma))
        idx_of = {d: i for i, d in enumerate(cal)}
        entry_dates = set()
        for sd in sig_dates:
            i = idx_of.get(sd)
            if i is not None and i + 1 < len(cal):
                entry_dates.add(cal[i + 1])

        P = prices.values.astype(float)
        col = {cd: j for j, cd in enumerate(prices.columns)}
        is_sh = np.array([cd.startswith(("60", "688")) for cd in prices.columns], dtype=bool)
        E = etf.values.astype(float)
        B = bond.values.astype(float)
        V = evol.values.astype(float)
        n = len(cal)
        n_codes = len(prices.columns)

        full_idx = {idx_of[q]: baskets[q] for q in quarters if q in idx_of}
        month_idx = {idx_of[m] for m in month_ends(self.start, self.end) if m in idx_of} - set(full_idx)

        qty = np.zeros(n_codes)
        cash = self.initial
        panic_qty = 0.0
        panic_entry_px = 0.0
        panic_exit_idx = -1
        panic_sig_d = None
        panic_entry_date = None
        panic_entry_idx = -1
        bond_qty = 0.0

        s1_buy = s1_sell = s1_cost = 0.0
        s4_buy = s4_sell = s4_cost = 0.0
        bond_buy = bond_sell = bond_cost = 0.0
        bond_div = cash_int = s3_pnl = 0.0
        turnover = 0.0
        nan_skips = 0
        cost = {"佣金": 0.0, "印花": 0.0, "滑点": 0.0, "过户": 0.0}
        panic_trades = []
        dd_events = []
        eq_weight_hist = []     # (date, w_eq)
        nav = np.zeros(n)
        running_peak = self.initial
        current_basket = None

        def _accrue_costs(brk, total):
            for k, v in brk.items():
                cost[k] += v

        for i in range(n):
            d = cal[i]
            nav_prev = nav[i - 1] if i > 0 else self.initial
            running_peak = max(running_peak, nav_prev)
            dd = 1.0 - nav_prev / running_peak if running_peak > 0 else 0.0

            # 1. 恐慌卖出(到期)
            if panic_qty > 0 and i >= panic_exit_idx:
                px = E[i]
                if px and px == px:
                    amt = panic_qty * px
                    cst, brk = etf_trade_cost(amt)
                    cash += amt - cst
                    s4_sell += amt
                    s4_cost += cst
                    _accrue_costs(brk, cst)
                    turnover += amt
                    ret = (px / panic_entry_px - 1) - (cst / amt if amt else 0.0) if panic_entry_px else 0.0
                    panic_trades.append({
                        "signal": panic_sig_d, "entry": panic_entry_px, "exit": px,
                        "entry_date": panic_entry_date, "exit_date": d,
                        "ret": ret, "hold_days": i - panic_entry_idx})
                    panic_qty = 0.0
                    panic_entry_px = 0.0
                    panic_sig_d = None
                    panic_entry_date = None

            # 2. 恐慌买入(次日, 无持仓才买)
            if panic_qty == 0 and d in entry_dates:
                px = E[i]
                if np.isfinite(px) and px > 0:
                    bpx = B[i]
                    bond_val = bond_qty * bpx if np.isfinite(bpx) else 0.0
                    budget = (cash + bond_val) * self.panic_pct
                    q = int(budget / (px * LOT)) * LOT
                    if q > 0:
                        amt = q * px
                        cst, brk = etf_trade_cost(amt)
                        need = amt + cst
                        if cash < need and np.isfinite(bpx) and bpx > 0 and bond_qty > 0:
                            shortfall = need - cash
                            bq = int(np.ceil(shortfall / bpx / LOT)) * LOT
                            bq = min(bq, int(bond_qty / LOT) * LOT)
                            if bq > 0:
                                b_amt = bq * bpx
                                bcst, bbrk = etf_trade_cost(b_amt)
                                cash += b_amt - bcst
                                bond_qty -= float(bq)
                                bond_sell += b_amt
                                bond_cost += bcst
                                _accrue_costs(bbrk, bcst)
                                turnover += b_amt
                        cash -= amt + cst
                        s4_buy += amt
                        s4_cost += cst
                        _accrue_costs(brk, cst)
                        turnover += amt
                        panic_qty = float(q)
                        panic_entry_px = px
                        panic_exit_idx = i + self.panic_hold
                        panic_entry_idx = i
                        panic_entry_date = d
                        panic_sig_d = cal[i - 1] if i > 0 and cal[i - 1] in sig_dates else None

            # 3. 风险预算再平衡(季度全量 + 月度漂移硬触发)
            rebalance_today = False
            w = None
            if i in full_idx:
                current_basket = full_idx[i]
                rebalance_today = True
            elif i in month_idx and current_basket is not None:
                w = rb.target_weights(float(V[i]), dd, target_vol=self.target_vol,
                                      bond=self.bond_structural)
                eq_val = float(np.where(np.isfinite(P[i]), qty * P[i], 0.0).sum())
                actual_eq = eq_val / nav_prev if nav_prev > 0 else 0.0
                rebalance_today = rb.should_rebalance(actual_eq, w["equity"], self.drift_tol)

            if rebalance_today:
                if w is None:
                    w = rb.target_weights(float(V[i]), dd, target_vol=self.target_vol,
                                          bond=self.bond_structural)
                if dd > self.dd_threshold:
                    dd_events.append({"date": d, "drawdown": dd,
                                      "w_eq_raw": rb.equity_weight(float(V[i]), target_vol=self.target_vol),
                                      "w_eq_de_risked": w["equity"]})
                eq_weight_hist.append((d, w["equity"]))

                # 权益 sleeve: 等权, 目标价值 = nav_prev * w["equity"]
                new_codes = current_basket["沪"] + current_basket["深"]
                for cd in prices.columns:
                    if cd in new_codes:
                        continue
                    j = col[cd]
                    if qty[j] > 0:
                        px = P[i, j]
                        if np.isfinite(px) and px > 0:
                            amt = qty[j] * px
                            cst, brk = stock_trade_cost(amt, d, True)
                            cash += amt - cst
                            s1_sell += amt
                            s1_cost += cst
                            _accrue_costs(brk, cst)
                            turnover += amt
                            qty[j] = 0.0
                target_value = nav_prev * w["equity"]
                per = target_value / len(new_codes) if new_codes else 0.0
                for cd in new_codes:
                    j = col[cd]
                    px = P[i, j]
                    if not np.isfinite(px) or px <= 0 or not np.isfinite(per):
                        nan_skips += 1
                        continue
                    tq = int(per / px / LOT) * LOT
                    dq = tq - qty[j]
                    if dq > 0:
                        amt = dq * px
                        cst, brk = stock_trade_cost(amt, d, False)
                        cash -= amt + cst
                        qty[j] += dq
                        s1_buy += amt
                        s1_cost += cst
                        _accrue_costs(brk, cst)
                        turnover += amt
                    elif dq < 0:
                        amt = -dq * px
                        cst, brk = stock_trade_cost(amt, d, True)
                        cash += amt - cst
                        qty[j] += dq
                        s1_sell += amt
                        s1_cost += cst
                        _accrue_costs(brk, cst)
                        turnover += amt

                # 国债 sleeve
                bpx = B[i]
                if np.isfinite(bpx) and bpx > 0:
                    panic_val = panic_qty * (E[i] if np.isfinite(E[i]) else 0.0)
                    target_bond_value = max(0.0, nav_prev * w["bond"] - panic_val)
                    tq = int(target_bond_value / bpx / LOT) * LOT
                    dq = tq - bond_qty
                    if dq > 0:
                        amt = dq * bpx
                        cst, brk = etf_trade_cost(amt)
                        cash -= amt + cst
                        bond_qty += float(dq)
                        bond_buy += amt
                        bond_cost += cst
                        _accrue_costs(brk, cst)
                        turnover += amt
                    elif dq < 0:
                        amt = -dq * bpx
                        cst, brk = etf_trade_cost(amt)
                        cash += amt - cst
                        bond_qty += float(dq)
                        bond_sell += amt
                        bond_cost += cst
                        _accrue_costs(brk, cst)
                        turnover += amt

            # 4. 打新 accrue(骑个股市值)
            mv = np.where(np.isfinite(P[i]), qty * P[i], 0.0)
            sh_mv = float(mv @ is_sh)
            sz_mv = float(mv @ ~is_sh)
            s3_daily = (sh_mv * self.ipo_sh + sz_mv * self.ipo_sz) * self.ipo_mult / TRADING_DAYS
            cash += s3_daily
            s3_pnl += s3_daily

            # 5. 国债分红 + 现金逆回购 accrue
            bdiv = bond_qty * (B[i] if np.isfinite(B[i]) else 0.0) * BOND_DIV_YIELD / TRADING_DAYS
            cash += bdiv
            bond_div += bdiv
            cint = cash * self.cash_yield / TRADING_DAYS
            cash += cint
            cash_int += cint

            # 6. 逐日 NAV
            bond_val = bond_qty * (B[i] if np.isfinite(B[i]) else 0.0)
            nav[i] = cash + float(mv.sum()) + bond_val + panic_qty * (E[i] if E[i] == E[i] else 0.0)
            if not np.isfinite(nav[i]):
                raise RuntimeError(f"NAV 非有限 @ {d}: cash={cash} mv_sum={mv.sum():.1f} "
                                   f"bond_val={bond_val:.1f} bond_qty={bond_qty} "
                                   f"panic_qty={panic_qty} E={E[i]} 前一日NAV={nav[i-1] if i>0 else self.initial}")

        # ===== 归因 + 身份校验 =====
        div_value_end = float(np.nansum(qty * P[n - 1]))
        panic_value_end = panic_qty * (E[n - 1] if E[n - 1] == E[n - 1] else 0.0)
        bond_value_end = bond_qty * (B[n - 1] if B[n - 1] == B[n - 1] else 0.0)
        S1 = div_value_end - s1_buy + s1_sell - s1_cost
        S2 = bond_value_end - bond_buy + bond_sell - bond_cost + bond_div + cash_int
        S3 = s3_pnl
        S4 = panic_value_end - s4_buy + s4_sell - s4_cost
        check = self.initial + S1 + S2 + S3 + S4
        assert abs(check - nav[-1]) < 1.0, f"归因身份校验失败: {check:.2f} vs {nav[-1]:.2f}"

        eq_ws = [w for _, w in eq_weight_hist]
        self.result = {
            "cal": cal, "nav": nav, "S1": S1, "S2": S2, "S3": S3, "S4": S4,
            "s1_buy": s1_buy, "s1_sell": s1_sell, "s1_cost": s1_cost,
            "s4_buy": s4_buy, "s4_sell": s4_sell, "s4_cost": s4_cost,
            "bond_value_end": bond_value_end, "bond_buy": bond_buy, "bond_sell": bond_sell,
            "bond_cost": bond_cost, "bond_div": bond_div, "cash_int": cash_int,
            "turnover": turnover, "nan_skips": nan_skips, "cost": cost,
            "panic_trades": panic_trades, "dd_events": dd_events,
            "eq_weight_hist": eq_weight_hist,
            "eq_w_mean": float(np.mean(eq_ws)) if eq_ws else np.nan,
            "eq_w_min": float(np.min(eq_ws)) if eq_ws else np.nan,
            "eq_w_max": float(np.max(eq_ws)) if eq_ws else np.nan,
            "n_rebalances": len(eq_weight_hist), "n_panic_signals": len(sig_dates),
            "n_dd_events": len(dd_events),
            "full_run_start": quarters[0] if quarters else "2020-12-01",
        }
        return self.result


def _benchmark(start: str, end: str) -> dict:
    """沪深300 (000300 index_daily) 同期基准。"""
    c = _conn()
    s = pd.read_sql_query(
        "SELECT date, close FROM index_daily WHERE code='000300' AND close>0 AND date BETWEEN ? AND ? ORDER BY date",
        c, params=(start, end)).set_index("date")["close"]
    c.close()
    if len(s) < 2:
        return {}
    nav = s.values / s.values[0]
    return _metrics(nav)


def build_report(r: dict, params: dict) -> str:
    nav = r["nav"]
    cal = r["cal"]
    initial = params["初始资金"]
    full_start = r["full_run_start"]
    k = next((i for i, d in enumerate(cal) if d >= full_start), len(cal))

    def seg(a, b):
        return _metrics(nav[a:b + 1]) if b - a >= 2 else {}

    warm = seg(0, max(0, k - 1))
    full = seg(k, len(cal) - 1)
    allm = _metrics(nav)

    lines = []
    lines.append("# 配置引擎回测报告 (风险预算版)")
    lines.append("")
    lines.append(f"窗口: {cal[0]} ~ {cal[-1]} ({len(cal)} 交易日)  初始资金 ¥{initial:,.0f}")
    lines.append(f"预热期(100%现金): {cal[0]} ~ {cal[k-1] if k>0 else cal[0]}  完整运行期: {cal[k]} ~ {cal[-1]}")
    lines.append("")
    lines.append("## 框架参数")
    lines.append("")
    lines.append("| 参数 | 值 |")
    lines.append("|---|---|")
    for kk, vv in params.items():
        lines.append(f"| {kk} | {vv} |")
    lines.append("")
    lines.append("## 分段统计")
    lines.append("")
    lines.append("| 区间 | 年化收益 | 年化波动 | 夏普 | 最大回撤 | 结束倍数 |")
    lines.append("|---|---|---|---|---|---|")
    for name, m in ((f"预热期({cal[0]}~{cal[k-1] if k>0 else cal[0]})", warm),
                    (f"完整期({cal[k]}~{cal[-1]})", full), ("全区间", allm)):
        if m:
            lines.append(f"| {name} | {_fmt_pct(m.get('年化收益'))} | {_fmt_pct(m.get('年化波动'))} | "
                         f"{m.get('夏普'):.2f} | {_fmt_pct(m.get('最大回撤'))} | {m.get('结束倍数'):.3f} |")
    lines.append("")
    bench = _benchmark(cal[k], cal[-1]) if k < len(cal) else {}
    if bench:
        lines.append("### 完整期 vs 沪深300基准")
        lines.append("")
        lines.append("| | 年化收益 | 夏普 | 最大回撤 |")
        lines.append("|---|---|---|---|")
        lines.append(f"| 配置引擎(风险预算) | {_fmt_pct(full.get('年化收益'))} | {full.get('夏普'):.2f} | {_fmt_pct(full.get('最大回撤'))} |")
        lines.append(f"| 沪深300 | {_fmt_pct(bench.get('年化收益'))} | {bench.get('夏普'):.2f} | {_fmt_pct(bench.get('最大回撤'))} |")
        lines.append("")
    lines.append("## 各 sleeve 贡献 (P&L, 相对初始资金)")
    lines.append("")
    tot = initial
    for name, v in (("S1 红利底仓(权益)", r["S1"]), ("S2 国债ETF+现金", r["S2"]),
                    ("S3 打新", r["S3"]), ("S4 恐慌逆向", r["S4"])):
        lines.append(f"- {name}: ¥{v:+,.0f}  ({v/tot*100:+.2f}%)")
    lines.append(f"- **合计**: ¥{r['S1']+r['S2']+r['S3']+r['S4']:+,.0f}  "
                 f"({(r['S1']+r['S2']+r['S3']+r['S4'])/tot*100:+.2f}%)")
    lines.append("")
    lines.append("## 权益目标权重(活决策层的输出)")
    lines.append("")
    lines.append(f"- 均值 {r['eq_w_mean']*100:.1f}% / 最小 {r['eq_w_min']*100:.1f}% / 最大 {r['eq_w_max']*100:.1f}%")
    lines.append(f"- 再平衡次数: {r['n_rebalances']} (季度全量 + 月度漂移硬触发)")
    lines.append(f"- 回撤降仓触发次数: {r['n_dd_events']}")
    if r["dd_events"]:
        lines.append("")
        lines.append("| 日期 | 峰值回撤 | 权益原始权重 | 降仓后权重 |")
        lines.append("|---|---|---|---|")
        for e in r["dd_events"]:
            lines.append(f"| {e['date']} | {_fmt_pct(e['drawdown'])} | {e['w_eq_raw']*100:.1f}% | {e['w_eq_de_risked']*100:.1f}% |")
    lines.append("")
    lines.append("## 成本与换手")
    lines.append("")
    cst = r["cost"]
    lines.append(f"- 累计换手金额: ¥{r['turnover']:,.0f} (单边, 相对初始 {r['turnover']/initial*100:.0f}%)")
    lines.append(f"- 总成本: 佣金 ¥{cst['佣金']:,.0f} + 印花 ¥{cst['印花']:,.0f} + 滑点 ¥{cst['滑点']:,.0f} + 过户 ¥{cst['过户']:,.0f} "
                 f"= ¥{sum(cst.values()):,.0f}")
    lines.append(f"- NaN跳过: {r['nan_skips']} 次")
    lines.append("")
    lines.append("## 恐慌逆向交易日志")
    lines.append("")
    lines.append("| 信号日 | 买入日 | 买入价 | 卖出日 | 卖出价 | 持有 | 收益 |")
    lines.append("|---|---|---|---|---|---|---|")
    for t in r["panic_trades"]:
        lines.append(f"| {t.get('signal','-')} | {t.get('entry_date','-')} | {t.get('entry',0):.3f} | "
                     f"{t.get('exit_date','-')} | {t.get('exit',0):.3f} | {t.get('hold_days','-')} | "
                     f"{_fmt_pct(t.get('ret'))} |")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2018-02-28")
    ap.add_argument("--end", default="2026-08-31")
    ap.add_argument("--target-vol", type=float, default=rb.TARGET_VOL)
    ap.add_argument("--max-equity", type=float, default=rb.MAX_EQUITY)
    ap.add_argument("--bond", type=float, default=rb.BOND_STRUCTURAL)
    ap.add_argument("--drift-tol", type=float, default=rb.DRIFT_TOL)
    ap.add_argument("--dd-threshold", type=float, default=rb.DD_THRESHOLD)
    ap.add_argument("--dd-scale", type=float, default=rb.DD_EQUITY_SCALE)
    ap.add_argument("--ipo-mult", type=float, default=IPO_MULT)
    ap.add_argument("--initial", type=float, default=INITIAL_CAPITAL)
    ap.add_argument("--report", default=REPORT)
    args = ap.parse_args()

    bt = RiskBudgetBacktester(
        start=args.start, end=args.end, initial=args.initial,
        target_vol=args.target_vol, max_equity=args.max_equity,
        bond_structural=args.bond, drift_tol=args.drift_tol,
        dd_threshold=args.dd_threshold, dd_scale=args.dd_scale,
        ipo_mult=args.ipo_mult)
    r = bt.run()
    params = {
        "波动率目标": bt.target_vol, "权益封顶": bt.max_equity,
        "国债结构分散": bt.bond_structural, "漂移容差": bt.drift_tol,
        "回撤阈值": bt.dd_threshold, "回撤降仓比例": bt.dd_scale,
        "打新乘数": bt.ipo_mult, "初始资金": bt.initial,
    }
    rep = build_report(r, params)
    print(rep)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write(rep)
    print(f"\n[报告已落盘] {args.report}")
    print(f"[归因校验] S1+S2+S3+S4 = ¥{r['S1']+r['S2']+r['S3']+r['S4']:+,.0f} vs 期末NAV ¥{r['nav'][-1]:,.0f}")
    print(f"[NaN跳过] {r['nan_skips']} 次")


if __name__ == "__main__":
    main()
