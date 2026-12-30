"""鳄鱼(portfolio_2)执行规则反事实回测器 — 把「研究员」从挖 alpha 因子转向「优化鳄鱼执行」的验证引擎。

给定鳄鱼真实成交史(sim_trades), 对三种执行规则假设做反事实 PnL 对比(基线 vs 变体):

  A. 收紧买点动量阈值  —— 只保留「强动量」买入腿, 砍掉中段弱买(数据: 追高买赢/中段买亏)
  B. 卖点延迟(让利润奔跑) —— 把实际卖价换成 +N 日后的收盘价(数据: 卖太早踏空>卖在低点)
  C. 提高总部署 —— 买入数量 ×k(数据: 99.8% 现金闲置, 好信号没放大)

基线 = 真实成交史按 FIFO 腿重建的已实现 PnL(对账 sim_daily_snapshots 做 sanity)。

诚实边界(与 [[finagent-crocodile-execution-quality]] 一致, 不得当作等价验证):
  - 反事实 ≠ 重模拟: 只在真实成交日志上做腿级变换, 不改信号生成/撮合/持仓时序。
  - 买点动量两套: 全时 buy_pos(stock_daily 高/低, 轻度未来函数) + 因果 buy_pos_causal(分钟线截至买点, 无未来函数)。
  - 卖点延迟忽略 T+1 与资金占用, 纯价格层面; 无前向价格(数据末端)的腿跳过并计数。
  - 提高部署假设现金充足(当前 99.8% 现金, ×4 仍远未触顶), 线性放大, 未复刻费用非线性。

用法:
    python -m src.agent.execution_rule_backtester
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict

import pandas as pd

MARKET_DATA_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MINUTE_BARS_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"


# ────────────────────────────────────────────────────────────────────────────
# 1. 读成交 + FIFO 腿重建
# ────────────────────────────────────────────────────────────────────────────

def load_crocodile_trades() -> pd.DataFrame:
    """读鳄鱼(portfolio_2)全部成交, 按时间排序。"""
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        rows = conn.execute(
            "SELECT t.symbol, t.direction, t.quantity, t.price, t.amount, t.total_cost, t.executed_at "
            "FROM sim_trades t JOIN sim_portfolios p ON t.portfolio_id=p.id "
            "WHERE p.name='portfolio_2' ORDER BY t.executed_at, t.id").fetchall()
    finally:
        conn.close()
    df = pd.DataFrame(rows, columns=["symbol", "direction", "quantity", "price",
                                     "amount", "total_cost", "executed_at"])
    df["date"] = df["executed_at"].str.slice(0, 10)
    df["quantity"] = df["quantity"].astype(int)
    df["price"] = df["price"].astype(float)
    df["amount"] = df["amount"].astype(float)
    df["total_cost"] = df["total_cost"].astype(float)
    return df


def reconstruct_legs(trades: pd.DataFrame) -> tuple[list[dict], list[dict], list[dict]]:
    """FIFO 腿重建(T+1 感知)。

    每只股票 BUY 拆成按时间序的 lot, SELL 依次消耗最早的可卖 lot。
    A股 T+1: 当日买入的 lot(available_qty=0)当日不可卖 → SELL 只匹配 buy_date < sell_date 的 lot,
    消除「同日卖旧仓+买新仓」被误配成 0 日往返的伪影(此前 +74K 延迟卖结论的主因)。

    返回 (closed_legs, open_lots, unmatched_sells):
      closed_legs[i]      = {symbol, buy_date, buy_price, sell_date, sell_price, qty, buy_fee, sell_fee}
      open_lots[i]        = {symbol, buy_date, buy_price, qty, buy_fee}(未平仓尾仓, 不计入 PnL)
      unmatched_sells[i]  = {symbol, sell_date, qty} 当日无可卖 lot 的卖出(T+1 违规或窗口外旧仓)。
    费用口径: BUY fee = total_cost - amount; SELL fee = amount - total_cost(均为正值)。
    """
    lots: dict[str, list] = defaultdict(list)   # symbol -> [[qty, price, date, fee_remain, ts], ...]
    closed: list[dict] = []
    unmatched: list[dict] = []
    for r in trades.itertuples():
        sym = r.symbol
        if r.direction == "BUY":
            fee = r.total_cost - r.amount          # >0
            # ts 归一化到「分钟」: 成交时间戳有 'T' 与 ' ' 两种分隔符, 统一成 ' ' 再取前 16 位,
            # 与 minute_bars 的 'YYYY-MM-DD HH:MM' 对齐(含买点所在那一分钟, 见 attach_features)。
            ts = str(r.executed_at).replace("T", " ")[:16]
            lots[sym].append([r.quantity, r.price, r.date, fee, ts])
        else:
            qty_remaining = int(r.quantity)
            if qty_remaining <= 0:
                continue
            sell_fee_total = r.amount - r.total_cost   # >0
            sell_fee_per_share = sell_fee_total / qty_remaining
            while qty_remaining > 0 and lots[sym]:
                lot = lots[sym][0]
                if lot[2] >= r.date:   # 当日(或更晚)买入 → T+1 锁定, 不可卖
                    break
                take = min(qty_remaining, lot[0])
                buy_fee_share = lot[3] * (take / lot[0])
                closed.append({
                    "symbol": sym,
                    "buy_date": lot[2], "buy_price": lot[1], "buy_ts": lot[4],
                    "sell_date": r.date, "sell_price": r.price,
                    "qty": take,
                    "buy_fee": buy_fee_share,
                    "sell_fee": sell_fee_per_share * take,
                })
                lot[0] -= take
                lot[3] -= buy_fee_share
                qty_remaining -= take
                if lot[0] <= 0:
                    lots[sym].pop(0)
            if qty_remaining > 0:   # 当日无可卖 lot(T+1 违规)或窗口外旧仓
                unmatched.append({"symbol": sym, "sell_date": r.date, "qty": qty_remaining})
    open_lots = [
        {"symbol": sym, "buy_date": lot[2], "buy_price": lot[1],
         "qty": lot[0], "buy_fee": lot[3]}
        for sym, lst in lots.items() for lot in lst if lot[0] > 0
    ]
    return closed, open_lots, unmatched


def leg_pnl(leg: dict) -> float:
    """单腿已实现 PnL = (卖价-买价)*qty - 买费 - 卖费。"""
    return (leg["sell_price"] - leg["buy_price"]) * leg["qty"] - leg["buy_fee"] - leg["sell_fee"]


# ────────────────────────────────────────────────────────────────────────────
# 2. 特征: 买点动量(pos/chg/ret_5d) + 卖点前向收盘价
# ────────────────────────────────────────────────────────────────────────────

def _load_daily_series(symbols: set[str]) -> dict[str, pd.DataFrame]:
    """每个 symbol 的 stock_daily 时序(date 升序), 列 high/low/close/change_pct。"""
    if not symbols:
        return {}
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        q = "SELECT code, date, high, low, close, change_pct FROM stock_daily " \
            "WHERE code IN (%s) AND close>0 ORDER BY code, date" % ",".join("?" * len(symbols))
        rows = conn.execute(q, sorted(symbols)).fetchall()
    finally:
        conn.close()
    out: dict[str, pd.DataFrame] = {}
    for code, date, high, low, close, chg in rows:
        out.setdefault(code, []).append((date, high, low, close, chg))
    return {
        code: pd.DataFrame(recs, columns=["date", "high", "low", "close", "change_pct"])
               .reset_index(drop=True)
        for code, recs in out.items()
    }


def _idx_at(df: pd.DataFrame, d: str) -> int:
    """date 升序 DataFrame 中, 第一个 >= d 的位置; 找不到返回 -1。"""
    pos = df["date"].searchsorted(d)
    if pos < len(df):
        return int(pos)
    return -1


def _load_minute_bars(legs: list[dict]) -> dict[str, list[tuple[str, float, float]]]:
    """每个 symbol 在买日当天的分钟线 [(ts16, high, low), ...], ts 升序。

    ts16 = timestamp 前 16 位 'YYYY-MM-DD HH:MM'(对齐买点 ts 的分钟粒度)。
    只取买日当天的 bar(substr(timestamp,1,10) IN 买日集合), 避免加载全史。
    """
    by_sym: dict[str, set[str]] = defaultdict(set)
    for leg in legs:
        by_sym[leg["symbol"]].add(leg["buy_date"])
    conn = sqlite3.connect(MINUTE_BARS_DB, timeout=10)
    try:
        out: dict[str, list[tuple[str, float, float]]] = {}
        for sym, dates in by_sym.items():
            ph = ",".join("?" * len(dates))
            rows = conn.execute(
                f"SELECT timestamp, high, low FROM minute_bars "
                f"WHERE code=? AND substr(timestamp,1,10) IN ({ph}) "
                f"ORDER BY timestamp",
                [sym, *sorted(dates)]).fetchall()
            out[sym] = [(str(r[0])[:16], float(r[1]), float(r[2])) for r in rows]
    finally:
        conn.close()
    return out


def attach_features(legs: list[dict]) -> dict[str, dict]:
    """为每个腿附买点特征与卖点前向价格。

    返回 features[key] = {buy_pos, buy_pos_causal, buy_chg, ret_5d, fwd},
      key = (symbol, buy_date, sell_date, qty)(腿唯一)。
      buy_pos         = (买价-当日low)/(当日high-当日low), 全时高/低(轻度未来函数, 一阶近似)。
      buy_pos_causal  = (买价-截至买点low)/(截至买点high-截至买点low), 用分钟线, 无未来函数。
                        截至买点 = 分钟线 ts <= 买点 ts 的 bar + 买价本身(保证买价落在区间内)。
      ret_5d   = close[buy]/close[buy-5] - 1(因果, 只用买日前)。
      fwdN     = close[sell_date + N 交易日](卖点后 N 日收盘, raw, 无前向价则 None)。
    """
    symbols = {leg["symbol"] for leg in legs}
    daily = _load_daily_series(symbols)
    minute = _load_minute_bars(legs)
    feats: dict[str, dict] = {}
    for leg in legs:
        sym = leg["symbol"]
        df = daily.get(sym)
        if df is None or df.empty:
            continue
        key = (sym, leg["buy_date"], leg["sell_date"], leg["qty"])
        bi = _idx_at(df, leg["buy_date"])
        si = _idx_at(df, leg["sell_date"])

        buy_pos = buy_chg = ret_5d = None
        if bi >= 0:
            row = df.iloc[bi]
            hi, lo = float(row["high"]), float(row["low"])
            if hi > lo > 0:
                buy_pos = round((leg["buy_price"] - lo) / (hi - lo), 4)
            elif hi == lo > 0:
                buy_pos = 1.0   # 一字板(涨停/跌停封死, 无区间): 全价即当日最高 → 强动量
            buy_chg = float(row["change_pct"]) if row["change_pct"] is not None else None
            if bi - 5 >= 0:
                c0 = float(df.iloc[bi]["close"])
                c5 = float(df.iloc[bi - 5]["close"])
                if c5 > 0:
                    ret_5d = round(c0 / c5 - 1.0, 4)

        # 因果买点动量: 截至买点时刻的当日区间(分钟线, 无未来函数)
        buy_pos_causal = None
        bp = leg["buy_price"]
        buy_ts = leg.get("buy_ts")
        hi_so_far = float("-inf")
        lo_so_far = float("inf")
        for ts, h, l in minute.get(sym, []):
            if ts <= buy_ts:
                hi_so_far = max(hi_so_far, h)
                lo_so_far = min(lo_so_far, l)
            else:
                break
        if hi_so_far == float("-inf"):   # 买日前无分钟线(如 07-31 宇宙未满)
            hi_so_far = lo_so_far = None
        if hi_so_far is not None:
            hi = max(hi_so_far, bp)
            lo = min(lo_so_far, bp)
            if hi > lo:
                buy_pos_causal = round((bp - lo) / (hi - lo), 4)
            elif hi == lo > 0:
                buy_pos_causal = 1.0   # 截至买点一路一字封板(无区间)

        fwd = {}
        for n in (1, 3, 5):
            fwd[n] = float(df.iloc[si + n]["close"]) if si >= 0 and si + n < len(df) else None

        hold_days = (si - bi) if (si >= 0 and bi >= 0) else None
        feats[key] = {"buy_pos": buy_pos, "buy_pos_causal": buy_pos_causal,
                      "buy_chg": buy_chg, "ret_5d": ret_5d,
                      "hold_days": hold_days, "fwd": fwd}
    return feats


def leg_key(leg: dict) -> tuple:
    return (leg["symbol"], leg["buy_date"], leg["sell_date"], leg["qty"])


# ────────────────────────────────────────────────────────────────────────────
# 3. 规则变体(每个变体返回新腿列表的已实现 PnL + 统计)
# ────────────────────────────────────────────────────────────────────────────

def _pnl_stats(legs: list[dict]) -> dict:
    if not legs:
        return {"pnl": 0.0, "n": 0, "win_rate": None}
    pnls = [leg_pnl(l) for l in legs]
    wins = sum(1 for p in pnls if p > 0)
    return {
        "pnl": round(sum(pnls), 2),
        "n": len(legs),
        "win_rate": round(wins / len(legs), 4),
        "avg_pnl": round(sum(pnls) / len(legs), 2),
    }


def baseline(legs: list[dict]) -> dict:
    return _pnl_stats(legs)


def rule_tighten_momentum(legs: list[dict], feats: dict, pos_min: float) -> dict:
    """A: 只保留 buy_pos >= pos_min 的强动量腿, 砍掉弱买。无 pos 的腿(数据缺失)丢弃并计数。"""
    kept, dropped, nofeat = [], [], 0
    for leg in legs:
        p = feats.get(leg_key(leg), {}).get("buy_pos")
        if p is None:
            nofeat += 1
            continue
        (kept if p >= pos_min else dropped).append(leg)
    s_kept, s_dropped = _pnl_stats(kept), _pnl_stats(dropped)
    return {"pos_min": pos_min, "kept": s_kept, "dropped": s_dropped,
            "n_no_feat": nofeat,
            "delta_pnl": round(s_kept["pnl"] - baseline(legs)["pnl"], 2)}


def rule_tighten_momentum_causal(legs: list[dict], feats: dict, pos_min: float) -> dict:
    """A'(因果版): 同 rule_tighten_momentum, 但用 buy_pos_causal(分钟线, 无未来函数) 判定。
    无因果 pos 的腿(买日前无分钟线)丢弃并计数。"""
    kept, dropped, nofeat = [], [], 0
    for leg in legs:
        p = feats.get(leg_key(leg), {}).get("buy_pos_causal")
        if p is None:
            nofeat += 1
            continue
        (kept if p >= pos_min else dropped).append(leg)
    s_kept, s_dropped = _pnl_stats(kept), _pnl_stats(dropped)
    return {"pos_min": pos_min, "kept": s_kept, "dropped": s_dropped,
            "n_no_feat": nofeat,
            "delta_pnl": round(s_kept["pnl"] - baseline(legs)["pnl"], 2)}


def rule_delay_sell(legs: list[dict], feats: dict, n: int) -> dict:
    """B: 卖价换成 +n 日收盘价(让利润奔跑)。无前向价的腿按原价(不延迟)计入并计数。"""
    shifted, n_missing = [], 0
    for leg in legs:
        fwd = feats.get(leg_key(leg), {}).get("fwd", {})
        if n in fwd and fwd[n] is not None:
            shifted.append({**leg, "sell_price": fwd[n]})
        else:
            n_missing += 1
            shifted.append(leg)
    s = _pnl_stats(shifted)
    return {"hold_extra_days": n, **s, "n_no_fwd": n_missing,
            "delta_pnl": round(s["pnl"] - baseline(legs)["pnl"], 2)}


def rule_scale_deployment(legs: list[dict], k: float) -> dict:
    """C: 数量 ×k(现金充足假设)。费用按比例放大(一阶线性)。"""
    scaled = [{**leg, "qty": int(leg["qty"] * k),
               "buy_fee": leg["buy_fee"] * k, "sell_fee": leg["sell_fee"] * k} for leg in legs]
    s = _pnl_stats(scaled)
    return {"scale": k, **s, "delta_pnl": round(s["pnl"] - baseline(legs)["pnl"], 2)}


def rule_combined(legs: list[dict], feats: dict, pos_min: float, n_delay: int) -> dict:
    """A+B 联合: 只保留强动量腿(买) 且 卖点延迟 n 日。量化两修复叠加的复利效应。"""
    kept = []
    for leg in legs:
        f = feats.get(leg_key(leg), {})
        p = f.get("buy_pos")
        if p is None or p < pos_min:
            continue
        sell_price = leg["sell_price"]
        fwd = f.get("fwd", {})
        if n_delay in fwd and fwd[n_delay] is not None:
            sell_price = fwd[n_delay]
        kept.append({**leg, "sell_price": sell_price})
    s = _pnl_stats(kept)
    return {"pos_min": pos_min, "hold_extra_days": n_delay, **s,
            "delta_pnl": round(s["pnl"] - baseline(legs)["pnl"], 2)}


# ────────────────────────────────────────────────────────────────────────────
# 4. 对账 + 报告
# ────────────────────────────────────────────────────────────────────────────

def _snapshot_pnl() -> float:
    """鳄鱼真实净值最新 cumulative_pnl(sim_daily_snapshots), 作 sanity。"""
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        row = conn.execute(
            "SELECT s.cumulative_pnl FROM sim_daily_snapshots s "
            "JOIN sim_portfolios p ON s.portfolio_id=p.id "
            "WHERE p.name='portfolio_2' ORDER BY s.date DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    return float(row[0]) if row and row[0] is not None else 0.0


def _fmt_money(v: float | None) -> str:
    return "N/A" if v is None else f"{v:+,.0f}"


def report() -> str:
    trades = load_crocodile_trades()
    closed, open_lots, unmatched = reconstruct_legs(trades)
    feats = attach_features(closed)

    base = baseline(closed)
    snap = _snapshot_pnl()

    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("鳄鱼(portfolio_2) 执行规则反事实回测")
    lines.append("=" * 72)
    lines.append(f"成交: BUY {int((trades['direction']=='BUY').sum())} / "
                 f"SELL {int((trades['direction']=='SELL').sum())} 笔")
    lines.append(f"平仓腿: {len(closed)}  未平仓尾仓: {len(open_lots)}  "
                 f"T+1无可卖lot的卖出: {len(unmatched)}")
    lines.append("")
    lines.append("[基线] 已实现 PnL")
    lines.append(f"  PnL = {_fmt_money(base['pnl'])}  (n={base['n']}, "
                 f"胜率 {base.get('win_rate') or 'N/A'}, 均腿 {base.get('avg_pnl')})")
    lines.append(f"  snapshot cumulative_pnl(含未平仓浮动) = {_fmt_money(snap)}  "
                 f"→ 差异 = 未平仓浮动盈亏 + 开盘前遗留(非本段可比)")
    lines.append("")

    # 诊断 1: 持有期(量化「卖太早」)
    hd = [feats[leg_key(l)]["hold_days"] for l in closed
          if feats.get(leg_key(l), {}).get("hold_days") is not None]
    if hd:
        import statistics as _st
        lines.append("[诊断1] 持有期(交易日, 买→卖)")
        lines.append(f"  中位={_st.median(hd):.1f}日  均值={_st.mean(hd):.1f}日  "
                     f"≤1日 {sum(1 for h in hd if h <= 1)}/{len(hd)}  "
                     f"≤3日 {sum(1 for h in hd if h <= 3)}/{len(hd)}  "
                     f">5日 {sum(1 for h in hd if h > 5)}/{len(hd)}")
        lines.append("")

    # 诊断 2: 买点动量分桶(往返 PnL, 验证「追高买赢/中段买亏」)
    lines.append("[诊断2] 买点动量分桶(买价在当日高/低位区间位置, 往返已实现 PnL)")

    def _buck(p):
        if p is None:
            return None
        if p > 0.8:
            return "追高 >0.8"
        if p < 0.2:
            return "低吸 <0.2"
        return "中段 0.2~0.8"
    grp = defaultdict(list)
    for l in closed:
        b = _buck(feats.get(leg_key(l), {}).get("buy_pos"))
        if b:
            grp[b].append(l)
    for label in ("追高 >0.8", "中段 0.2~0.8", "低吸 <0.2"):
        s = _pnl_stats(grp.get(label, []))
        lines.append(f"  {label:12s} n={s['n']:3d}  PnL={_fmt_money(s['pnl']):>10s}  "
                     f"胜率 {s.get('win_rate') or 'N/A'}")
    lines.append("")

    # 诊断 2c: 因果买点动量分桶(分钟线截至买点, 无未来函数)
    lines.append("[诊断2c] 因果买点动量分桶(分钟线截至买点区间位置, 无未来函数)")
    grpc = defaultdict(list)
    for l in closed:
        b = _buck(feats.get(leg_key(l), {}).get("buy_pos_causal"))
        if b:
            grpc[b].append(l)
    for label in ("追高 >0.8", "中段 0.2~0.8", "低吸 <0.2"):
        s = _pnl_stats(grpc.get(label, []))
        lines.append(f"  {label:12s} n={s['n']:3d}  PnL={_fmt_money(s['pnl']):>10s}  "
                     f"胜率 {s.get('win_rate') or 'N/A'}")
    lines.append("")

    # 规则 A: 收紧动量(全时高/低)
    lines.append("[A] 收紧买点动量阈值(全时高/低, 轻度未来函数)")
    for pos_min in (0.6, 0.7, 0.8, 0.9):
        r = rule_tighten_momentum(closed, feats, pos_min)
        lines.append(f"  pos≥{pos_min}: 保留 n={r['kept']['n']:3d} PnL={_fmt_money(r['kept']['pnl']):>10s} "
                     f"(砍掉 n={r['dropped']['n']:3d} PnL={_fmt_money(r['dropped']['pnl']):>10s})  "
                     f"Δ={_fmt_money(r['delta_pnl'])}")
    lines.append("")

    # 规则 A': 收紧动量(因果分钟线)
    lines.append("[A'] 收紧买点动量阈值(分钟线因果, 无未来函数)")
    for pos_min in (0.6, 0.7, 0.8, 0.9):
        r = rule_tighten_momentum_causal(closed, feats, pos_min)
        lines.append(f"  pos≥{pos_min}: 保留 n={r['kept']['n']:3d} PnL={_fmt_money(r['kept']['pnl']):>10s} "
                     f"(砍掉 n={r['dropped']['n']:3d} PnL={_fmt_money(r['dropped']['pnl']):>10s}, "
                     f"无分钟线 {r['n_no_feat']})  Δ={_fmt_money(r['delta_pnl'])}")
    lines.append("")

    # 规则 B: 卖点延迟
    lines.append("[B] 卖点延迟(让利润奔跑, 卖价换 +N 日收盘)")
    for n in (1, 3, 5):
        r = rule_delay_sell(closed, feats, n)
        lines.append(f"  +{n}日: PnL={_fmt_money(r['pnl']):>10s}  "
                     f"(Δ={_fmt_money(r['delta_pnl'])}, 无前向价 {r['n_no_fwd']} 腿按原价)")
    lines.append("")

    # 规则 C: 提高部署
    lines.append("[C] 提高总部署(数量 ×k, 现金充足线性)")
    for k in (2, 4):
        r = rule_scale_deployment(closed, k)
        lines.append(f"  ×{k}: PnL={_fmt_money(r['pnl']):>10s}  (Δ={_fmt_money(r['delta_pnl'])})")
    lines.append("")

    # 规则 A+B 联合: 收紧动量 + 延迟卖
    lines.append("[A+B] 联合: 收紧动量(pos≥0.8) + 卖点延迟")
    for n in (3, 5):
        r = rule_combined(closed, feats, 0.8, n)
        lines.append(f"  pos≥0.8 & +{n}日: n={r['n']:3d} PnL={_fmt_money(r['pnl']):>10s}  "
                     f"(Δ={_fmt_money(r['delta_pnl'])})")
    lines.append("")

    lines.append("注: 反事实非重模拟; 买点动量用全时高/低(轻度未来函数); 详情见模块 docstring。")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
