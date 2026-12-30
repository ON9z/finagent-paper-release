# -*- coding: utf-8 -*-
"""列裁剪 / 日采样 / data-contract 不变性回归锁（研究翼 R0b · Fix round 2 · F4）。

⚠ 本文件**提交**，但依赖工作区的列裁剪补丁（`FactorBacktester(columns=...)`）。
  clean HEAD 上没有该参数 ⇒ 模块级 `pytest.skip`（⛔ 不假红）；打了补丁的树上真跑：
  - 合成库只建 `stock_daily_qfq` + `stock_daily`：`columns={"close"}` 必须跑通，
    `columns=None` 必须因缺表而炸 ⇒ 证明「不请求的家族完全不读表」；
  - 一个**全家族空表**的合成库上，`columns=None` vs 裁剪列的
    `verdict`/`excess_t`/`ic_mean`/`n_dates` **逐字段相等**（F2：close_nom 在核心集里，
    U1 的 ref 与 U3 不再静默变弱）；
  - 一个组合假设全程 `_data()` 只构建 **1** 次（F3）。
"""
from __future__ import annotations

import inspect
import sqlite3
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from src.agent.factor_backtester import FactorBacktester

if "columns" not in inspect.signature(FactorBacktester.__init__).parameters:
    pytest.skip("requires working-tree column-pruning patch", allow_module_level=True)

from src.agent.factor_backtester import (  # noqa: E402
    FAMILY_OUTPUTS,
    PRICE_CORE_COLUMNS,
    _load_qfq,
)

# ── 最小库：只有 qfq + stock_daily（close_nom 现在是核心列）──────────────────
_QFQ_NUM = ("open", "high", "low", "close", "pre_close", "change_pct", "turnover",
            "volume", "amount", "total_mv", "circ_mv", "pe_ttm", "pb")


