# -*- coding: utf-8 -*-
"""`src.research.panel.load_panel` 的行为判据（R0a）。

用临时 SQLite 构造最小表（`stock_daily_qfq` / `stock_daily` / `stocks`），
不碰生产库。每条断言都咬一个**具体失效方向**：

- 窗口下推：窗口外的行不得出现，窗口边界必须包含；
- 列裁剪：只请求 `close` ⇒ 返回列恰好 `{date, symbol, close}`；
- fail-closed：未知列 ⇒ `UnsupportedColumn`；`assert_end` 抛 ⇒ 异常向上冒且不连库；
- 宇宙 `main`：只留 60/00 开头；
- qfq 送转断点：|日收益|>30% 的 close 置 NaN（含窗口首行用窗口前一条记录补前收）。
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.research import panel as panel_mod
from src.research.panel import (
    COLUMN_FAMILIES,
    UnsupportedColumn,
    UnsupportedUniverse,
    load_panel,
    supported_columns,
)

_SCHEMA = """
CREATE TABLE stock_daily_qfq (
    code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL,
    pre_close REAL, change_pct REAL, turnover REAL, volume REAL, amount REAL,
    total_mv REAL, circ_mv REAL, pe_ttm REAL, pb REAL,
    PRIMARY KEY (code, date));
CREATE TABLE stock_daily (
    code TEXT, date TEXT, close REAL, PRIMARY KEY (code, date));
CREATE TABLE stocks (
    code TEXT PRIMARY KEY, name TEXT, industry_sw_l1 TEXT,
    list_date TEXT, delist_date TEXT);
CREATE TABLE holder_number (
    code TEXT, ann_date TEXT, end_date TEXT, holder_num REAL,
    PRIMARY KEY (code, ann_date, end_date));
