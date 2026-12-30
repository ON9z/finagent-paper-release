"""09-03 GARCH 风控动态止损评估。

两段:
  §1 前提验证: A股市场等权收益(全宇宙 change_pct 均值)拟合 GARCH(1,1) → 验证波动率聚类
      (α=ARCH冲击项, β=GARCH持续项, α+β≈1 = 强聚类/长记忆)。scipy 手写 MLE(无 arch 库)。
  §2 可利用性: 鳄鱼(portfolio_2)真实 BUY 腿, 模拟「固定止损 vs 波动率缩放(ATR14)止损」两种出场,
      比谁在保护左尾(单腿最大亏损)的同时不牺牲总 PnL。
      - 固定止损: entry ×(1-X%), X∈{5,8,10}
      - ATR 止损: entry - k×ATR14(买入日因果 ATR), k∈{2,3,4}  ← GARCH σ 与 ATR 同为「近期波动率」,
        差别仅加权方式(指数 vs 等权), 止损宽度结论互通; GARCH 的部分在 §1 证明「波动率可预测→用近期σ定宽」。
      - T+1 感知(买入次日才查), 20 交易日时间止损封顶(未触发按第20日收盘离场)。
      - 触发判定: 当日 low <= stop → 离场价 = stop(若开盘跳空低于 stop 则取开盘价)。

诚实边界: 反事实非重模拟; 只对「已买入」的腿换出场规则, 不改信号/撮合/买入; 费用按对称近似
(买卖印花税/佣金接近, 比较结论对费用不敏感); 与真实卖出(基线)不同口径(基线含止盈/时间止损, 纯止损模拟不含止盈)。

用法: python backtest_garch.py
"""
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from src.agent.factor_backtester import FactorBacktester
from src.agent.execution_rule_backtester import load_crocodile_trades, reconstruct_legs, _load_daily_series

LOG2PI = np.log(2 * np.pi)


# ────────────────────────────────────────────────────────────────────────────
# §1 GARCH(1,1) MLE (scipy, normal innovations)
# ────────────────────────────────────────────────────────────────────────────

def _garch_sig2(w, a, b, eps2, sig2_0):
    n = len(eps2)
    sig2 = np.empty(n)
    sig2[0] = sig2_0
    for t in range(1, n):
        sig2[t] = w + a * eps2[t - 1] + b * sig2[t - 1]
    return sig2


def fit_garch11(ret: np.ndarray) -> dict | None:
    ret = np.asarray(ret, float)
    ret = ret[np.isfinite(ret)]
    n = len(ret)
    if n < 200:
        return None
    mu = float(ret.mean())
    eps = ret - mu
    eps2 = eps * eps
    var0 = float(eps2.mean())

    def nll(p):
        w, a, b = p
        if w <= 0 or a < 0 or b < 0 or a + b >= 0.999:
            return 1e10
        sig2 = _garch_sig2(w, a, b, eps2, var0)
        if np.any(sig2 <= 0) or not np.all(np.isfinite(sig2)):
            return 1e10
        return 0.5 * np.sum(np.log(sig2) + eps2 / sig2) + 0.5 * n * LOG2PI

    res = minimize(nll, x0=[0.05 * var0, 0.08, 0.90], method="Nelder-Mead",
                   options={"maxiter": 3000, "xatol": 1e-7, "fatol": 1e-7})
    w, a, b = res.x
    sig2 = _garch_sig2(w, a, b, eps2, var0)
    return dict(omega=float(w), alpha=float(a), beta=float(b), pers=float(a + b),
                mu=mu, sigma=np.sqrt(sig2), n=n, converged=bool(res.success))


def premise_market_garch(df: pd.DataFrame):
    mkt = df.groupby("date")["change_pct"].mean().dropna()
    ret = (mkt / 100.0).values   # change_pct 是百分数 → 换成小数
    print(f"[§1 前提] 市场等权日收益: {len(ret)} 个交易日, 均值 {ret.mean()*100:.3f}% 标准差 {ret.std()*100:.3f}%", flush=True)
    g = fit_garch11(ret)
    if g is None:
        print("  GARCH 拟合失败(样本<200)"); return None
    print(f"  GARCH(1,1): ω={g['omega']:.2e}  α(ARCH冲击)={g['alpha']:.3f}  "
          f"β(GARCH持续)={g['beta']:.3f}  α+β(持久性)={g['pers']:.3f}", flush=True)
    print(f"  解读: α+β→1 表示波动率冲击近乎永久持续 = 强聚类(今日高波动→明日大概率仍高波动), "
          f"前提成立{'✓' if g['pers'] > 0.95 else '(较弱)'}", flush=True)
    # 平方收益自相关(ARCH效应)
    from scipy import stats as _st
    r2 = (ret - ret.mean()) ** 2
    acf1 = np.corrcoef(r2[:-1], r2[1:])[0, 1]
    print(f"  平方收益 1 阶自相关 = {acf1:.3f} (显著>0 即 ARCH 效应, 与 GARCH α>0 一致)", flush=True)
    return g


