# -*- coding: utf-8 -*-
"""`_load_qfq` 基表查询改分块读后的**等价性与 dtype 钉死**（准则 10：守卫要能自证会红）。

## 守什么
`src/agent/factor_backtester.py:_load_qfq` 的基表查询从「整表一次读」改成
`pd.read_sql_query(..., chunksize=200_000, dtype={...数值列: float64})` —— 目的是把该函数
的峰值从实测 **11.3GB** 压到 **~1.8GB**（本机 11.4GB 天花板下原本临界抖动）。

## 为什么必须钉 dtype（本文件防的是这个）
`total_mv/pe_ttm/pb/circ_mv` 在 tushare 回补起点(2022-07)**之前整段为空**。若某个分块恰好
整段落进这个空窗，pandas 会把该列推断成 `object`，`concat` 时**拖垮整列**（数值因子静默退化）。
实测：同一份数据 `chunksize=50_000` ⇒ `object`，`chunksize=200_000` ⇒ `float64` —— ⛔ 靠块大小
是**在赌坏块的位置**，故必须显式 pin。

## 本文件的两条断言互为反面（准则 05：双向夹逼）
  ① **不 pin 的分块读**在这份构造数据上**必须退化成 `object`** —— 证明①不是恒真、危险是真的
  ② **`_load_qfq`（真调，⛔ 不读源码文本）返回的 `total_mv` 必须是 `float64`** 且非空值正确
若有人把 `dtype=` 去掉，② 会红；若 pandas 改了推断行为让①不再红，① 会红（暴露本测试失效）。
"""
from __future__ import annotations

import sqlite3
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")

from src.agent import factor_backtester as fb  # noqa: E402

CHUNK = 200_000                     # ⚠ 必须与 `_load_qfq` 里的 chunksize 一致
N_CODES_NULL = 8                    # 前 8 个码 × 25,000 日 = 200,000 行 = 恰好一整个分块, 且全空
DAYS = 25_000
BASE_SQL = ("SELECT code,date,open,high,low,close,pre_close,change_pct,turnover,volume,amount,"
            "total_mv,circ_mv,pe_ttm,pb FROM stock_daily_qfq WHERE close>0 ORDER BY code,date")

# `_load_qfq` 会 SELECT 的其余表：**建空表即可**（代码里都有 `if len(...)` 守卫）。
_OTHER_DDL = [
    "CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL)",
    "CREATE TABLE valuation_baostock_hist(symbol TEXT, date TEXT, ps_ttm REAL, pcf_ncf REAL, pb REAL)",
    "CREATE TABLE dragon_tiger_seat(date TEXT, code TEXT, net REAL, seat_type TEXT)",
    ("CREATE TABLE block_trades(date TEXT, code TEXT, deal_price REAL, premium_ratio REAL, "
     "deal_amt REAL, buyer_name TEXT, seller_name TEXT)"),
    "CREATE TABLE money_flow_daily(symbol TEXT, date TEXT, main_net REAL, super_large REAL, large REAL)",
    ("CREATE TABLE fundamental_indicators(code TEXT, report_date TEXT, pub_date TEXT, roe_avg REAL, "
     "roe_weighted REAL, net_margin REAL, operating_margin REAL, roa REAL, revenue_growth REAL, "
     "profit_growth REAL, equity_growth REAL, asset_growth REAL, debt_to_asset REAL, "
     "current_ratio REAL, quick_ratio REAL, eps_diluted REAL, bvps REAL, ocfps REAL, "
     "deducted_net_profit REAL, total_assets REAL, cfo_to_assets REAL)"),
    "CREATE TABLE ths_income_statements(ticker TEXT, period_end_ms INTEGER, operating_profit REAL)",
    ("CREATE TABLE ths_balance_sheets(ticker TEXT, period_end_ms INTEGER, holder_equity_total REAL, "
     "total_debt REAL, cash REAL)"),
    ("CREATE TABLE analyst_rating(code TEXT, report_date TEXT, rating_score REAL, max_price REAL, "
     "min_price REAL, rating_change TEXT)"),
    "CREATE TABLE holder_number(code TEXT, ann_date TEXT, end_date TEXT, holder_num REAL)",
]