"""

_DATES = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]


def _mk_db(tmp_path, rows, stocks=None, daily=None):
    db = tmp_path / "panel.db"
    con = sqlite3.connect(db)
    con.executescript(_SCHEMA)
    con.executemany(
        "INSERT INTO stock_daily_qfq (code,date,open,high,low,close,pre_close,"
        "change_pct,turnover,volume,amount,total_mv,circ_mv,pe_ttm,pb) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.executemany(
        "INSERT INTO stock_daily (code,date,close) VALUES (?,?,?)",
        daily or [(r[0], r[1], r[5]) for r in rows])
    con.executemany(
        "INSERT INTO stocks (code,name,industry_sw_l1,list_date,delist_date) "
        "VALUES (?,?,?,?,?)",
        stocks or [("000001", "平安银行", "银行", "1991-04-03", None),
                   ("600000", "浦发银行", "银行", "1999-11-10", None),
                   ("300750", "宁德时代", "电力设备", "2018-06-11", None),
                   ("688001", "华兴源创", "电子", "2019-07-22", None),
                   ("830799", "艾融软件", "计算机", "2020-07-27", None),
                   ("510300", "沪深300ETF", "基金", "2012-05-28", None)])
    con.commit()
    con.close()
    return str(db)


def _row(code, d, close, open_=None, pre=None):
    open_ = close if open_ is None else open_
    pre = close if pre is None else pre
    return (code, d, open_, close + 0.5, close - 0.5, close, pre,
            0.0, 1.0, 1000.0, 1000.0 * close, 1e6, 8e5, 12.0, 1.5)


def test_window_is_inclusive_and_pushed_down(tmp_path):
    rows = [_row(code, d, 10.0 + i) for code in ("000001", "600000")
            for i, d in enumerate(_DATES)]
    db = _mk_db(tmp_path, rows)

    df = load_panel(date(2024, 1, 3), date(2024, 1, 4), ["close"], db_path=db)

    assert set(df.columns) == {"date", "symbol", "close"}
    got_dates = set(df["date"].dt.strftime("%Y-%m-%d"))
    assert got_dates == {"2024-01-03", "2024-01-04"}, "窗口边界必须包含、窗口外不得出现"
    assert set(df["symbol"]) == {"000001", "600000"}
    assert str(df["date"].dtype) == "datetime64[ns]"
    # 按 (date, symbol) 排序
    assert df[["date", "symbol"]].apply(tuple, axis=1).is_monotonic_increasing
    # attrs 写明 limited_pit
    assert "limited_pit" in df.attrs


def _assert_sql_pushdown(sqls):
    """F4 判据本体：窗口下推必须**从 SQL 里读出来**，⛔ 不是从行为猜。"""
    def norm(s):
        return re.sub(r"\s+", "", s.lower())

    qfq = [s for s in sqls if "stock_daily_qfq" in s.lower()]
    assert qfq, "必须真的查过 stock_daily_qfq"
    assert any("date>=?" in norm(s) and "date<=?" in norm(s) for s in qfq), \
        f"窗口基表查询必须同时含 date>=? 与 date<=?；实际: {qfq}"
    for s in qfq:
        n = norm(s)
        assert ("date<?" in n or "date<=?" in n or "date>=?" in n), \
            f"stock_daily_qfq 的 SELECT 缺日期约束（= 整表读）: {s}"

    daily = [s for s in sqls if "stock_daily" in s.lower()
             and "stock_daily_qfq" not in s.lower()]
    assert daily, "请求 close_nom 时必须查 stock_daily"
    for s in daily:
        n = norm(s)
        assert "date>=?" in n and "date<=?" in n, \
            f"stock_daily 的 SELECT 必须带窗口上下界: {s}"


def test_window_is_pushed_down_into_sql(tmp_path, monkeypatch):
    """**真实 SQL 判据**（⛔ 不是「行为看起来对」）：跟踪发给 SQLite 的语句。

    - 窗口基表查询必须**同时**含 `date>=?` 与 `date<=?`；
    - 对 `stock_daily_qfq` 的**每一条** SELECT 都必须带日期约束（禁止整表读）。

    仪器：`pd.read_sql_query` 的 spy + `sqlite3.Connection.execute` 子类
    （`_load_prev_close` 走 `con.execute`，pandas 的查询走 cursor）。
    """
    rows = [_row("000001", d, 10.0) for d in _DATES]
    db = _mk_db(tmp_path, rows)

    sqls: list[str] = []
    real_read = panel_mod.pd.read_sql_query

    def spy_read(sql, con, *a, **k):
        sqls.append(sql)
        return real_read(sql, con, *a, **k)

    monkeypatch.setattr(panel_mod.pd, "read_sql_query", spy_read)

    class TrackingConn(sqlite3.Connection):
        def execute(self, sql, *a, **k):
            sqls.append(sql)
            return super().execute(sql, *a, **k)

    monkeypatch.setattr(panel_mod.sqlite3, "connect",
                        lambda *a, **k: TrackingConn(*a, **k))

    load_panel(date(2024, 1, 2), date(2024, 1, 5), ["close", "close_nom"], db_path=db)

    _assert_sql_pushdown(sqls)

    # ⭐ 自证：拿「整表读」喂同一判据 ⇒ 必须红（否则这条判据只是恒真）
    with pytest.raises(AssertionError):
        _assert_sql_pushdown(["SELECT code,date,close FROM stock_daily_qfq"])


def test_missing_insider_source_is_loud_and_recorded(tmp_path, monkeypatch):
    """F6：INSIDER_DB 不存在 ⇒ 列全 NaN + warning + attrs["missing_sources"] 点名。"""
    rows = [_row("000001", d, 10.0) for d in _DATES]
    db = _mk_db(tmp_path, rows)
    monkeypatch.setattr(panel_mod, "INSIDER_DB", str(tmp_path / "no_insider.db"))

    with pytest.warns(RuntimeWarning, match="insider_net"):
        df = load_panel(date(2024, 1, 2), date(2024, 1, 5), ["insider_net"], db_path=db)

    assert df["insider_net"].isna().all()
    assert "insider_trades" in df.attrs["missing_sources"]


def test_final_gate_rejects_a_column_no_family_produces(tmp_path, monkeypatch):
    """F8：请求一个「已登记但没有任何 merge 产出」的列 ⇒ 最后一道闸必须抛 UnsupportedColumn。

    用 monkeypatch 往 COLUMN_FAMILIES 塞一个假列，构造性地走到 `missing` 分支。
    """
    rows = [_row("000001", d, 10.0) for d in _DATES]
    db = _mk_db(tmp_path, rows)
    monkeypatch.setitem(panel_mod.COLUMN_FAMILIES, "fake_unproduced_column", "基本面")

    with pytest.raises(UnsupportedColumn, match="内部错误"):
        load_panel(date(2024, 1, 2), date(2024, 1, 5),
                   ["fake_unproduced_column"], db_path=db)


def test_column_pruning_and_unknown_column_fails_closed(tmp_path):
    rows = [_row("000001", d, 10.0) for d in _DATES]
    db = _mk_db(tmp_path, rows)

    df = load_panel(date(2024, 1, 2), date(2024, 1, 5), ["close"], db_path=db)
    assert set(df.columns) == {"date", "symbol", "close"}, "只请求 close 时不得多出别的列"

    with pytest.raises(UnsupportedColumn):
        load_panel(date(2024, 1, 2), date(2024, 1, 5), ["close", "no_such_column"],
                   db_path=db)

    # 不是面板列的源表字段也必须显式失败（holder_num 在 holder_number 表里，但不在面板契约中）
    with pytest.raises(UnsupportedColumn):
        load_panel(date(2024, 1, 2), date(2024, 1, 5), ["holder_num"], db_path=db)

    assert "close" in supported_columns()
    assert COLUMN_FAMILIES["close"] == "价格"


def test_every_factor_library_raw_column_and_factor_input_is_supported():
    """`raw_columns()` 的每一项 + `FACTORS[*].inputs` 的每一项都必须已实现。

    ⚠ `holder_change` **不在** raw_columns 里，但它是合法因子输入 ⇒ 必须也在集合里，
    否则 61 个因子里会有 1 个在 `load_panel` 抛 UnsupportedColumn。
    """
    from src.agent.factor_library import FACTORS, raw_columns
    names = {d["name"] for d in raw_columns()}
    inputs = {i for spec in FACTORS.values() for i in spec.get("inputs", [])}
    missing = (names | inputs) - supported_columns()
    assert not missing, f"未实现的 raw column / factor input: {sorted(missing)}"


def test_assert_end_runs_before_any_db_connection(tmp_path):
    seen = []

    def _boom(end):
        seen.append(end)
        raise RuntimeError("holdout: end 2024-01-05 is embargoed")

    with pytest.raises(RuntimeError, match="embargoed"):
        # 故意给一个**打不开**的路径：若实现先连库，这里会是 sqlite3.OperationalError
        load_panel(date(2024, 1, 2), date(2024, 1, 5), ["close"],
                   db_path=str(tmp_path / "no_such_dir" / "x.db"), assert_end=_boom)

    assert seen == [date(2024, 1, 5)], "assert_end 必须在连库之前、用 end 调用一次"


def test_universe_main_keeps_only_60_and_00(tmp_path):
    codes = ["600000", "000001", "300750", "688001", "830799", "510300"]
    rows = [_row(c, _DATES[0], 10.0) for c in codes]
    db = _mk_db(tmp_path, rows)

    allu = load_panel(date(2024, 1, 2), date(2024, 1, 2), ["close"], db_path=db)
    assert set(allu["symbol"]) == {"600000", "000001", "300750", "688001", "830799"}, \
        "all 口径只排除 5/1 前缀"

    main = load_panel(date(2024, 1, 2), date(2024, 1, 2), ["close"],
                      universe="main", db_path=db)
    assert set(main["symbol"]) == {"600000", "000001"}

    with pytest.raises(UnsupportedUniverse):
        load_panel(date(2024, 1, 2), date(2024, 1, 2), ["close"],
                   universe="index:000300", db_path=db)


def test_qfq_break_guard_uses_pre_window_row(tmp_path):
    # 000002: 窗口前 2023-12-29 close=5 → 窗口首行 2024-01-02 close=10 ⇒ |ret|=100% > 30%
    # 000003: 窗口内 01-03 close=20 vs 01-02 close=10 ⇒ |ret|=100% > 30%
    rows = [
        _row("000002", "2023-12-29", 5.0),
        _row("000002", "2024-01-02", 10.0),
        _row("000002", "2024-01-03", 10.2),
        _row("000003", "2024-01-02", 10.0),
        _row("000003", "2024-01-03", 20.0),
        _row("000003", "2024-01-04", 20.5),
    ]
    db = _mk_db(tmp_path, rows, stocks=[("000002", "A", "银行", None, None),
                                        ("000003", "B", "银行", None, None)])
    df = load_panel(date(2024, 1, 2), date(2024, 1, 4), ["close"], db_path=db)
    m = {(r.symbol, r.date.strftime("%Y-%m-%d")): r.close for r in df.itertuples()}
    assert np.isnan(m[("000002", "2024-01-02")]), \
        "窗口首行必须用窗口前最后一条 close>0 记录判 30% 守卫"
    assert m[("000002", "2024-01-03")] == pytest.approx(10.2)
    assert np.isnan(m[("000003", "2024-01-03")])
    assert m[("000003", "2024-01-04")] == pytest.approx(20.5)


def test_delisted_rows_are_dropped(tmp_path):
    rows = [_row("000001", d, 10.0) for d in _DATES]
    db = _mk_db(tmp_path, rows,
                stocks=[("000001", "A", "银行", "1991-04-03", "2024-01-04")])
    df = load_panel(date(2024, 1, 2), date(2024, 1, 5), ["close"], db_path=db)
    assert set(df["date"].dt.strftime("%Y-%m-%d")) == {"2024-01-02", "2024-01-03"}, \
        "date >= delist_date 的行必须剔除（同 _drop_rows_after_delist）"


def test_holder_change_forward_fills_when_last_disclosure_is_before_start_90d(tmp_path):
    """F1 回归：最后一条**合法** change 早于 start-90d、窗口内无披露的 code。

    旧实现只给「窗口内有行的 code」取 base ⇒ 这类 code 在 panel 里是 NaN，
    而 `_load_qfq` 会把最后一条 change 前向填充。这里必须得到 0.2，⛔ 不是 NaN。
    占位符（holder_num=50）自身 change=NaN，不得覆盖前一条合法值。
    """
    rows = [_row("000001", d, 10.0) for d in _DATES] + \
           [_row("600000", d, 10.0) for d in _DATES]
    db = _mk_db(tmp_path, rows)
    con = sqlite3.connect(db)
    con.executemany(
        "INSERT INTO holder_number (code,ann_date,end_date,holder_num) VALUES (?,?,?,?)",
        [("000001", "20230101", "20221231", 1000.0),
         ("000001", "20230401", "20230331", 1200.0),
         ("000001", "20230501", "20230331", 50.0)])  # 占位符 ⇒ change NaN
    con.commit()
    con.close()

    df = load_panel(date(2024, 1, 2), date(2024, 1, 5), ["holder_change"], db_path=db)
    m = {(r.symbol, r.date.strftime("%Y-%m-%d")): r.holder_change
         for r in df.itertuples()}
    for d in ("2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"):
        assert m[("000001", d)] == pytest.approx(0.20), \
            "最后一条合法 change（1200/1000−1）必须前向填充到窗口，而不是 NaN"
    assert np.isnan(m[("600000", "2024-01-02")]), "完全没有披露的 code 仍是 NaN"


def test_holder_change_is_pit_asof_and_windowed_correctly(tmp_path):
    """holder_change：ann_date → 其后首个交易日生效；公告当日**不**生效；窗口外也要补前驱。

    2023-06-01  1000  ← base（早于 start-90d，只作链条前驱）
    2023-12-01  1100  ← 变化 +10%（窗口内映射到历首 2024-01-02 起可用）
    2024-01-03  1200  ← 变化 1200/1100−1 = 9.0909%（01-03 公告 ⇒ 01-04 才生效）
    """
    rows = [_row("000001", d, 10.0) for d in _DATES] + \
           [_row("600000", d, 10.0) for d in _DATES]
    db = _mk_db(tmp_path, rows)
    con = sqlite3.connect(db)
    con.executemany(
        "INSERT INTO holder_number (code,ann_date,end_date,holder_num) VALUES (?,?,?,?)",
        [("000001", "20230601", "20230331", 1000.0),
         ("000001", "20231201", "20230930", 1100.0),
         ("000001", "20240103", "20231231", 1200.0)])
    con.commit()
    con.close()

    df = load_panel(date(2024, 1, 2), date(2024, 1, 5), ["holder_change"], db_path=db)
    assert set(df.columns) == {"date", "symbol", "holder_change"}, "请求 holder_change 不得抛"
    m = {(r.symbol, r.date.strftime("%Y-%m-%d")): r.holder_change
         for r in df.itertuples()}

    assert m[("000001", "2024-01-02")] == pytest.approx(0.10)
    assert m[("000001", "2024-01-03")] == pytest.approx(0.10), \
        "01-03 公告的户数变化必须 01-04 才生效（ann_date 盘后 → 次日交易日）"
    assert m[("000001", "2024-01-04")] == pytest.approx(1200.0 / 1100.0 - 1.0)
    assert m[("000001", "2024-01-05")] == pytest.approx(1200.0 / 1100.0 - 1.0)
    assert np.isnan(m[("600000", "2024-01-02")]), "无披露的 code 必须是 NaN，⛔ 不是 0"
