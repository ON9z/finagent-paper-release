"""网格交易回测框架 — 09-04 第4部分「网格交易(高波动 ETF 规则化收割)」的回测引擎。

定位: 5 个规则策略里唯一「数据全但深度不足」的一条(ETF 日线有 high/low, 但只有 8 个月)。
网格的本质是「在固定价格区间内低买高卖」, 做空波动率 + 赚均值回归。它的「确定性」是条件性的:
  只在区间内收敛, 趋势里是确定性亏损(越跌越买=隐式 martingale)。

所以本框架的诚实靶子**不是「网格赚多少」而是「网格在趋势里亏多少」** —— 报告里把「区间内盈亏」
和「出界(趋势)盈亏」拆开对比, 直击「确定性是条件性的」。

网格模型: 目标仓位 target(k) = base - k * cell(k = 价格所在格, 0=中线)。
  价格涨一格 → 卖 1 格(减仓); 价格跌一格 → 买 1 格(加仓)。越涨越卖、越跌越买。

两个引擎(都诚实, 口径不同):
  - close  模式(默认, 保守下限): 只看收盘价, 收盘跨格才成交。单日单方向 → 无 T+1 冲突。
  - highlow 模式(上限): 用日内 high/low 捕捉跨格往返。卖出量≤开盘持仓(T+1), 先卖后买保证
    当日买入不参与当日卖出。⚠ 假设日内同时触及高点和低点, 对往返收益是乐观上界。

⚠ 数据现实(**2026-09-29 订正**): 本条原写「stock_daily 的 ETF 日线只有 2026-01-05 起(约 8 个月);
  #31 只回补个股, 未回补 ETF(51/15)」—— ⛔ **那已过时**。实测(只读连生产库):
  ⭐ **ETF 日线已覆盖 `2016-01-04` 起** —— `51` 段 498 码 / 251,975 行 · `15` 段 761 码 / 415,276 行,
  区间均 `2016-01-04 → 2026-09-28`; ⭐ **pre-2026 的 ETF 行 = 471,874**(⚠ 口径与账本 `44` 记的
  「489 码 / 475,757 行」**不同** ⇒ 跨口径, ⛔ 不改写它的数)。
  ⇒ ⭐ **牛熊周期现在【可以直接用真 ETF】** (`--source stock` + ETF 码), 不必再拿指数代理 beta;
  ⚠ 而 `--source index` 仍保留(指数全历史更早, 且部分 ETF 上市晚于 2016 ⇒ 长周期仍可能需要它)。
  ⚠ 下游用法(`_lot` 的碎股规则、`--scan`、`_price` 等)**不受影响** —— 本条只改注释, ⛔ 无行为变更
  (⭐ 可证: 剥掉本模块 docstring 后 `ast.dump` 与改前相同)。
  ⚠ 与本条同源的过时声明还有一处, **已一并订正**: 记忆 `finagent-grid-backtester` 的 description
  原写「`index_daily` 代理跑(**ETF 未回补 2016**)」。
  全周期结论(09-04, 见记忆 finagent-grid-backtester): martingale 不爆(现金封顶卡死满仓), 但网格
  超额 100% 来自「半仓暴露」而非「低买高卖」, 网格交易本身在趋势里是负 alpha → 防御工具非收割器。

用法:
  python -m src.agent.grid_backtester --code 513310
  python -m src.agent.grid_backtester --code 513310 --mode highlow --gap 0.03 --n-levels 15
  python -m src.agent.grid_backtester --scan 10          # 成交额 top10 ETF 逐个跑, 出对比表
  python -m src.agent.grid_backtester --code 000300 --source index --start 2016-01-01  # 指数全历史(牛熊)
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from dataclasses import dataclass, field

import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
LOT = 100  # A股 ETF 最小交易单位 100 股(1手)


@dataclass
class GridConfig:
    code: str
    start: str = "2026-01-01"
    end: str = "2099-12-31"
    base_pct: float = 0.50   # 底仓(中线)占初始资金比例, 也是 T+1 高卖低买的前提
    cell_pct: float = 0.05   # 每格占初始资金比例(按中线价折算股数)
    n_levels: int = 10       # 中线上下各几格(满仓 = base + n_levels 格, 空仓 = base - n_levels 格)
    gap_pct: float = 0.02    # 每格间距(中线价的 %)
    commission: float = 0.0001  # 单边佣金(万1); ETF 无印花税
    extend: bool = False     # True=出界后继续买(纯 martingale, 趋势里一路加仓); False=出界停手只持有
    mode: str = "close"      # close | highlow
    initial_capital: float = 100_000.0
    source: str = "stock"    # stock=ETF日线(stock_daily) | index=指数(index_daily, 全历史代理 ETF beta)
    lot: int | None = 100    # 股数取整单位; None=允许碎股(指数价格高, 100股一手会碎成0)


def _lot(x: float, lot: int | None = 100) -> float:
    """按 lot 取整股数(ETF=100股一手; lot=None 允许碎股=纯纸面模拟, 用于指数)。"""
    if lot is None:
        return max(0.0, x)
    return float(max(0, int(round(x / lot)) * lot))


class GridBacktester:
    def __init__(self, cfg: GridConfig):
        self.cfg = cfg
        self.df: pd.DataFrame | None = None
        self.center: float = 0.0
        self.gap: float = 0.0
        self.base_shares: float = 0.0
        self.cell_shares: float = 0.0

    # ---- 数据 ----
    def load(self) -> bool:
        code = self.cfg.code.split(".")[0].zfill(6)
        table = "index_daily" if self.cfg.source == "index" else "stock_daily"
        c = sqlite3.connect(DB)
        c.execute("PRAGMA busy_timeout=60000")
        self.df = pd.read_sql_query(
            f"SELECT date, open, high, low, close FROM {table} "
            "WHERE code=? AND date>=? AND date<=? ORDER BY date",
            c, params=(code, self.cfg.start, self.cfg.end))
        c.close()
        if self.df.empty:
            print(f"[grid] {code} 无日线数据 ({table}), 先跑 #31 回补或换 code/source")
            return False
        # 剔除停牌/无成交(close<=0)
        self.df = self.df[self.df["close"] > 0].reset_index(drop=True)
        if len(self.df) < 2:
            print(f"[grid] {code} 有效交易日不足 2")
            return False
        return True

    # ---- 网格几何 ----
    def _price(self, k: int) -> float:
        """第 k 格的价格(0=中线)。"""
        return self.center + k * self.gap

    def _level(self, p: float) -> int:
        """价格 p 落在第几格(round 到最近格)。"""
        return int(round((p - self.center) / self.gap))

    def _clamp(self, k: int) -> int:
        if not self.cfg.extend:
            k = max(-self.cfg.n_levels, min(self.cfg.n_levels, k))
        return k

    # ---- 引擎 ----
    def run(self) -> dict:
        if self.df is None or self.df.empty:
            return {"error": "先 load()"}
        cfg = self.cfg
        self.center = float(self.df.iloc[0]["close"])
        self.gap = self.center * cfg.gap_pct
        self.base_shares = _lot(cfg.base_pct * cfg.initial_capital / self.center, cfg.lot)
        self.cell_shares = _lot(cfg.cell_pct * cfg.initial_capital / self.center, cfg.lot)
        if self.cell_shares <= 0:
            return {"error": "cell_pct 太小, 折算不足 1 手(指数用 --source index 允许碎股)"}

        fn = self._run_close if cfg.mode == "close" else self._run_highlow
        daily, realized = fn()
        return self._metrics(daily, realized)

    def _init_state(self):
        """初始: 底仓在中线价建仓(近似, 忽略建仓佣金)。"""
        cash = self.cfg.initial_capital - self.base_shares * self.center
        return cash, self.base_shares, self.center, 0.0  # cash, shares, avg_cost, realized

    def _run_close(self) -> tuple[list[dict], float]:
        cfg = self.cfg
        cash, shares, avg_cost, realized = self._init_state()
        last_level = 0
        daily = []
        for row in self.df.itertuples():
            close = float(row.close)
            target = self._clamp(self._level(close))
            delta = target - last_level
            if delta > 0:  # 涨 → 逐格卖
                for k in range(last_level + 1, target + 1):
                    if shares <= 0:
                        break
                    p = self._price(k)
                    n = min(float(self.cell_shares), shares)
                    gross = n * p
                    fee = gross * cfg.commission
                    cash += gross - fee
                    realized += (p - avg_cost) * n - fee
                    shares -= n
                    if shares <= 0:
                        avg_cost = 0.0
            elif delta < 0:  # 跌 → 逐格买
                for k in range(last_level - 1, target - 1, -1):
                    p = self._price(k)
                    n = float(self.cell_shares)
                    gross = n * p
                    fee = gross * cfg.commission
                    if cash < gross + fee:
                        break  # 现金耗尽, 停买(防隐式 martingale 无限加仓)
                    cash -= gross + fee
                    avg_cost = (avg_cost * shares + (p * n + fee)) / (shares + n)
                    shares += n
            last_level = target
            equity = cash + shares * close
            daily.append(self._day(row, close, target, cash, shares, equity))
        return daily, realized

    def _run_highlow(self) -> tuple[list[dict], float]:
        cfg = self.cfg
        cash, shares, avg_cost, realized = self._init_state()
        last_level = 0
        daily = []
        for row in self.df.itertuples():
            high, low, close = float(row.high), float(row.low), float(row.close)
            open_shares = shares  # T+1 卖出上限(当日买入不可当日卖)
            max_lvl = self._clamp(self._level(high))
            min_lvl = self._clamp(self._level(low))
            # 先卖(逐格上探, 卖出量≤开盘持仓 → T+1 天然满足)
            for k in range(last_level + 1, max_lvl + 1):
                if shares <= 0:
                    break
                p = self._price(k)
                n = min(float(self.cell_shares), shares)
                gross = n * p
                fee = gross * cfg.commission
                cash += gross - fee
                realized += (p - avg_cost) * n - fee
                shares -= n
                if shares <= 0:
                    avg_cost = 0.0
            # 再买(逐格下探, 现金封顶)
            for k in range(last_level - 1, min_lvl - 1, -1):
                p = self._price(k)
                n = float(self.cell_shares)
                gross = n * p
                fee = gross * cfg.commission
                if cash < gross + fee:
                    break
                cash -= gross + fee
                avg_cost = (avg_cost * shares + (p * n + fee)) / (shares + n)
                shares += n
            # 收盘重锚定到 close 所在格(下一交易日从此出发)
            last_level = self._clamp(self._level(close))
            equity = cash + shares * close
            daily.append(self._day(row, close, last_level, cash, shares, equity))
        return daily, realized

    def _day(self, row, close, level, cash, shares, equity) -> dict:
        # in_range 用「收盘价 vs 网格真实边界」判, 不能用被 clamp 过的 level(level 恒在 ±n 内,
        # 会永远 True → 趋势期盈亏恒 0)。出界=价格越过最外格, 网格已无格可收割。
        lo = self.center - self.cfg.n_levels * self.gap
        hi = self.center + self.cfg.n_levels * self.gap
        in_range = lo <= close <= hi
        return {"date": row.date, "close": close, "level": level,
                "shares": shares, "cash": cash, "equity": equity, "in_range": in_range}

    # ---- 指标(诚实靶子) ----
    def _metrics(self, daily: list[dict], realized: float) -> dict:
        cfg = self.cfg
        d = pd.DataFrame(daily)
        eq = d["equity"]
        capital = cfg.initial_capital
        first_close = float(self.df.iloc[0]["close"])
        last_close = float(self.df.iloc[-1]["close"])

        grid_ret = eq.iloc[-1] / capital - 1
        buyhold_ret = last_close / first_close - 1  # 全仓 ETF 买入持有(纯 beta)
        # ⚠ 2026-10-02 订正（账本 `44` 的重跑）: 原写 `fair_ret = base_pct * buyhold_ret`,
        #   注释断言「网格平均暴露≈base」。⛔ 那条断言【是假设, 从来没被量过】, 而实测不成立:
        #   8 只 2016 起的真 ETF / 2611 天, 网格【实际】平均暴露 = 0.025 ~ 0.581,
        #   **7/8 偏离 base 超 0.05**（最坏 510050: 0.128 对 0.50; 黄金 ETF 159934: 0.025）。
        #   ⭐ 后果: 拿「假设 50% 敞口」当同敞口基线, 会把 α 算歪 —— 最坏一例
        #   （159934 黄金 ETF, 十年翻数倍⇒网格长期空仓）α 从 -140.88% 修正到 +4.05%, 差 145pp。
        #   ⇒ ⭐ 保留旧口径 `fair_ret` 作【对照】, 另给用【实测敞口】的新基线;
        #     两者并摆, ⛔ 不删旧值（本仓「就地加订正, 不删原文」）。
        _eqf = eq.astype(float)
        _expo = (d["shares"].astype(float) * d["close"].astype(float) / _eqf.where(_eqf > 0))
        mean_exposure = float(_expo.dropna().mean()) if len(_expo.dropna()) else float("nan")
        fair_ret = cfg.base_pct * buyhold_ret          # 旧口径（假设暴露==base），保留作对照
        fair_ret_measured = mean_exposure * buyhold_ret  # ⭐ 用【实测】平均敞口

        def mdd(s: pd.Series) -> float:
            peak = s.cummax()
            return float(((s - peak) / peak).min())

        # 区间内 / 出界(趋势) 逐日盈亏拆分 —— 正确靶子
        dd = eq.diff().fillna(0.0)
        in_pnl = float(dd[d["in_range"]].sum())
        out_pnl = float(dd[~d["in_range"]].sum())

        # 交易笔数(买卖逐格计数)
        trades = 0
        for i in range(1, len(daily)):
            trades += abs(int(daily[i]["level"]) - int(daily[i - 1]["level"]))

        return {
            "code": cfg.code, "mode": cfg.mode, "n_days": len(d),
            "start": d["date"].iloc[0], "end": d["date"].iloc[-1],
            "center": round(self.center, 4), "gap": f"{cfg.gap_pct*100:.1f}%",
            "base_shares": self.base_shares, "cell_shares": self.cell_shares,
            "grid_return": grid_ret, "buyhold_return": buyhold_ret,
            "fair_return": fair_ret, "mean_exposure": mean_exposure,
            "fair_return_measured": fair_ret_measured,
            "harvest": grid_ret - fair_ret,       # 网格相对同敞口基线的往返收割(真价值)
            "harvest_measured": grid_ret - fair_ret_measured,  # ⭐ 用【实测敞口】的 α
            "excess": grid_ret - buyhold_ret,     # 网格相对全仓持有(含减仓踏空代价)
            "grid_mdd": mdd(eq), "buyhold_mdd": mdd(d["close"]),
            "in_range_pnl": in_pnl, "out_range_pnl": out_pnl,
            "n_trades": trades, "realized": realized,
        }

    # ---- 报告 ----
    def report(self, m: dict) -> str:
        L = []
        L.append(f"=== 网格回测: {m['code']} ({m['mode']}) ===")
        L.append(f"数据 {m['start']}~{m['end']} 共 {m['n_days']} 天 | "
                 f"中线 {m['center']} 格距 {m['gap']} | 底仓 {m['base_shares']} 股 每格 {m['cell_shares']} 股")
        L.append("")
        L.append(f"网格总收益:        {m['grid_return']*100:+.2f}%")
        L.append(f"买入持有(全仓ETF): {m['buyhold_return']*100:+.2f}%")
        L.append(f"同敞口持有(base%): {m['fair_return']*100:+.2f}%   ← ⚠ 旧口径: 假定暴露==base, "
                 f"而【实测】均暴露 {m['mean_exposure']:.3f} ⇒ 该基线⛔ 不是同敞口基线")
        L.append(f"同敞口持有(实测敞口): {m['fair_return_measured']*100:+.2f}%   ← ⭐ 用实测 {m['mean_exposure']:.3f} 算")
        L.append(f"网格α(旧口径):     {m['harvest']*100:+.2f}%")
        L.append(f"网格α(实测敞口):   {m['harvest_measured']*100:+.2f}%   ← ⭐ 收割的正 − 减仓让出的方向收益, 负=把大趋势让给市场")
        L.append(f"网格超额(相对全仓):{m['excess']*100:+.2f}%   ← 含减仓踏空的机会成本")
        L.append(f"网格最大回撤:      {m['grid_mdd']*100:.1f}%   vs 买入持有 {m['buyhold_mdd']*100:.1f}%")
        L.append(f"交易笔数(逐格):    {m['n_trades']} | 已实现盈亏 {m['realized']:+,.0f} 元")
        L.append("")
        L.append("--- 尺度翻转: 确定性是条件性的 ---")
        L.append(f"区间内(未出界)累计盈亏: {m['in_range_pnl']:+,.0f} 元")
        L.append(f"出界/趋势期间累计盈亏: {m['out_range_pnl']:+,.0f} 元   ← 网格在趋势里亏/踏空多少(正确靶子)")
        if m["out_range_pnl"] < 0:
            L.append("  ⚠ 趋势期亏损 → 网格「确定性收敛」只在区间内成立, 趋势里被击穿")
        return "\n".join(L)


# ---- CLI ----
def _scan_top(n: int, mode: str) -> None:
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=60000")
    codes = [r[0] for r in c.execute(
        "SELECT code FROM stock_daily WHERE code LIKE '51%' OR code LIKE '15%' "
        "GROUP BY code ORDER BY SUM(amount) DESC LIMIT ?", (n,)).fetchall()]
    c.close()
    print(f"=== 成交额 top{n} ETF 网格扫描 (close 模式) ===")
    print(f"{'code':>8} {'总收益':>8} {'持有':>8} {'超额':>8} {'网格回撤':>8} {'趋势期盈亏':>10}")
    rows = []
    for code in codes:
        bt = GridBacktester(GridConfig(code=code, mode=mode))
        if not bt.load():
            continue
        m = bt.run()
        if "error" in m:
            continue
        rows.append(m)
        print(f"{m['code']:>8} {m['grid_return']*100:>+7.1f}% {m['buyhold_return']*100:>+7.1f}% "
              f"{m['excess']*100:>+7.1f}% {m['grid_mdd']*100:>7.1f}% {m['out_range_pnl']:>+10,.0f}")
    if rows:
        pos = [r for r in rows if r["excess"] > 0]
        print(f"\n超额为正: {len(pos)}/{len(rows)} 只 (网格跑赢持有) —— 提醒: 8个月数据, 未过牛熊周期")


def main():
    ap = argparse.ArgumentParser(description="网格交易回测框架")
    ap.add_argument("--code", help="ETF 代码(如 513310)")
    ap.add_argument("--scan", type=int, help="扫描成交额 topN ETF 出对比表")
    ap.add_argument("--mode", default="close", choices=["close", "highlow"])
    ap.add_argument("--start", default="2026-01-01")
    ap.add_argument("--end", default="2099-12-31")
    ap.add_argument("--gap", type=float, default=0.02, help="格距(中线价 %), 默认 2%")
    ap.add_argument("--n-levels", type=int, default=10, help="上下各几格")
    ap.add_argument("--base", type=float, default=0.50, help="底仓占资金比例")
    ap.add_argument("--cell", type=float, default=0.05, help="每格占资金比例")
    ap.add_argument("--extend", action="store_true", help="出界继续买(martingale)")
    ap.add_argument("--capital", type=float, default=100_000.0)
    ap.add_argument("--source", default="stock", choices=["stock", "index"],
                    help="数据源: stock=ETF日线(stock_daily) | index=指数(index_daily, 全历史)")
    ap.add_argument("--lot", type=int, default=None,
                    help="股数取整单位(默认 stock=100/index=碎股); 指数价格高建议碎股")
    args = ap.parse_args()

    if args.scan:
        _scan_top(args.scan, args.mode)
        return
    if not args.code:
        ap.error("需要 --code 或 --scan")

    # lot 默认: stock→100(一手); index→None(碎股, 指数价格高 100 股会碎成 0)
    lot = args.lot if args.lot is not None else (100 if args.source == "stock" else None)
    cfg = GridConfig(code=args.code, start=args.start, end=args.end, mode=args.mode,
                     gap_pct=args.gap, n_levels=args.n_levels, base_pct=args.base,
                     cell_pct=args.cell, extend=args.extend, initial_capital=args.capital,
                     source=args.source, lot=lot)
    bt = GridBacktester(cfg)
    if not bt.load():
        return
    m = bt.run()
    if "error" in m:
        print("[grid]", m["error"])
        return
    print(bt.report(m))


if __name__ == "__main__":
    main()