def _build(path: str) -> float:
    """造一份「第一个 200k 分块整段 total_mv 为空、整表却非空」的 stock_daily_qfq。"""
    con = sqlite3.connect(path)
    for ddl in _OTHER_DDL:
        con.execute(ddl)
    dates = pd.date_range("2000-01-01", periods=DAYS, freq="D").strftime("%Y-%m-%d")
    codes = ["S%06d" % i for i in range(N_CODES_NULL)]
    frames = []
    for i, cd in enumerate(codes):
        n = DAYS
        frames.append(pd.DataFrame({
            "code": cd, "date": dates[:n],
            "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "pre_close": 1.0,
            "change_pct": 0.0, "turnover": 1.0, "volume": 1.0, "amount": 1.0,
            "total_mv": np.nan, "circ_mv": np.nan, "pe_ttm": np.nan, "pb": np.nan,  # ← 全空分块
        }))
    # 块外的一行：带真值 ⇒ 整表读会推成 float64（与分块读的 object 形成对照）
    tail = pd.DataFrame({
        "code": ["S%06d" % N_CODES_NULL], "date": [dates[0]],
        "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "pre_close": 1.0,
        "change_pct": 0.0, "turnover": 1.0, "volume": 1.0, "amount": 1.0,
        "total_mv": 12345.0, "circ_mv": 2345.0, "pe_ttm": 7.0, "pb": 1.5,
    })
    allrows = pd.concat(frames + [tail], ignore_index=True)
    allrows.to_sql("stock_daily_qfq", con, index=False)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM stock_daily_qfq").fetchone()[0]
    con.close()
    assert n == CHUNK + 1, "构造行数应为 %d 实为 %d" % (CHUNK + 1, n)
    return 12345.0


def test_naive_chunked_read_degenerates_to_object(tmp_path):
    """① 红对照：**不 pin dtype** 的分块读在这份数据上退化成 `object`。

    ⭐ 这条若变绿（= 拿不到 object），说明本测试的构造或 pandas 行为已变 ⇒ 本文件失效，须重做。
    """
    p = str(tmp_path / "naive.db")
    _build(p)
    con = sqlite3.connect(p)
    got = pd.concat([c for c in pd.read_sql_query(BASE_SQL, con, chunksize=CHUNK)],
                    ignore_index=True)
    dts = [str(c["total_mv"].dtype) for c in pd.read_sql_query(BASE_SQL, con, chunksize=CHUNK)]
    con.close()
    assert dts[0] == "object", "第一块应全空 ⇒ object，实为 %s" % dts[0]
    assert str(got["total_mv"].dtype) == "object", "concat 后应被拖成 object，实为 %s" % got["total_mv"].dtype


def test_load_qfq_pins_numeric_dtype_and_keeps_values(tmp_path):
    """② 真调 `_load_qfq`：返回值里 `total_mv` 必须是 float64，且非空值与真值一致。"""
    p = str(tmp_path / "real.db")
    truth = _build(p)
    con = sqlite3.connect(p)
    df = fb._load_qfq(con)                      # ⭐ 真跑被跟踪的函数（⛔ 不读源码文本）
    # 整表一次读的对照值
    whole = pd.read_sql_query("SELECT total_mv FROM stock_daily_qfq WHERE close>0", con)
    con.close()

    assert str(df["total_mv"].dtype) == "float64", \
        "⛔ `_load_qfq` 的 total_mv 退化成 %s（dtype= 被去掉了？）" % df["total_mv"].dtype
    for col in ("open", "close", "volume", "amount", "pe_ttm", "pb"):
        assert str(df[col].dtype) == "float64", "列 %s 应为 float64，实为 %s" % (col, df[col].dtype)
    got = df["total_mv"].dropna()
    assert len(got) == 1 and float(got.iloc[0]) == truth, "非空 total_mv 应恰为 %s，实为 %r" % (truth, list(got))
    assert str(whole["total_mv"].dtype) == "float64", "对照：整表读本应为 float64"
    assert float(whole["total_mv"].dropna().iloc[0]) == truth
