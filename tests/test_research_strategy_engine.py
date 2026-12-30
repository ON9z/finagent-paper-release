# -*- coding: utf-8 -*-
"""``src.research.strategy_engine`` 的行为判据（R2a）。

最重要的一条是 **黄金对齐**：同一份 ``order_script`` 分别喂给 :func:`run_spec` 和
``simulation.backtester.Backtester.run``，断言**每日 cash / 持仓数量 / 成交价**
逐格相等（0 容差）。脚本覆盖：普通买入、T+1 卖出、涨停买入被挡、跌停卖出被挡
（「整手取整」见 ``test_target_10050_buys_1000_not_1005``：Backtester 对非整手是
**拒绝**而不是调整，所以取整只能发生在引擎自己的目标股数计算里，⛔ 不能放进脚本
——否则两台机器的语义必然分叉）。

其余断言各咬一个失效方向：

- 当日买当日卖 ⇒ ``blocked["t1_sell"] == 1`` 且持仓不变；
- 涨停买入 ⇒ 被挡 + 计数；
- 10,050 元 / 10 元 ⇒ 1000 股（不是 1005）；
- ``score_override`` ⇒ top_k / 等权 / 单票上限 / 行业上限完全可预测；
- ``compute_scores`` 认 ``symbol`` 键（内部 rename 成 ``code``）且横截面 z 逐日归一；
- regime 读不到 000300 ⇒ ``SpecInvalid``（⛔ 不静默空仓）。
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd
import pytest

from src.agent import factor_library as fl
from src.research.spec import SpecInvalid, validate_spec
from src.research.strategy_engine import (
    _finite,
    _qty_for_notional,
    _regime_flags,
    _targets,
    compute_scores,
    run_spec,
    score_matrix_from_terms,
    targets_for_signal,
)
from src.simulation.backtester import Backtester

_DATES = ["2024-01-02", "2024-01-03", "2024-01-04",
          "2024-01-05", "2024-01-08", "2024-01-09"]
_D0, _D1, _D2, _D3, _D4, _D5 = _DATES


# ── 面板构造 ────────────────────────────────────────────────────────────────
def _panel_from_closes(closes: dict, industry: dict | None = None) -> pd.DataFrame:
    """``closes`` = {symbol: {date: close}}；open=high=low=close，pre_close=前收。"""
    rows = []
    for sym, series in closes.items():
        prev = None
        for d in _DATES:
            if d not in series:
                continue
            px = float(series[d])
            pre = float(prev) if prev is not None else px
            rows.append({
                "date": d, "symbol": sym, "open": px, "high": px, "low": px,
                "close": px, "pre_close": pre, "is_st": 0,
                "industry": (industry or {}).get(sym, "bank"),
            })
            prev = px
    return pd.DataFrame(rows)


def _golden_panel() -> pd.DataFrame:
    return _panel_from_closes({
        # 普通买卖：d1 买、d2 T+1 卖（d2 收盘 10.50）
        "600000": {_D0: 10.00, _D1: 10.00, _D2: 10.50, _D3: 10.50,
                   _D4: 10.50, _D5: 10.50},
        # d4 买、d5 卖
        "000001": {d: 12.00 for d in _DATES},
        # d1 涨停（pre 10.00 → close 11.00）：买入必须被挡
        "600519": {_D0: 10.00, _D1: 11.00, _D2: 11.00, _D3: 11.00,
                   _D4: 11.00, _D5: 11.00},
        # d2 买；d3 跌停（pre 8.00 → close 7.20）：卖出必须被挡
        "000002": {_D0: 8.00, _D1: 8.00, _D2: 8.00, _D3: 7.20,
                   _D4: 7.50, _D5: 7.50},
    })


def _simple_panel(dates: list[str], syms: list[str], price: float = 10.0,
                  industry: dict | None = None) -> pd.DataFrame:
    rows = []
    for d in dates:
        for s in syms:
            rows.append({
                "date": d, "symbol": s, "open": price, "high": price,
                "low": price, "close": price, "pre_close": price,
                "is_st": 0, "industry": (industry or {}).get(s, "bank"),
                "volume": 1_000_000_000, "list_date": "2000-01-01",
            })
    return pd.DataFrame(rows)


def _spec(**over) -> dict:
    s = {
        "spec_version": 1,
        "universe": "all",
        "start": "2024-01-01",
        "end": "2024-06-30",
        "score": {"terms": [
            {"factor": "ret", "params": {"days": 5}, "weight": 1.0,
             "transform": "rank"}],
            "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }
    for k, v in over.items():
        s[k] = v
    return s


# ── 1. 黄金对齐（执行机制，不是选股）────────────────────────────────────────
def test_golden_alignment_with_backtester():
    panel = _golden_panel()
    script = [
        (_D1, "600519", "BUY", 1000),   # 涨停 ⇒ 两台都被挡
        (_D1, "600000", "BUY", 1000),   # 普通买入
        (_D2, "600000", "SELL", 1000),  # T+1 卖出
        (_D2, "000002", "BUY", 1000),   # 普通买入
        (_D3, "000002", "SELL", 1000),  # 跌停 ⇒ 两台都被挡
        (_D4, "000001", "BUY", 1000),
        (_D5, "000001", "SELL", 1000),
    ]

    ours = run_spec(panel, _spec(), order_script=script,
                    initial_capital=1_000_000.0)

    def strategy(prev_data, current_date):
        out = []
        for dt, sym, direction, qty in script:
            if dt == current_date:
                out.append({"symbol": sym, "direction": direction,
                            "quantity": qty, "confidence": 1.0})
        return out

    bt = Backtester(initial_capital=1_000_000.0)
    bt.load_data(panel)
    theirs = bt.run(strategy)
    eq = theirs["equity_curve"]

    # ---- 每日 cash（0 容差）----
    ours_cash = {pd.Timestamp(d): float(c)
                 for d, c in zip(ours["nav"]["date"], ours["nav"]["cash"])}
    cash_cells = 0
    for _, row in eq.iterrows():
        d = pd.Timestamp(row["date"])
        assert d in ours_cash, f"我们的 nav 缺 {d}"
        assert ours_cash[d] == float(row["cash"]), (
            f"cash 不一致 @ {d}: ours={ours_cash[d]!r} bt={float(row['cash'])!r}")
        cash_cells += 1

    # ---- 每日持仓数量（0 容差）----
    theirs_trades = theirs["trades"]
    theirs_pos: dict[str, int] = {}
    theirs_hold: dict[pd.Timestamp, dict[str, int]] = {}
    for _, row in eq.iterrows():
        d_str = row["date"]
        day_tr = theirs_trades[theirs_trades["date"] == d_str]
        for tr in day_tr.itertuples():
            q = int(tr.quantity)
            cur = theirs_pos.get(tr.symbol, 0)
            cur = cur + q if tr.direction == "BUY" else cur - q
            if cur == 0:
                theirs_pos.pop(tr.symbol, None)
            else:
                theirs_pos[tr.symbol] = cur
        theirs_hold[pd.Timestamp(d_str)] = dict(theirs_pos)

    ours_hold: dict[pd.Timestamp, dict[str, int]] = {}
    for d, g in ours["holdings"].groupby("date", sort=False):
        ours_hold[pd.Timestamp(d)] = {
            str(s): int(q) for s, q in zip(g["symbol"], g["qty"])}

    holding_cells = 0
    for d in theirs_hold:
        a = ours_hold.get(d, {})
        b = {s: q for s, q in theirs_hold[d].items() if q != 0}
        assert set(a) == set(b), f"持仓标的集不一致 @ {d}: ours={set(a)} bt={set(b)}"
        for s in set(a) | set(b):
            assert a.get(s) == b.get(s), (
                f"持仓数量不一致 @ {d} {s}: ours={a.get(s)} bt={b.get(s)}")
            holding_cells += 1

    # ---- 成交价 / 数量（0 容差）----
    o = ours["trades"].copy()
    t = theirs_trades.copy()
    o["date"] = pd.to_datetime(o["date"])
    t["date"] = pd.to_datetime(t["date"])
    key = ["date", "symbol", "direction"]
    o = o.sort_values(key).reset_index(drop=True)
    t = t.sort_values(key).reset_index(drop=True)
    # 5 笔成交 = A 买 + A 卖 + D 买 + E 买 + E 卖；C 买（涨停）与 D 卖（跌停）被挡
    assert len(o) == len(t) == 5, (
        f"成交笔数不一致：ours={len(o)} bt={len(t)}（应为 5 笔）")
    for col in ("quantity", "price"):
        assert (o[col].to_numpy() == t[col].to_numpy()).all(), (
            f"{col} 不一致：ours={o[col].tolist()} bt={t[col].tolist()}")

    # 脚本确实覆盖了被挡的两类意图
    assert ours["meta"]["blocked"]["limit_up_buy"] == 1
    assert ours["meta"]["blocked"]["limit_down_sell"] == 1
    # 滑点确实按不利方向作用
    a_buy = o[(o["symbol"] == "600000") & (o["direction"] == "BUY")]
    assert float(a_buy["price"].iloc[0]) == 10.02

    n_cells = cash_cells + holding_cells + 2 * len(o)
    # 这个数只用于报告（见 task-R2a-report.md 的「黄金测试对齐数字」）
    assert n_cells > 0 and cash_cells == len(eq) == 5


# ── 2. T+1：当日买当日卖 ⇒ 被挡 ─────────────────────────────────────────────
def test_same_day_sell_is_blocked_by_t1():
    panel = _simple_panel([_D0, _D1, _D2], ["600000"])
    script = [(_D1, "600000", "BUY", 1000), (_D1, "600000", "SELL", 1000)]
    out = run_spec(panel, _spec(), order_script=script, initial_capital=100_000.0)

    assert out["meta"]["blocked"]["t1_sell"] == 1
    assert len(out["trades"]) == 1
    assert out["trades"]["direction"].iloc[0] == "BUY"
    h = out["holdings"]
    h_d1 = h[h["date"] == pd.Timestamp(_D1)]
    assert int(h_d1["qty"].sum()) == 1000, "当日卖出意图被 T+1 挡下，持仓应保持 1000"


# ── 3. 涨停买入被挡 ─────────────────────────────────────────────────────────
def test_limit_up_buy_is_blocked():
    panel = _golden_panel()
    script = [(_D1, "600519", "BUY", 1000)]
    out = run_spec(panel, _spec(), order_script=script,
                   initial_capital=1_000_000.0)
    assert out["meta"]["blocked"]["limit_up_buy"] == 1
    assert len(out["trades"]) == 0
    nav = out["nav"].set_index("date")
    assert float(nav.loc[pd.Timestamp(_D1), "cash"]) == 1_000_000.0


# ── F1：涨停只由符号感知的限价按**成交价**判定（无缺口启发式）───────────────
def test_f1_chinext_open_up_10pct_is_not_limit_up():
    panel = pd.DataFrame([
        {"date": _D0, "symbol": "300750", "open": 10.0, "high": 10.0,
         "low": 10.0, "close": 10.0, "pre_close": 10.0, "is_st": 0,
         "industry": "x"},
        {"date": _D1, "symbol": "300750", "open": 11.0, "high": 11.0,
         "low": 11.0, "close": 11.0, "pre_close": 10.0, "is_st": 0,
         "industry": "x"},
    ])
    spec = _spec(execution={"signal_lag_days": 1, "fill": "next_open",
                            "lot": 100})
    out = run_spec(panel, spec, order_script=[(_D1, "300750", "BUY", 1000)],
                   initial_capital=100_000.0)
    assert out["meta"]["blocked"]["limit_up_buy"] == 0
    assert len(out["trades"]) == 1
    # 20% 板：limit_up = 12.00；开盘 +10%（11.00，滑点后 11.02）必须成交
    assert float(out["trades"]["price"].iloc[0]) == 11.02


def test_f1_beijing_board_uses_30pct_limit():
    panel = pd.DataFrame([
        {"date": _D0, "symbol": "830799", "open": 10.0, "high": 10.0,
         "low": 10.0, "close": 10.0, "pre_close": 10.0, "is_st": 0,
         "industry": "x"},
        {"date": _D1, "symbol": "830799", "open": 12.1, "high": 12.1,
         "low": 12.1, "close": 12.1, "pre_close": 10.0, "is_st": 0,
         "industry": "x"},
    ])
    spec = _spec(execution={"signal_lag_days": 1, "fill": "next_open",
                            "lot": 100})
    out = run_spec(panel, spec, order_script=[(_D1, "830799", "BUY", 1000)],
                   initial_capital=100_000.0)
    # 北交所 30%：limit_up = 13.00；开盘 +21%（12.10，滑点后 12.12）必须成交
    assert out["meta"]["blocked"]["limit_up_buy"] == 0
    assert len(out["trades"]) == 1
    assert float(out["trades"]["price"].iloc[0]) == 12.12


def test_f1_limit_up_open_then_break_fills_at_close_like_backtester():
    panel = pd.DataFrame([
        {"date": _D0, "symbol": "600000", "open": 10.0, "high": 10.0,
         "low": 10.0, "close": 10.0, "pre_close": 10.0, "is_st": 0,
         "industry": "bank"},
        {"date": _D1, "symbol": "600000", "open": 11.0, "high": 11.0,
         "low": 10.4, "close": 10.5, "pre_close": 10.0, "is_st": 0,
         "industry": "bank"},
    ])
    script = [(_D1, "600000", "BUY", 1000)]
    spec = _spec(execution={"signal_lag_days": 1, "fill": "next_close",
                            "lot": 100})
    ours = run_spec(panel, spec, order_script=script, initial_capital=100_000.0)
    assert ours["meta"]["blocked"]["limit_up_buy"] == 0
    assert len(ours["trades"]) == 1
    assert float(ours["trades"]["price"].iloc[0]) == 10.52

    def strategy(prev, cur):
        return ([{"symbol": "600000", "direction": "BUY", "quantity": 1000,
                  "confidence": 1.0}] if cur == _D1 else [])

    bt = Backtester(initial_capital=100_000.0)
    bt.load_data(panel)
    theirs = bt.run(strategy)
    assert len(theirs["trades"]) == 1
    assert float(theirs["trades"]["price"].iloc[0]) == 10.52


# ── F2：ST 占住 top_k 名额 ⇒ 买被挡、权重留现金、⛔ 不替补下一名 ──────────
def test_st_in_topk_blocks_buy_and_does_not_substitute_next_name():
    dates = [_D0, _D1, _D2]
    rows = []
    for d in dates:
        for sym in ("600001", "000001", "000002"):
            rows.append({
                "date": d, "symbol": sym, "open": 10.0, "high": 10.0,
                "low": 10.0, "close": 10.0, "pre_close": 10.0,
                "is_st": 1 if sym == "600001" else 0, "industry": "bank"})
    panel = pd.DataFrame(rows)
    values = {"600001": 3.0, "000001": 2.0, "000002": 1.0}
    scores = _score_matrix(dates, list(values), values)
    spec = _spec(portfolio={"top_k": 2, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 1.0,
                            "industry_cap": 1.0})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    assert out["meta"]["blocked"]["st_buy"] == 1
    h_d1 = out["holdings"][out["holdings"]["date"] == pd.Timestamp(_D1)]
    assert set(h_d1["symbol"]) == {"000001"}, (
        "ST 占住 top_k 名额、权重留现金；⛔ 不静默替补 000002")
    nav = out["nav"].set_index("date")
    nav_d1 = float(nav.loc[pd.Timestamp(_D1), "nav"])
    cash_d1 = float(nav.loc[pd.Timestamp(_D1), "cash"])
    assert cash_d1 / nav_d1 > 0.45, "ST 的 0.5 权重应留在现金里（⛔ 不被放大）"
    w = float(h_d1["weight"].iloc[0])
    assert 0.45 < w < 0.55, f"非 ST 那只只应占 top_k 的一半权重，得到 {w}"


# ── F3：unknown 行业不受 industry_cap；没有 industry 列 ⇒ SpecInvalid ───────
def test_f3_unknown_industry_is_not_capped():
    dates = [_D0, _D1, _D2]
    syms = ["000001", "000002", "000003", "000004"]
    panel = pd.DataFrame([
        {"date": d, "symbol": s, "open": 10.0, "high": 10.0, "low": 10.0,
         "close": 10.0, "pre_close": 10.0, "is_st": 0, "industry": "未知"}
        for d in dates for s in syms])
    values = {s: 4.0 - i for i, s in enumerate(syms)}
    scores = _score_matrix(dates, syms, values)
    spec = _spec(portfolio={"top_k": 4, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 1.0,
                            "industry_cap": 0.4})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    h_d1 = out["holdings"][out["holdings"]["date"] == pd.Timestamp(_D1)]
    assert len(h_d1) == 4
    assert float(h_d1["weight"].sum()) > 0.95, (
        "unknown 不受 industry_cap 约束：cap=0.4 时 total exposure 仍应≈满仓")


def test_f3_industry_cap_without_industry_column_is_spec_invalid():
    panel = pd.DataFrame([
        {"date": d, "symbol": "600000", "open": 10.0, "high": 10.0,
         "low": 10.0, "close": 10.0, "pre_close": 10.0, "is_st": 0}
        for d in [_D0, _D1]])
    spec = _spec(portfolio={"top_k": 1, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 1.0,
                            "industry_cap": 0.4})
    with pytest.raises(SpecInvalid):
        run_spec(panel, spec, initial_capital=100_000.0)


# ── F4：regime MA 先在原始指数序列上算，再 reindex ──────────────────────────
def _bdays(start: str, n: int) -> list[str]:
    return [d.strftime("%Y-%m-%d") for d in pd.bdate_range(start, periods=n)]


def _index_db(tmp_path, dates: list[str], start: float = 3000.0,
              step: float = 5.0):
    db = tmp_path / "market.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE index_daily (code TEXT, date TEXT, close REAL)")
    con.executemany(
        "INSERT INTO index_daily (code, date, close) VALUES ('000300', ?, ?)",
        [(d, start + i * step) for i, d in enumerate(dates)])
    con.commit()
    con.close()
    return db


def test_f4_regime_above_ma_allows_investment(tmp_path, monkeypatch):
    all_dates = _bdays("2023-10-02", 80)
    panel_dates = all_dates[60:65]
    db = _index_db(tmp_path, all_dates)
    monkeypatch.setenv("FINAGENT_MARKET_DB", str(db))

    panel = _simple_panel(panel_dates, ["600000"], price=10.0)
    scores = pd.DataFrame({"600000": [1.0]},
                          index=[pd.Timestamp(panel_dates[0])])
    spec = _spec(regime={"index": "000300", "ma": 20,
                         "when": "above", "action": "invest"})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    h_d1 = out["holdings"][
        out["holdings"]["date"] == pd.Timestamp(panel_dates[1])]
    assert len(h_d1) == 1 and int(h_d1["qty"].iloc[0]) > 0, (
        "指数在 MA 上 ⇒ regime 应放行买入")


def test_f4_regime_flags_independent_of_panel_window_start(tmp_path, monkeypatch):
    all_dates = _bdays("2023-10-02", 80)
    db = _index_db(tmp_path, all_dates)
    monkeypatch.setenv("FINAGENT_MARKET_DB", str(db))
    cfg = {"index": "000300", "ma": 20, "when": "above", "action": "invest"}

    wide = pd.DatetimeIndex(all_dates[60:75])
    late = pd.DatetimeIndex(all_dates[70:80])
    f_wide = _regime_flags(cfg, wide)
    f_late = _regime_flags(cfg, late)
    assert all(f_wide.values()) and all(f_late.values()), (
        "原始指数序列已预热 ⇒ 面板窗口起点不应把前 19 天读成 NaN→空仓")
    for d in late[:5]:
        assert f_wide[d] == f_late[d]


# ── F5：next_open 用**上一交易日收盘权益**定单量 ────────────────────────────
def test_f5_next_open_sizes_from_previous_close_equity():
    dates = _DATES[:5]
    rows = []
    prev = {"600000": 10.0, "000001": 10.0}
    for d in dates:
        for sym in ("600000", "000001"):
            # 600000 在 d3 收盘从 10 跳到 20；000001 恒 10
            cl = 20.0 if (sym == "600000" and d in (dates[3], dates[4])) else 10.0
            rows.append({"date": d, "symbol": sym, "open": 10.0,
                         "high": max(10.0, cl), "low": 10.0, "close": cl,
                         "pre_close": prev[sym], "is_st": 0,
                         "industry": "bank"})
            prev[sym] = cl
    panel = pd.DataFrame(rows)
    scores = pd.DataFrame({"600000": [1.0] * len(dates),
                           "000001": [1.0] * len(dates)},
                          index=[pd.Timestamp(d) for d in dates])
    # max_weight=0.3 ⇒ 两只各 0.3、留 40% 现金（这样 bug 版本真的**买得动**）
    spec = _spec(
        portfolio={"top_k": 2, "weighting": "equal", "rebalance_days": 2,
                   "max_weight": 0.3, "industry_cap": 1.0},
        execution={"signal_lag_days": 1, "fill": "next_open", "lot": 100})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)

    # d1 两个各建仓 2900 股（0.3 × 100,000 / 10.02）。d3 时 600000 的**执行日收盘**
    # 已是 20；若定单量用它 ⇒ 两只各多买 900 股（trades 变 4）。
    # 用上一交易日收盘权益 ⇒ 目标仍是 2900，trades 保持 2。
    assert len(out["trades"]) == 2, (
        "next_open 的定单量用了执行日收盘权益（前视）")
    h_d4 = out["holdings"][out["holdings"]["date"] == pd.Timestamp(dates[4])]
    assert dict(zip(h_d4["symbol"], h_d4["qty"])) == {
        "600000": 2900, "000001": 2900}
    assert out["meta"]["blocked"]["insufficient_cash"] == 0


def test_f5_next_open_cash_floor_uses_previous_close_equity():
    """cash_floor 的权益基期：next_open 时也必须用上一交易日收盘权益。"""
    dates = _DATES[:5]
    rows = []
    prev = 10.0
    for d in dates:
        op = 20.0 if d == dates[4] else 10.0
        cl = {dates[0]: 10.0, dates[1]: 10.0, dates[2]: 11.0,
              dates[3]: 20.0, dates[4]: 20.0}[d]
        rows.append({"date": d, "symbol": "600000", "open": op,
                     "high": max(op, cl), "low": min(op, cl), "close": cl,
                     "pre_close": prev, "is_st": 0, "industry": "bank"})
        prev = cl
    panel = pd.DataFrame(rows)
    scores = pd.DataFrame({"600000": [1.0] * len(dates)},
                          index=[pd.Timestamp(d) for d in dates])
    spec = _spec(
        portfolio={"top_k": 1, "weighting": "equal", "rebalance_days": 2,
                   "max_weight": 0.8, "industry_cap": 1.0},
        risk={"stop_loss_pct": None, "trailing_pct": None,
              "time_stop_days": None, "cash_floor": 0.1},
        execution={"signal_lag_days": 1, "fill": "next_open", "lot": 100})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)

    # d1 建仓 7900；d3 信号日收盘 11、执行日收盘 20。
    # 定单量用昨收权益 ⇒ 目标 8600、买入 700（现金 20,836，floor_room≈10,063 ⇒ 1000 股额度）。
    # 若 cash_floor 误用执行日收盘权益 ⇒ floor_room≈2,953 ⇒ 只能买 200（终值 8100）。
    h_d4 = out["holdings"][out["holdings"]["date"] == pd.Timestamp(dates[4])]
    assert int(h_d4["qty"].sum()) == 8600, (
        "cash_floor 的权益基期不是上一交易日收盘（执行日收盘把预算压低）")
    assert out["meta"]["blocked"]["cash_floor"] == 0


# ── F6：目标金额不足一手 ⇒ blocked["target_below_lot"] ─────────────────────
def test_f6_target_below_lot_is_counted():
    panel = _simple_panel([_D0, _D1], ["600000"], price=10.0)
    scores = pd.DataFrame({"600000": [1.0]}, index=[pd.Timestamp(_D0)])
    spec = _spec(portfolio={"top_k": 1, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 1.0,
                            "industry_cap": 1.0})
    out = run_spec(panel, spec, score_override=scores, initial_capital=500.0)
    assert out["meta"]["blocked"]["target_below_lot"] == 1
    assert len(out["trades"]) == 0


# ── F7：卖出的钱供当日买入 / lag>1 / trailing ───────────────────────────────
def test_sell_funds_buy_in_the_same_rebalance():
    dates = _DATES[:4]
    syms = ["000001", "000002"]
    panel = _simple_panel(dates, syms)
    scores = pd.DataFrame(
        {"000001": [1.0, 1.0, 0.0, 0.0], "000002": [0.0, 0.0, 1.0, 1.0]},
        index=[pd.Timestamp(d) for d in dates])
    spec = _spec(portfolio={"top_k": 1, "weighting": "equal",
                            "rebalance_days": 2, "max_weight": 1.0,
                            "industry_cap": 1.0})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    h_d3 = out["holdings"][out["holdings"]["date"] == pd.Timestamp(dates[3])]
    assert set(h_d3["symbol"]) == {"000002"}, "先卖后买：B 只能由 A 的卖出款买入"
    assert int(h_d3["qty"].iloc[0]) > 0


def test_signal_lag_two_executes_two_trading_days_later():
    dates = _DATES[:4]
    panel = _simple_panel(dates, ["600000"])
    scores = pd.DataFrame({"600000": [1.0]}, index=[pd.Timestamp(dates[0])])
    spec = _spec(portfolio={"top_k": 1, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 1.0,
                            "industry_cap": 1.0},
                 execution={"signal_lag_days": 2, "fill": "next_close",
                            "lot": 100})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    assert len(out["trades"]) == 1
    assert pd.Timestamp(out["trades"]["date"].iloc[0]) == pd.Timestamp(dates[2])
    assert out["holdings"][
        out["holdings"]["date"] == pd.Timestamp(dates[1])].empty


def test_trailing_stop_exits_after_drawdown_from_high_water():
    dates = _DATES[:6]
    closes = [10.0, 10.0, 11.0, 12.0, 10.7, 10.7]
    panel = _panel_from_closes(
        {"600000": dict(zip(dates, closes))})
    scores = pd.DataFrame({"600000": [1.0]}, index=[pd.Timestamp(dates[0])])
    spec = _spec(portfolio={"top_k": 1, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 1.0,
                            "industry_cap": 1.0},
                 risk={"stop_loss_pct": None, "trailing_pct": 0.1,
                       "time_stop_days": None, "cash_floor": 0.0})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    sells = out["trades"][out["trades"]["direction"] == "SELL"]
    assert len(sells) == 1
    # d3 高点 12.00；d4 收盘 10.70 = -10.83% <= -10% ⇒ d5 成交（10.70 减滑点）
    assert pd.Timestamp(sells["date"].iloc[0]) == pd.Timestamp(dates[5])
    assert float(sells["price"].iloc[0]) == 10.68


# ── 4. 整手：10,800 / 10.02 ⇒ 10.78 手 ⇒ **floor=1000**（ceil=1100，且买得起）──
def _lot_case_out():
    """10,800 元目标、10 元股价：floor 1000 / ceil 1100，两者都在 12,000 现金内。"""
    panel = _simple_panel([_D0, _D1], ["600000"], price=10.0)
    scores = pd.DataFrame({"600000": [1.0]}, index=[pd.Timestamp(_D0)])
    spec = _spec(portfolio={"top_k": 1, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 0.9,
                            "industry_cap": 1.0})
    return run_spec(panel, spec, score_override=scores,
                    initial_capital=12_000.0)


def test_target_10800_floor_is_1000_not_ceil_1100():
    # 单位判据：10,060 / 10 ⇒ 1006 股；floor 1000，ceil 1100
    assert _qty_for_notional(10_060, 10.0, 100) == 1000
    out = _lot_case_out()
    h_d1 = out["holdings"][out["holdings"]["date"] == pd.Timestamp(_D1)]
    assert list(h_d1["symbol"]) == ["600000"]
    qty = int(h_d1["qty"].iloc[0])
    assert qty == 1000, f"10,800 元目标应按整手 floor 到 1000 股，得到 {qty}"


def test_ceil_mutant_is_detected_by_the_lot_case(monkeypatch):
    """已知坏样本：把 `_qty_for_notional` 换成 ceil ⇒ 同一场景必须变成 1100。"""
    import math

    import src.research.strategy_engine as se

    def ceil_qty(notional, price, lot):
        if notional <= 0 or price <= 0 or lot <= 0:
            return 0
        return int(math.ceil(notional / (price * lot) - 1e-9)) * lot

    monkeypatch.setattr(se, "_qty_for_notional", ceil_qty)
    out = _lot_case_out()
    h_d1 = out["holdings"][out["holdings"]["date"] == pd.Timestamp(_D1)]
    qty = int(h_d1["qty"].iloc[0])
    assert qty == 1100, (
        "ceil 突变必须被整手用例看见：floor 断言 1000；若仍读到 1000，"
        f"说明判据已被 _fit_to_cash 压回、不咬（得到 {qty}）")


# ── 5. score_override：top_k / 等权 / 上限完全可预测 ───────────────────────
def _score_matrix(dates, syms, values):
    return pd.DataFrame({s: [values[s]] * len(dates) for s in syms},
                        index=[pd.Timestamp(d) for d in dates])


def test_score_override_topk_equal_weight_and_max_weight():
    dates = [_D0, _D1, _D2]
    syms = ["000001", "000002", "000003", "000004"]
    values = {"000001": 4.0, "000002": 3.0, "000003": 2.0, "000004": 1.0}
    panel = _simple_panel(dates, syms)
    scores = _score_matrix(dates, syms, values)

    spec = _spec(portfolio={"top_k": 2, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 0.6,
                            "industry_cap": 1.0})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    h = out["holdings"]
    h_d1 = h[h["date"] == pd.Timestamp(_D1)].set_index("symbol")
    assert set(h_d1.index) == {"000001", "000002"}, "top_k 必须取分数最高的两只"
    assert int(h_d1.loc["000001", "qty"]) == int(h_d1.loc["000002", "qty"]) == 4900

    # 单票上限 0.4 ⇒ 每只被截到 0.4（回填无对象 ⇒ 余额留现金）
    spec_cap = _spec(portfolio={"top_k": 2, "weighting": "equal",
                                "rebalance_days": 5, "max_weight": 0.4,
                                "industry_cap": 1.0})
    out_cap = run_spec(panel, spec_cap, score_override=scores,
                       initial_capital=100_000.0)
    hd = out_cap["holdings"]
    hd_d1 = hd[hd["date"] == pd.Timestamp(_D1)]
    assert set(hd_d1["symbol"]) == {"000001", "000002"}
    assert (hd_d1["weight"] <= 0.4 + 1e-9).all()
    assert int(hd_d1["qty"].iloc[0]) == int(hd_d1["qty"].iloc[1]) == 3900


def test_score_override_industry_cap_scales_group():
    dates = [_D0, _D1, _D2]
    syms = ["000001", "000002", "000003", "000004"]
    values = {"000001": 4.0, "000002": 3.0, "000003": 2.0, "000004": 1.0}
    industry = {s: "bank" for s in syms}
    panel = _simple_panel(dates, syms, industry=industry)
    scores = _score_matrix(dates, syms, values)

    spec = _spec(portfolio={"top_k": 2, "weighting": "equal",
                            "rebalance_days": 5, "max_weight": 1.0,
                            "industry_cap": 0.6})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    h = out["holdings"]
    h_d1 = h[h["date"] == pd.Timestamp(_D1)]
    assert set(h_d1["symbol"]) == {"000001", "000002"}
    assert float(h_d1["weight"].sum()) <= 0.6 + 1e-9, "同行业合计权重不得超过 industry_cap"


# ── 权重口径：score / vol_inv ───────────────────────────────────────────────
def test_target_weights_score_and_vol_inv():
    frame = pd.DataFrame(
        {"close": [10.0, 10.0], "is_st": [0, 0], "industry": ["a", "b"]},
        index=["000001", "000002"])
    scores = pd.Series({"000001": 4.0, "000002": 1.0})

    spec_score = _spec(portfolio={"top_k": 2, "weighting": "score",
                                  "rebalance_days": 5, "max_weight": 1.0,
                                  "industry_cap": 1.0})
    w = _targets(scores, frame, spec_score, None)
    assert w["000001"] == pytest.approx(0.8)
    assert w["000002"] == pytest.approx(0.2)

    spec_vol = _spec(portfolio={"top_k": 2, "weighting": "vol_inv",
                                "rebalance_days": 5, "max_weight": 1.0,
                                "industry_cap": 1.0})
    vol = pd.Series({"000001": 0.01, "000002": 0.02})
    w2 = _targets(scores, frame, spec_vol, vol)
    assert w2["000001"] == pytest.approx(2.0 / 3.0)
    assert w2["000002"] == pytest.approx(1.0 / 3.0)


# ── 风控：止损 / 时间止损按收盘判定、lag 后成交 ─────────────────────────────
def test_stop_loss_exits_on_a_later_execution_day():
    dates = _DATES[:5]
    panel = _panel_from_closes({
        "600000": {dates[0]: 10.0, dates[1]: 10.0, dates[2]: 9.0,
                   dates[3]: 8.0, dates[4]: 8.0},
    })
    scores = pd.DataFrame({"600000": [1.0]}, index=[pd.Timestamp(dates[0])])
    spec = _spec(
        portfolio={"top_k": 1, "weighting": "equal", "rebalance_days": 5,
                   "max_weight": 1.0, "industry_cap": 1.0},
        risk={"stop_loss_pct": 0.15, "trailing_pct": None,
              "time_stop_days": None, "cash_floor": 0.0})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    sells = out["trades"][out["trades"]["direction"] == "SELL"]
    assert len(sells) == 1
    # d3 收盘 -20% 触发 ⇒ d4 成交（不是触发当天）
    assert pd.Timestamp(sells["date"].iloc[0]) == pd.Timestamp(dates[4])
    assert float(sells["price"].iloc[0]) == 7.98  # 8.00 减 0.2% 滑点

    # d2（-10.2%）不得触发 15% 止损 ⇒ d3 收盘前持仓不变（d3 收盘才跌破 15%）
    h = out["holdings"]
    qty_d1 = int(h[h["date"] == pd.Timestamp(dates[1])]["qty"].sum())
    qty_d3 = int(h[h["date"] == pd.Timestamp(dates[3])]["qty"].sum())
    assert qty_d1 > 0 and qty_d3 == qty_d1


def test_time_stop_counts_held_trading_days():
    dates = _DATES[:4]
    panel = _simple_panel(dates, ["600000"], price=10.0)
    scores = pd.DataFrame({"600000": [1.0]}, index=[pd.Timestamp(dates[0])])
    spec = _spec(
        portfolio={"top_k": 1, "weighting": "equal", "rebalance_days": 5,
                   "max_weight": 1.0, "industry_cap": 1.0},
        risk={"stop_loss_pct": None, "trailing_pct": None,
              "time_stop_days": 1, "cash_floor": 0.0})
    out = run_spec(panel, spec, score_override=scores, initial_capital=100_000.0)
    sells = out["trades"][out["trades"]["direction"] == "SELL"]
    assert len(sells) == 1
    # d1 买入 ⇒ d2 收盘「已持有 1 个交易日」触发 ⇒ d3 成交
    assert pd.Timestamp(sells["date"].iloc[0]) == pd.Timestamp(dates[3])


# ── compute_scores：认 symbol 键 + 横截面 z 逐日归一 ────────────────────────
def test_compute_scores_uses_symbol_key_and_normalizes_cross_section():
    dates = [_D0, _D1, _D2]
    closes = {"000001": [10.0, 11.0, 12.0],
              "000002": [10.0, 10.0, 11.0],
              "000003": [10.0, 9.0, 9.0]}
    rows = []
    for sym, vals in closes.items():
        for d, px in zip(dates, vals):
            rows.append({"date": d, "symbol": sym, "close": px})
    panel = pd.DataFrame(rows)

    spec = _spec(score={"terms": [
        {"factor": "ret", "params": {"days": 1}, "weight": 1.0,
         "transform": "z"}], "winsor": [0.0, 1.0], "nan_policy": "drop"})
    mat = compute_scores(panel, spec)

    assert isinstance(mat.index, pd.DatetimeIndex)
    assert set(mat.columns) == {"000001", "000002", "000003"}
    assert mat.loc[pd.Timestamp(_D0)].isna().all(), "首日没有 1 日收益 ⇒ 全 NaN（drop）"
    row = mat.loc[pd.Timestamp(_D1)]
    assert row.notna().all()
    assert abs(float(row.mean())) < 1e-12
    assert abs(float(row.std(ddof=1)) - 1.0) < 1e-12
    assert row["000001"] > row["000002"] > row["000003"]

    # rank transform：只保留次序信息（0 中心）
    spec_rank = _spec(score={"terms": [
        {"factor": "ret", "params": {"days": 1}, "weight": 1.0,
         "transform": "rank"}], "winsor": [0.0, 1.0], "nan_policy": "drop"})
    mat_rank = compute_scores(panel, spec_rank)
    r = mat_rank.loc[pd.Timestamp(_D1)]
    assert r["000001"] > r["000002"] > r["000003"]
    assert abs(float(r.mean())) < 1e-12


# ── score_matrix_from_terms：与重构前的 compute_scores 逐位相等 ─────────────
def _old_compute_scores(df: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """**冻结**的重构前实现（⛔ 不得跟着 strategy_engine 改）。

    回归判据就是拿它和新 helper / 新 compute_scores 做 ``check_exact=True`` 比对：
    一旦两条通路有任何一处漂移（列序、winsor 分位、排序、dtype），这里会红。
    """
    spec = validate_spec(spec)
    work = df.copy()
    work["date"] = pd.to_datetime(work["date"]).astype("datetime64[ns]")
    work["symbol"] = work["symbol"].astype(str)
    work = work.rename(columns={"symbol": "code"})
    work = work.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)

    base = pd.DataFrame({
        "date": work["date"].to_numpy(),
        "symbol": work["code"].to_numpy(),
    })
    comp = pd.Series(np.zeros(len(work), dtype="float64"))
    has_term = False
    for t in spec["score"]["terms"]:
        raw = fl.compute_factor(work, t["factor"], t["params"])
        vals = pd.to_numeric(pd.Series(np.asarray(raw)), errors="coerce")
        vals.index = work.index
        g = pd.DataFrame({"date": base["date"], "v": vals}).groupby(
            "date", sort=False)["v"]
        if t["transform"] == "z":
            mean = g.transform("mean")
            sd = g.transform("std").replace(0.0, np.nan)
            tv = (vals - mean) / sd
        else:
            ranked = g.rank(pct=True)
            tv = ranked - ranked.groupby(base["date"], sort=False).transform("mean")
        term_score = float(t["weight"]) * tv
        comp = term_score if not has_term else comp + term_score
        has_term = True

    out = base.copy()
    out["score"] = comp.to_numpy()
    lo, hi = spec["score"]["winsor"]
    if lo > 0.0 or hi < 1.0:
        gs = out.groupby("date", sort=False)["score"]
        lo_v = gs.transform(lambda s: s.quantile(lo))
        hi_v = gs.transform(lambda s: s.quantile(hi))
        out["score"] = out["score"].clip(lower=lo_v, upper=hi_v)
    mat = out.pivot(index="date", columns="symbol", values="score")
    mat = mat.sort_index()
    mat.columns = mat.columns.astype(str)
    mat.columns.name = "symbol"
    mat.index.name = "date"
    return mat


def test_score_matrix_from_terms_is_bitwise_identical_to_old_compute_scores():
    loses = {}
    for i, sym in enumerate(("600000", "000001", "300750", "688001", "000002")):
        # 横截面差异 + 时间序列差异 ⇒ z / rank / winsor 三条分支都会真的动
        loses[sym] = {d: 10.0 + i * 0.7 + j * (0.3 + 0.05 * i)
                      for j, d in enumerate(_DATES)}
    panel = _panel_from_closes(loses)

    spec = _spec(score={
        "terms": [
            {"factor": "ret", "params": {"days": 1}, "weight": 1.0,
             "transform": "z"},
            {"factor": "ret", "params": {"days": 2}, "weight": -0.5,
             "transform": "rank"},
        ],
        "winsor": [0.05, 0.95], "nan_policy": "drop"})

    old = _old_compute_scores(panel, spec)
    new = compute_scores(panel, spec)
    norm = validate_spec(spec)
    helper = score_matrix_from_terms(
        panel, norm["score"]["terms"], winsor=tuple(norm["score"]["winsor"]))

    pd.testing.assert_frame_equal(new, old, check_exact=True)
    pd.testing.assert_frame_equal(helper, old, check_exact=True)
    # 反向咬合：改动一个权重 ⇒ 必须不相等（证明上面的相等不是恒真）
    tampered = validate_spec(_spec(score={
        "terms": [
            {"factor": "ret", "params": {"days": 1}, "weight": 1.0,
             "transform": "z"},
            {"factor": "ret", "params": {"days": 2}, "weight": -0.4,
             "transform": "rank"},
        ],
        "winsor": [0.05, 0.95], "nan_policy": "drop"}))
    tampered_mat = score_matrix_from_terms(
        panel, tampered["score"]["terms"],
        winsor=tuple(tampered["score"]["winsor"]))
    assert not tampered_mat.equals(old), "权重改动必须改变矩阵（否则比对是恒真的）"


# ── regime：读不到 000300 ⇒ SpecInvalid ─────────────────────────────────────
def test_regime_without_index_data_is_spec_invalid(tmp_path, monkeypatch):
    db = tmp_path / "market.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE index_daily (code TEXT, date TEXT, close REAL)")
    con.commit()
    con.close()
    monkeypatch.setenv("FINAGENT_MARKET_DB", str(db))

    panel = _simple_panel([_D0, _D1], ["600000"])
    spec = _spec(regime={"index": "000300", "ma": 20,
                         "when": "above", "action": "invest"})
    with pytest.raises(SpecInvalid):
        run_spec(panel, spec, initial_capital=100_000.0)


# ── 回归：重复 (date,symbol) raise；bool 列按 0/1 处理 ─────────────────────
def test_duplicate_date_symbol_keys_are_rejected():
    panel = _simple_panel([_D0, _D1], ["600000"])
    dup = pd.concat([panel, panel.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="重复"):
        run_spec(dup, _spec(), initial_capital=100_000.0)
    with pytest.raises(ValueError, match="重复"):
        compute_scores(dup, _spec(score={
            "terms": [{"factor": "ret", "params": {"days": 1},
                       "weight": 1.0, "transform": "z"}],
            "winsor": [0.0, 1.0], "nan_policy": "drop"}))


def test_bool_is_st_column_is_honored():
    panel = pd.DataFrame([
        {"date": _D0, "symbol": "600000", "open": 10.0, "high": 10.0,
         "low": 10.0, "close": 10.0, "pre_close": 10.0, "is_st": False,
         "industry": "bank"},
        {"date": _D1, "symbol": "600000", "open": 10.0, "high": 10.0,
         "low": 10.0, "close": 10.0, "pre_close": 10.0, "is_st": True,
         "industry": "bank"},
    ])
    assert _finite(True) and _finite(False) and _finite(np.bool_(True))
    out = run_spec(panel, _spec(),
                   order_script=[(_D1, "600000", "BUY", 1000)],
                   initial_capital=100_000.0)
    assert out["meta"]["blocked"]["st_buy"] == 1
    assert len(out["trades"]) == 0


# ── 信号日目标（仿真盘 F1b）────────────────────────────────────────────────
def _top1_spec():
    return _spec(portfolio={
        "top_k": 1, "weighting": "equal", "rebalance_days": 5,
        "max_weight": 1.0, "industry_cap": 1.0})


def test_targets_for_signal_picks_the_top_name_without_future_rows():
    panel = _golden_panel()
    spec = validate_spec(_top1_spec())
    out = targets_for_signal(panel, spec, _D5)
    assert out["signal_date"] == _D5
    assert out["regime"] is True
    # 5 日动量：600519 +10% 最强；等权 top1 ⇒ 100%
    assert out["weights"] == {"600519": pytest.approx(1.0)}


def test_targets_for_signal_matches_the_engine_targets():
    import pandas as pd
    panel = _golden_panel()
    spec = validate_spec(_top1_spec())
    from src.research.strategy_engine import _prepare
    dates, frames, work = _prepare(panel)
    scores = compute_scores(work, spec)
    sig = pd.Timestamp(_D5)
    expected = _targets(scores.loc[sig], frames[sig], spec, None)
    assert targets_for_signal(panel, spec, _D5)["weights"] == expected


def test_targets_for_signal_rejects_a_later_row():
    panel = _golden_panel()
    spec = validate_spec(_top1_spec())
    with pytest.raises(SpecInvalid, match="之后的行"):
        targets_for_signal(panel, spec, _D4)


def test_targets_for_signal_regime_cash_returns_no_weights(monkeypatch):
    panel = _golden_panel()
    spec = validate_spec({
        **_top1_spec(),
        "regime": {"index": "000300", "ma": 20, "when": "above",
                   "action": "invest"}})
    import pandas as pd
    monkeypatch.setattr(
        "src.research.strategy_engine._regime_flags",
        lambda cfg, dates: {d: False for d in dates})
    out = targets_for_signal(panel, spec, _D5)
    assert out["regime"] is False and out["weights"] == {}