def _make_min_db(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE stock_daily_qfq ("
        "code TEXT, date TEXT, " + ", ".join(f"{c} REAL" for c in _QFQ_NUM) + ")")
    con.execute("CREATE TABLE stock_daily (code TEXT, date TEXT, close REAL)")
    d0 = date(2024, 1, 1)
    qrows, nrows = [], []
    for i in range(6):
        d = (d0 + timedelta(days=i)).isoformat()
        for code in ("000001", "600000"):
            qrows.append((code, d, 10.0, 11.0, 9.0, 10.0 + i, 10.0, 1.0, 2.0,
                          1000.0, 1e6, 1e5, 1e5, 20.0, 2.0))
            nrows.append((code, d, 10.0 + i))
    con.executemany(
        "INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", qrows)
    con.executemany("INSERT INTO stock_daily VALUES (?,?,?)", nrows)
    con.commit()
    return con


def test_core_columns_are_a_subset_of_the_price_family():
    assert set(PRICE_CORE_COLUMNS) <= set(FAMILY_OUTPUTS["price"]) | {"close_nom"}
    assert "close_nom" in PRICE_CORE_COLUMNS


def test_unrequested_families_are_never_read(tmp_path):
    """最小库只有 qfq+stock_daily ⇒ columns={"close"} 跑通；columns=None 必须炸。"""
    con = _make_min_db(str(tmp_path / "m.db"))
    try:
        df = _load_qfq(con, columns={"close"})
    finally:
        con.close()
    assert set(PRICE_CORE_COLUMNS) <= set(df.columns)
    for absent in ("ps_ttm", "pb_bs", "insider_net", "main_net", "roe_avg",
                   "analyst_score", "holder_change"):
        assert absent not in df.columns, f"{absent} 未请求却进了面板（守卫漏了）"

    con = _make_min_db(str(tmp_path / "m2.db"))
    try:
        with pytest.raises(pd.errors.DatabaseError):
            _load_qfq(con, columns=None)  # 全部家族 ⇒ 去读合成库里不存在的表
    finally:
        con.close()


def test_sample_every_keeps_one_in_n_trading_days(tmp_path):
    con = _make_min_db(str(tmp_path / "s.db"))
    try:
        full = _load_qfq(con, columns={"close"})
        sampled = _load_qfq(con, columns={"close"}, sample_every=2)
    finally:
        con.close()
    assert sorted(sampled["date"].unique()) == sorted(full["date"].unique())[::2]


def test_sample_every_rejects_zero():
    con = sqlite3.connect(":memory:")
    try:
        with pytest.raises(ValueError):
            _load_qfq(con, columns={"close"}, sample_every=0)
    finally:
        con.close()


# ── 全家族合成库（≥30 股/日；所有 join 家族建空表）────────────────────────────
_CODES = [f"{i:06d}" for i in range(1, 41)]          # 40 只（≥30）
_NDATES = 160
_D0 = date(2020, 1, 1)


def _make_full_db(path: str) -> None:
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, " +
                ", ".join(f"{c} REAL" for c in _QFQ_NUM) + ")")
    con.execute("CREATE TABLE stock_daily (code TEXT, date TEXT, close REAL)")
    con.execute("CREATE TABLE stocks (code TEXT, name TEXT, industry_sw_l1 TEXT, "
                "list_date TEXT, delist_date TEXT)")
    con.execute("CREATE TABLE valuation_baostock_hist (symbol TEXT, date TEXT, "
                "ps_ttm REAL, pcf_ncf REAL, pb REAL)")
    con.execute("CREATE TABLE dragon_tiger_seat (date TEXT, code TEXT, seat_type TEXT, net REAL)")
    con.execute("CREATE TABLE block_trades (date TEXT, code TEXT, deal_price REAL, "
                "premium_ratio REAL, deal_amt REAL, buyer_name TEXT, seller_name TEXT)")
    con.execute("CREATE TABLE money_flow_daily (symbol TEXT, date TEXT, main_net REAL, "
                "super_large REAL, large REAL)")
    con.execute("CREATE TABLE ths_income_statements (ticker TEXT, period_end_ms INTEGER, "
                "operating_profit REAL)")
    con.execute("CREATE TABLE ths_balance_sheets (ticker TEXT, period_end_ms INTEGER, "
                "holder_equity_total REAL, total_debt REAL, cash REAL)")
    con.execute(
        "CREATE TABLE fundamental_indicators (code TEXT, report_date TEXT, pub_date TEXT, "
        "roe_avg REAL, roe_weighted REAL, roa REAL, net_margin REAL, operating_margin REAL, "
        "revenue_growth REAL, profit_growth REAL, equity_growth REAL, asset_growth REAL, "
        "debt_to_asset REAL, current_ratio REAL, quick_ratio REAL, eps_diluted REAL, "
        "bvps REAL, ocfps REAL, deducted_net_profit REAL, total_assets REAL, cfo_to_assets REAL)")
    con.execute("CREATE TABLE finance_pit (code TEXT, statDate TEXT, as_of TEXT, "
                "pubDate TEXT, payload_json TEXT, table_name TEXT)")
    con.execute("CREATE TABLE analyst_rating (code TEXT, report_date TEXT, rating_score REAL, "
                "max_price REAL, min_price REAL, rating_change TEXT)")
    con.execute("CREATE TABLE holder_number (code TEXT, ann_date TEXT, end_date TEXT, "
                "holder_num REAL)")

    dates = [( _D0 + timedelta(days=i)).isoformat() for i in range(_NDATES)]
    qrows, nrows, srows = [], [], []
    for k, code in enumerate(_CODES):
        price = 10.0 + k * 0.1
        for i, d in enumerate(dates):
            prev = price
            r = 0.002 * np.sin((i + k) / 7.0) + 0.0005 * k
            price = prev * (1.0 + r)
            # turnover 必须**横截面有差异**：常量 turnover 会让 turnover_avg 的
            # 当日 z-score 的 sd=0 → 组合全 NaN（本测试第一版就踩了这个）。
            qrows.append((code, d, prev, price + 0.1, prev - 0.1, price, prev,
                          r * 100.0, 1.0 + 0.05 * k + 0.01 * (i % 5),
                          1e6, 1e7, 1e5, 1e5, 20.0, 2.0))
            nrows.append((code, d, price))
        srows.append((code, f"股票{k}", "行业A" if k % 2 == 0 else "行业B",
                      "2010-01-01", ""))
    con.executemany("INSERT INTO stock_daily_qfq VALUES (" +
                    ",".join("?" * (2 + len(_QFQ_NUM))) + ")", qrows)
    con.executemany("INSERT INTO stock_daily VALUES (?,?,?)", nrows)
    con.executemany("INSERT INTO stocks VALUES (?,?,?,?,?)", srows)
    con.commit()
    con.close()


@pytest.fixture()
def full_db(tmp_path, monkeypatch):
    # 不写真实盘的 trial 计数器
    monkeypatch.setattr("src.agent.factor_backtester._TRIAL_COUNT_PATH",
                        str(tmp_path / "trial_count.json"))
    db = str(tmp_path / "full.db")
    _make_full_db(db)
    return db


def test_full_vs_pruned_backtest_fields_identical(full_db):
    """F4 核心：全家族空表合成库上，两臂逐字段相等。"""
    full = FactorBacktester(db_path=full_db, columns=None)
    pruned = FactorBacktester(db_path=full_db, columns={"close"})
    rf = full.backtest("ret", {"days": 5}, direction="high", selection=0.20, horizon=5)
    rp = pruned.backtest("ret", {"days": 5}, direction="high", selection=0.20, horizon=5)
    assert "error" not in rf and "error" not in rp, (rf.get("error"), rp.get("error"))
    assert rf["verdict"] == rp["verdict"]
    assert rf["test"]["excess_t"] == rp["test"]["excess_t"]
    assert rf["test"]["ic_mean"] == rp["test"]["ic_mean"]
    assert rf["test"]["n_dates"] == rp["test"]["n_dates"]


def test_composite_builds_panel_only_once(full_db):
    """F3：组合 + vs_best_single 全程只建一次面板。"""
    bt = FactorBacktester(db_path=full_db, columns={"close", "turnover"})
    res = bt.backtest_composite(
        [{"factor": "ret", "params": {"days": 5}},
         {"factor": "turnover_avg", "params": {"days": 5}}],
        [1, 1], direction="high", selection=0.20, horizon=5)
    assert "error" not in res, res.get("error")
    assert bt._data_builds == 1, f"_data() built {bt._data_builds} times (expected 1)"