# ────────────────────────────────────────────────────────────────────────────
# §2 止损出场模拟
# ────────────────────────────────────────────────────────────────────────────

def _atr14_causal(df: pd.DataFrame):
    """每行的因果 ATR14(只用当日及之前, 不含当日 close 的跨日跳空? 用 Wilder 简化)。"""
    h, l, c = df["high"].values.astype(float), df["low"].values.astype(float), df["close"].values.astype(float)
    pc = np.roll(c, 1)
    pc[0] = c[0]
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    s = pd.Series(tr).rolling(14, min_periods=5).mean().values
    return s


def simulate_stops(legs: list[dict], cap: int = 20):
    symbols = {l["symbol"] for l in legs}
    daily = _load_daily_series(symbols)
    atr_cache: dict[str, np.ndarray] = {}
    for sym, df in daily.items():
        atr_cache[sym] = _atr14_causal(df)

    rules = [("fixed5", "fixed", 0.05), ("fixed8", "fixed", 0.08), ("fixed10", "fixed", 0.10),
             ("atr2", "atr", 2.0), ("atr3", "atr", 3.0), ("atr4", "atr", 4.0)]

    # 收集每条腿在每个规则下的结果
    out: dict[str, list[dict]] = {r[0]: [] for r in rules}
    n_skip = 0
    for leg in legs:
        sym = leg["symbol"]
        df = daily.get(sym)
        if df is None or df.empty:
            n_skip += 1
            continue
        dates = df["date"].values
        bi = int(np.searchsorted(dates, leg["buy_date"]))
        if bi < 0 or bi >= len(dates):
            n_skip += 1
            continue
        entry = float(leg["buy_price"])
        atr = float(atr_cache[sym][bi]) if atr_cache[sym][bi] == atr_cache[sym][bi] else None
        lows = df["low"].values.astype(float)
        opens = df["open"].values.astype(float) if "open" in df else df["close"].values.astype(float)
        closes = df["close"].values.astype(float)
        qty = int(leg["qty"])
        for name, kind, k in rules:
            if kind == "fixed":
                stop = entry * (1 - k)
            else:  # atr
                if atr is None or atr <= 0:
                    stop = None
                else:
                    stop = entry - k * atr
            if stop is None or stop <= 0:
                out[name].append(None)
                continue
            exit_price = None
            exit_i = None
            for t in range(bi + 1, min(bi + 1 + cap, len(dates))):
                lo = lows[t]
                if lo <= stop:
                    op = opens[t]
                    exit_price = stop if op >= stop else op   # 跳空低开取下限
                    exit_i = t
                    break
            if exit_price is None:
                exit_i = min(bi + cap, len(dates) - 1)
                exit_price = closes[exit_i]
            pnl = (exit_price - entry) * qty
            out[name].append({"pnl": pnl, "stopped": exit_price <= stop if exit_price else False,
                              "hold": (exit_i - bi) if exit_i is not None else cap})
    return out, n_skip


def _stats(pnls: list[float]):
    a = np.array([p for p in pnls if p is not None], float)
    if len(a) == 0:
        return None
    return dict(n=len(a), total=float(a.sum()), win_rate=float((a > 0).mean()),
                avg=float(a.mean()), max_loss=float(a.min()), max_gain=float(a.max()))


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    df = bt._data()["df"]
    print(f"数据 {len(df)} 行 | {df['date'].min()} ~ {df['date'].max()} | 载入 {time.time()-t0:.0f}s", flush=True)

    premise_market_garch(df)

    trades = load_crocodile_trades()
    closed, open_lots, unmatched = reconstruct_legs(trades)
    print(f"\n[§2 止损模拟] 平仓腿 {len(closed)} | 未平仓尾仓 {len(open_lots)} | T+1违规卖 {len(unmatched)}", flush=True)
    out, n_skip = simulate_stops(closed)

    print(f"\n{'规则':8s} {'腿数':>5s} {'总PnL(毛)':>12s} {'胜率':>6s} {'均腿':>9s} {'单腿最大亏损':>12s} {'单腿最大盈利':>12s}")
    rows = []
    for name in out:
        s = _stats([x["pnl"] for x in out[name] if x is not None])
        if s is None:
            continue
        rows.append((name, s))
    for name, s in rows:
        print(f"{name:8s} {s['n']:5d} {s['total']:12,.0f} {s['win_rate']:6.1%} "
              f"{s['avg']:9,.0f} {s['max_loss']:12,.0f} {s['max_gain']:12,.0f}")

    # 左尾保护 vs 总 PnL 代价
    print(f"\n  解读: 波动率缩放(atr*)在「单腿最大亏损」上若比固定(fixed*)更浅且总 PnL 不显著下降, "
          f"则动态止损=有效风控; 若总 PnL 被止损砍掉大半而左尾无改善, 则动态止损证伪(卖太早成本>保护收益)。", flush=True)
    print(f"  跳过(无日线)腿 {n_skip}", flush=True)
    print(f"\n总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
