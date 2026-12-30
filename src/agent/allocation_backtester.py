"""配置引擎回测 — P2. 四 sleeve 时间序列合成:
  红利底仓(80%, 季度全量再平衡) + 现金逆回购(20%) + 打新(骑个股市值, 沪深分档) + 恐慌逆向(510300, fixed_20).

定位: 不是找策略, 是把已证明「不输」的四件事合成一条 8 年 NAV, 回答「合起来多少/回撤多深/每块贡献多少」。
诚实边界(见 docs/allocation-engine-backtest-plan.md §11):
  - 红利底仓有预热期(2018-02~2020-11 空转 100% 现金), 因 MIN_HISTORY=3 需 3 个年末快照, 最早 2020-12 成形。
  - 打新按期望年化建模(沪8.5%含科创/深4.84%近3年实际), 非 IPO-by-IPO; 随个股市值浮动, 乘数档做敏感度。
  - 恐慌退出 fixed_20(与 live panic_rebalance 一致, 非样本内调参); 信号 z>2(不碰 P1c 的 z>3.5 事后优化)。
  - 逆回购无历史利率表 → flat 2%(参数), 贡献二阶。

用法:
  python -m src.agent.allocation_backtester --bootstrap                # 慢: 季度末 select() 缓存 (~16min)
  python -m src.agent.allocation_backtester --bootstrap --start 2020-12-01 --end 2021-06-30   # 短窗口冒烟
  python -m src.agent.allocation_backtester                             # 快: 读缓存 + 模拟 + 报告
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CACHE = r"<EXCLUDED_DATA_ROOT>\allocation_baskets.json"
REPORT = r"C:/Users/<USER>\finagent\docs\allocation-backtest-report.md"

# ===== 组合参数(默认; 敏感度用 --ipo-mult 等覆盖) =====
INITIAL_CAPITAL = 1_000_000.0
DIV_WEIGHT = 0.80            # 红利底仓目标权重
CASH_WEIGHT = 0.20           # 现金逆回购权重(仅文档用途, 现金实际=NAV-底仓-恐慌)
IPO_SH_YIELD = 0.085         # 沪市打新年化(含科创, 近3年实际)
IPO_SZ_YIELD = 0.0484        # 深市打新年化(近3年实际)
IPO_MULT = 1.0               # 打新乘数(敏感度档 0/0.5/1/1.5)
CASH_YIELD = 0.02            # 逆回购 flat 年化(无历史表)
PANIC_SIGMA = 2.0            # 恐慌 z 阈值(锁死, 不碰 z>3.5)
PANIC_HOLD_DAYS = 20         # fixed_20
PANIC_PCT = 0.20             # 用可用现金的 20%
PANIC_ETF = "510300"
BOND_ETF = "511010"            # 国债ETF(P5a: 现金sleeve升级为国债)
BOND_WEIGHT = 0.20             # 国债ETF目标权重(=原现金20%)
BOND_DIV_YIELD = 0.025         # 国债ETF分红~2.5%/年(未复权价未含, 合成日股息近似总收益; 保守可 --bond-div-yield 0)
# ===== 成本模型 =====
COMMISSION = 0.00025         # 佣金 0.025% 双边
MIN_COMMISSION = 5.0
SLIPPAGE_STOCK = 0.001       # 个股滑点 0.1%
SLIPPAGE_ETF = 0.0002        # ETF 滑点 0.02%
TRANSFER = 0.00001           # 过户费 0.001% 双边
STAMP_LO = 0.0005            # 印花税 0.05%(2023-08-28 起)
STAMP_HI = 0.001             # 印花税 0.1%(之前)
STAMP_CHANGE = "2023-08-28"
LOT = 100
TRADING_DAYS = 250


def _conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=60000")
    return c


def mkt_of(code: str) -> str:
    return "沪" if code.startswith(("60", "688")) else "深"


def quarter_ends(start: str, end: str) -> list[str]:
    """季度末(3/6/9/12 月)交易日列表, 从 daily_basic_monthly trade_date 取(保证 select 精确命中)。"""
    c = _conn()
    rows = c.execute(
        "SELECT DISTINCT trade_date FROM daily_basic_monthly WHERE trade_date>=? AND trade_date<=? "
        "ORDER BY trade_date", (start, end)).fetchall()
    c.close()
    return [r[0] for r in rows if r[0][5:7] in ("03", "06", "09", "12")]


def stamp_rate(d: str) -> float:
    return STAMP_LO if d >= STAMP_CHANGE else STAMP_HI


def stock_trade_cost(amount: float, d: str, is_sell: bool) -> tuple[float, dict]:
    comm = max(amount * COMMISSION, MIN_COMMISSION)
    slip = amount * SLIPPAGE_STOCK
    stamp = amount * stamp_rate(d) if is_sell else 0.0
    trans = amount * TRANSFER
    return comm + slip + stamp + trans, {"佣金": comm, "印花": stamp, "滑点": slip, "过户": trans}


def etf_trade_cost(amount: float) -> tuple[float, dict]:
    comm = max(amount * COMMISSION, MIN_COMMISSION)
    slip = amount * SLIPPAGE_ETF
    return comm + slip, {"佣金": comm, "印花": 0.0, "滑点": slip, "过户": 0.0}


def bootstrap_baskets(quarters: list[str], cache: str = CACHE, force: bool = False) -> dict:
    """每个季度末 select(asof) → {asof: {沪:[codes], 深:[codes], 结构}}. 断点续跑(跳过已缓存)。"""
    from src.agent.dividend_lowvol_selector import select
    baskets = {}
    if os.path.exists(cache) and not force:
        try:
            baskets = json.load(open(cache, encoding="utf-8"))
        except Exception:
            baskets = {}
    for i, asof in enumerate(quarters):
        if asof in baskets:
            continue
        r = select(asof=asof)
        if r.get("error"):
            print(f"[bootstrap] {asof}: {r['error']} (跳过, 沿用上期)")
            baskets[asof] = None
        else:
            baskets[asof] = {
                "沪": [s["code"] for s in r["沪"]],
                "深": [s["code"] for s in r["深"]],
                "结构": r.get("结构", ""),
            }
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(baskets, f, ensure_ascii=False, indent=2)
        b = baskets[asof]
        print(f"[bootstrap] {asof}: {b['结构'] if b else 'empty'} ({i+1}/{len(quarters)})")
    return baskets


def load_prices(calendar: list[str], codes: list[str]) -> pd.DataFrame:
    """qfq 日线 close, reindex 到 calendar, 前向填充(停牌保持昨收)。"""
    c = _conn()
    q = "SELECT code, date, close FROM stock_daily_qfq WHERE code IN (%s) AND close>0" % ",".join("?" * len(codes))
    px = pd.read_sql_query(q, c, params=codes)
    c.close()
    piv = px.pivot(index="date", columns="code", values="close")
    return piv.reindex(calendar).ffill()


def load_etf(calendar: list[str]) -> pd.Series:
    c = _conn()
    s = pd.read_sql_query(
        "SELECT date, close FROM stock_daily WHERE code=? AND close>0 ORDER BY date",
        c, params=(PANIC_ETF,)).set_index("date")["close"]
    c.close()
    return s.reindex(calendar).ffill()


def load_bond(calendar: list[str]) -> pd.Series:
    """国债ETF 未复权 close(分红用合成日股息补, 见 BOND_DIV_YIELD)。"""
    c = _conn()
    s = pd.read_sql_query(
        "SELECT date, close FROM stock_daily WHERE code=? AND close>0 ORDER BY date",
        c, params=(BOND_ETF,)).set_index("date")["close"]
    c.close()
    return s.reindex(calendar).ffill()


def panic_signal_dates(calendar: list[str], sigma: float) -> list[str]:
    """恐慌信号日期列表(跌停家数 250 日滚动 z > sigma, shift(1) 排除当日)。

    从 2016 起加载(滚动 250 日需要回测起点前 1 年历史), 再截取 >=calendar[0] 的信号。
    """
    from src.analysis.panic_extreme import _load_counts
    df = _load_counts("2016-01-01", calendar[-1])
    s = df["limit_down"].astype(float)
    mu = s.rolling(250, min_periods=250).mean().shift(1)
    sd = s.rolling(250, min_periods=250).std().shift(1)
    df["z"] = (s - mu) / sd.replace(0, np.nan)
    return df[(df["z"] > sigma) & (df["date"] >= calendar[0])]["date"].tolist()


def _metrics(nav: np.ndarray, days_per_year: int = TRADING_DAYS) -> dict:
    n = len(nav)
    if n < 2:
        return {"年化收益": np.nan, "年化波动": np.nan, "夏普": np.nan,
                "最大回撤": np.nan, "结束倍数": nav[-1] / nav[0] if n else np.nan}
    ret = nav[1:] / nav[:-1] - 1
    years = n / days_per_year
    ann = (nav[-1] / nav[0]) ** (1 / years) - 1 if nav[0] > 0 and years > 0 else np.nan
    vol = ret.std() * np.sqrt(days_per_year) if len(ret) else np.nan
    sharpe = (ret.mean() / ret.std() * np.sqrt(days_per_year)) if ret.std() > 1e-8 else np.nan
    peak = np.maximum.accumulate(nav)
    mdd = (1 - nav / peak).max()
    return {"年化收益": ann, "年化波动": vol, "夏普": sharpe,
            "最大回撤": mdd, "结束倍数": nav[-1] / nav[0]}


class AllocationBacktester:
    def __init__(self, *, start="2018-02-28", end="2026-08-31",
                 initial=INITIAL_CAPITAL, div_weight=DIV_WEIGHT,
                 ipo_sh=IPO_SH_YIELD, ipo_sz=IPO_SZ_YIELD, ipo_mult=IPO_MULT,
                 cash_yield=CASH_YIELD, panic_sigma=PANIC_SIGMA, panic_hold=PANIC_HOLD_DAYS,
                 panic_pct=PANIC_PCT, bond_weight=BOND_WEIGHT, bond_div_yield=BOND_DIV_YIELD,
                 cache=CACHE):
        self.start = start
        self.end = end
        self.initial = initial
        self.div_weight = div_weight
        self.ipo_sh = ipo_sh
        self.ipo_sz = ipo_sz
        self.ipo_mult = ipo_mult
        self.cash_yield = cash_yield
        self.panic_sigma = panic_sigma
        self.panic_hold = panic_hold
        self.panic_pct = panic_pct
        self.bond_weight = bond_weight
        self.bond_div_yield = bond_div_yield
        self.cache = cache

    def run(self):
        c = _conn()
        cal = [r[0] for r in c.execute(
            "SELECT DISTINCT date FROM stock_daily WHERE code=? AND date BETWEEN ? AND ? ORDER BY date",
            (PANIC_ETF, self.start, self.end)).fetchall()]
        c.close()
        if len(cal) < 2:
            raise RuntimeError(f"日历空: {self.start}~{self.end}")

        # 篮子(从 2020-12 起)
        quarters = [q for q in quarter_ends(self.start, self.end) if q >= "2020-12-01"]
        baskets = {}
        if os.path.exists(self.cache):
            baskets = json.load(open(self.cache, encoding="utf-8"))
        baskets = {q: baskets[q] for q in quarters if q in baskets and baskets.get(q)}

        all_codes = sorted({cd for b in baskets.values() for cd in (b["沪"] + b["深"])})
        if not all_codes:
            raise RuntimeError("无篮子: 先跑 --bootstrap")

        prices = load_prices(cal, all_codes)   # DataFrame, index=cal, cols=code
        etf = load_etf(cal)
        bond = load_bond(cal)
        sig_dates = set(panic_signal_dates(cal, self.panic_sigma))
        # 恐慌次日买入(可执行): 信号日 → 下一交易日收盘买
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
        n = len(cal)
        n_codes = len(prices.columns)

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
        s2_pnl = s3_pnl = 0.0
        bond_buy = bond_sell = bond_cost = 0.0
        bond_div = cash_int = 0.0
        turnover = 0.0
        nan_skips = 0
        cost = {"佣金": 0.0, "印花": 0.0, "滑点": 0.0, "过户": 0.0}
        panic_trades = []

        nav = np.zeros(n)
        rebalance_idx = {idx_of[q]: baskets[q] for q in quarters if q in idx_of}
        bond_reb_idx = {idx_of[q] for q in quarter_ends(self.start, self.end) if q in idx_of}

        def _accrue_costs(brk, total):
            for k, v in brk.items():
                cost[k] += v

        for i in range(n):
            d = cal[i]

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

            # 2. 恐慌买入(次日, 无持仓才买; 资金=防御sleeve(现金+国债)的 panic_pct, 先现金后卖国债)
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

            # 3. 季度全量再平衡
            if i in rebalance_idx:
                b = rebalance_idx[i]
                new_codes = b["沪"] + b["深"]
                nav_prev = nav[i - 1] if i > 0 else self.initial
                target_value = nav_prev * self.div_weight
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
                # 卖光不在新篮子的旧持仓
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

            # 3b. 国债ETF 再平衡(季度, 20% 目标, 减去恐慌占用的仓位)
            if i in bond_reb_idx:
                nav_prev = nav[i - 1] if i > 0 else self.initial
                bpx = B[i]
                if np.isfinite(bpx) and bpx > 0:
                    panic_val = panic_qty * (E[i] if np.isfinite(E[i]) else 0.0)
                    target_bond_value = max(0.0, nav_prev * self.bond_weight - panic_val)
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

            # 4. 打新 accrue(骑个股市值, 沪深分档, 乘数)
            # 未持仓晚期IPO股在早期是 NaN 价, 0*NaN=NaN 会污染 cash → 非有限价视为 0
            mv = np.where(np.isfinite(P[i]), qty * P[i], 0.0)
            sh_mv = float(mv @ is_sh)
            sz_mv = float(mv @ ~is_sh)
            s3_daily = (sh_mv * self.ipo_sh + sz_mv * self.ipo_sz) * self.ipo_mult / TRADING_DAYS
            cash += s3_daily
            s3_pnl += s3_daily

            # 5. 国债ETF 分红 + 残余现金逆回购 accrue
            bdiv = bond_qty * (B[i] if np.isfinite(B[i]) else 0.0) * self.bond_div_yield / TRADING_DAYS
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

        self.result = {
            "cal": cal, "nav": nav, "S1": S1, "S2": S2, "S3": S3, "S4": S4,
            "s1_buy": s1_buy, "s1_sell": s1_sell, "s1_cost": s1_cost,
            "s4_buy": s4_buy, "s4_sell": s4_sell, "s4_cost": s4_cost,
            "bond_value_end": bond_value_end, "bond_buy": bond_buy, "bond_sell": bond_sell,
            "bond_cost": bond_cost, "bond_div": bond_div, "cash_int": cash_int,
            "turnover": turnover, "nan_skips": nan_skips, "cost": cost,
            "panic_trades": panic_trades,
            "n_rebalances": len(rebalance_idx), "n_panic_signals": len(sig_dates),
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


def _fmt_pct(x) -> str:
    return "N/A" if (x is None or (isinstance(x, float) and x != x)) else f"{x*100:+.2f}%"


def build_report(r: dict, params: dict) -> str:
    nav = r["nav"]
    cal = r["cal"]
    initial = params["初始资金"]
    full_start = r["full_run_start"]
    # 分段切点
    k = next((i for i, d in enumerate(cal) if d >= full_start), len(cal))

    def seg_metrics(a, b):
        if b - a < 2:
            return {}
        return _metrics(nav[a:b + 1])

    warm = seg_metrics(0, max(0, k - 1))
    full = seg_metrics(k, len(cal) - 1)
    allm = _metrics(nav)

    lines = []
    lines.append("# 配置引擎回测报告 (P2)")
    lines.append("")
    lines.append(f"窗口: {cal[0]} ~ {cal[-1]} ({len(cal)} 交易日)  初始资金 ¥{initial:,.0f}")
    lines.append(f"预热期(红利空转): {cal[0]} ~ {cal[k-1] if k>0 else cal[0]}  完整运行期: {cal[k]} ~ {cal[-1]}")
    lines.append("")
    lines.append("## 组合参数")
    lines.append("")
    lines.append("| 参数 | 值 |")
    lines.append("|---|---|")
    for kk, vv in params.items():
        lines.append(f"| {kk} | {vv} |")
    lines.append("")
    lines.append("## 分段统计 (预热期 vs 完整期 vs 全区间)")
    lines.append("")
    lines.append("| 区间 | 年化收益 | 年化波动 | 夏普 | 最大回撤 | 结束倍数 |")
    lines.append("|---|---|---|---|---|---|")
    warm_label = f"预热期({cal[0]}~{cal[k-1] if k > 0 else cal[0]})"
    full_label = f"完整期({cal[k]}~{cal[-1]})"
    for name, m in ((warm_label, warm), (full_label, full), ("全区间", allm)):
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
        lines.append(f"| 配置引擎 | {_fmt_pct(full.get('年化收益'))} | {full.get('夏普'):.2f} | {_fmt_pct(full.get('最大回撤'))} |")
        lines.append(f"| 沪深300 | {_fmt_pct(bench.get('年化收益'))} | {bench.get('夏普'):.2f} | {_fmt_pct(bench.get('最大回撤'))} |")
        lines.append("")
    lines.append("## 各 sleeve 贡献 (P&L, 相对初始资金)")
    lines.append("")
    tot = initial
    for name, v in (("S1 红利底仓", r["S1"]), ("S2 国债ETF+现金", r["S2"]),
                    ("S3 打新", r["S3"]), ("S4 恐慌逆向", r["S4"])):
        lines.append(f"- {name}: ¥{v:+,.0f}  ({v/tot*100:+.2f}%)")
    lines.append(f"- **合计**: ¥{r['S1']+r['S2']+r['S3']+r['S4']:+,.0f}  "
                 f"({(r['S1']+r['S2']+r['S3']+r['S4'])/tot*100:+.2f}%)")
    lines.append("")
    lines.append("## 成本与换手")
    lines.append("")
    c = r["cost"]
    lines.append(f"- 累计换手金额: ¥{r['turnover']:,.0f} (单边, 相对初始 {r['turnover']/initial*100:.0f}%)")
    lines.append(f"- 总成本: 佣金 ¥{c['佣金']:,.0f} + 印花 ¥{c['印花']:,.0f} + 滑点 ¥{c['滑点']:,.0f} + 过户 ¥{c['过户']:,.0f} "
                 f"= ¥{sum(c.values()):,.0f}")
    lines.append(f"- 再平衡次数: {r['n_rebalances']}  恐慌信号次数: {r['n_panic_signals']}")
    lines.append("")
    lines.append("## 恐慌逆向交易日志")
    lines.append("")
    lines.append("| 信号日 | 买入日 | 买入价 | 卖出日 | 卖出价 | 持有 | 收益 |")
    lines.append("|---|---|---|---|---|---|---|")
    for t in r["panic_trades"]:
        if t.get("_pending"):
            continue
        lines.append(f"| {t.get('signal','-')} | {t.get('entry_date','-')} | {t.get('entry',0):.3f} | "
                     f"{t.get('exit_date','-')} | {t.get('exit',0):.3f} | {t.get('hold_days','-')} | "
                     f"{_fmt_pct(t.get('ret'))} |")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bootstrap", action="store_true")
    ap.add_argument("--force-bootstrap", action="store_true")
    ap.add_argument("--start", default="2018-02-28")
    ap.add_argument("--end", default="2026-08-31")
    ap.add_argument("--ipo-mult", type=float, default=IPO_MULT)
    ap.add_argument("--ipo-sh", type=float, default=IPO_SH_YIELD)
    ap.add_argument("--ipo-sz", type=float, default=IPO_SZ_YIELD)
    ap.add_argument("--cash-yield", type=float, default=CASH_YIELD)
    ap.add_argument("--bond-weight", type=float, default=BOND_WEIGHT)
    ap.add_argument("--bond-div-yield", type=float, default=BOND_DIV_YIELD)
    ap.add_argument("--panic-sigma", type=float, default=PANIC_SIGMA)
    ap.add_argument("--initial", type=float, default=INITIAL_CAPITAL)
    ap.add_argument("--report", default=REPORT)
    args = ap.parse_args()

    if args.bootstrap or args.force_bootstrap:
        # 只 bootstrap 红利篮子有意义的季度(2020-12 起; 之前预热期必然空, 白跑)
        qs = [q for q in quarter_ends(args.start, args.end) if q >= "2020-12-01"]
        bootstrap_baskets(qs, force=args.force_bootstrap)

    bt = AllocationBacktester(
        start=args.start, end=args.end, initial=args.initial,
        ipo_sh=args.ipo_sh, ipo_sz=args.ipo_sz, ipo_mult=args.ipo_mult,
        cash_yield=args.cash_yield, panic_sigma=args.panic_sigma,
        bond_weight=args.bond_weight, bond_div_yield=args.bond_div_yield)
    r = bt.run()
    params = {
        "红利底仓权重": bt.div_weight, "打新沪年化": bt.ipo_sh, "打新深年化": bt.ipo_sz,
        "打新乘数": bt.ipo_mult, "逆回购年化": bt.cash_yield, "国债ETF权重": bt.bond_weight,
        "国债ETF分红": bt.bond_div_yield, "恐慌z阈值": bt.panic_sigma,
        "恐慌持有日": bt.panic_hold, "恐慌仓位(现金%)": bt.panic_pct,
        "初始资金": bt.initial,
    }
    rep = build_report(r, params)
    print(rep)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write(rep)
    print(f"\n[报告已落盘] {args.report}")
    # 身份校验已在 run() 里 assert; 这里再打印一眼
    print(f"[归因校验] S1+S2+S3+S4 = ¥{r['S1']+r['S2']+r['S3']+r['S4']:+,.0f} vs 期末NAV ¥{r['nav'][-1]:,.0f}")
    print(f"[NaN跳过] {r['nan_skips']} 次(停牌/未上市无价, 资金留现金)")


if __name__ == "__main__":
    main()
