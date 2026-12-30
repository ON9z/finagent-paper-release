# -*- coding: utf-8 -*-
"""窗口化 + 列裁剪的日频面板加载器（研究翼 R0a）。

## 契约（签名冻结 —— R1–R8 按这个调用）

    load_panel(start, end, columns, pit_columns=(), universe="all",
               db_path=None, assert_end=None) -> pd.DataFrame

返回**长表** ``[date, symbol, <requested columns...>]``：

- ``date`` 为 ``datetime64[ns]``；``symbol`` 为 str；按 ``(date, symbol)`` 排序。
- ``start / end`` **下推到 SQL**（``stock_daily_qfq`` 等），⛔ 不先读全表再过滤。
- 只 join 被 ``columns`` / ``pit_columns`` 请求的家族（见 :data:`COLUMN_FAMILIES`）。
- 未知列 / 未实现的宇宙 ⇒ :class:`UnsupportedColumn` / :class:`UnsupportedUniverse`，
  ⛔ **绝不静默少列或返回空表**。
- ``assert_end``（封存期检查）由调用方注入；若给，**在打开任何 DB 之前**调用。
  ⛔ 本模块不 import holdout。

## 口径（逐条对齐 ``src.agent.factor_backtester`` 的 ``_load_qfq`` / ``_data``）

| 口径 | 实现 |
|---|---|
| 宇宙 ``"all"`` | 排除代码前缀 ``5``/``1``（ETF/基金），同 ``_load_qfq`` |
| 宇宙 ``"main"`` | 只留沪深主板（``60``/``00`` 开头） |
| 宇宙 ``"index:000300"`` | 暂**不支持** ⇒ 抛 :class:`UnsupportedUniverse`（不静默） |
| qfq 日收益守卫 | 组内 ``close.shift(1)`` 算日收益，``|r|>30%`` 的 **close 置 NaN**（新股首日豁免）。窗口首行用 SQL 取「窗口前最后一条 close>0 的记录」作前收，语义与全表 ``shift(1)`` 一致 |
| ``entry_gap`` | 调用方按 ``open / pre_close - 1`` 计算（本加载器原样给出 ``open`` 与 ``pre_close``） |
| ``is_st`` | ``st_filter.is_st_name`` 的**当前名字前缀**口径 ⇒ ``df.attrs["limited_pit"]`` 写明 |
| ``industry`` | 当前快照（``stocks.industry_sw_l1``，无历史 PIT）⇒ ``df.attrs["industry_snapshot"]`` 写明 |
| 退市 | ``date >= delist_date`` 的行剔除（同 ``_drop_rows_after_delist``） |
| PIT 列 | ``_asof_join_fundamental`` / ``_available_date`` 等直接复用 ``factor_backtester`` 的**同一份**纯函数（⛔ 不复制实现，避免两套 PIT 口径漂移） |

## 事件家族的窗口化

事件表按**可用日**（盘后 → 次日交易日）进面板，所以窗口化时用
``[start-90d, end+30d]`` 的交易历做 ``_available_date`` 映射：

- 落在窗口内的映射日**精确**；
- 早于 ``start-90d`` 的事件被 ``searchsorted`` 钳到历首（≤ start），对窗口内任何一行
  都「已可用」，不改变结果；
- 晚于 ``end`` 的事件映射到历首之后（> end），不会 join 进窗口。

研报 as-of 是**前向填充**：先把 ``report_date < start-90d`` 的报告按 code 压成
「最后一份」，避免多份旧报告被钳到同一天后排序不稳定而选错。

## as-of 家族与「start 下推」豁免（⚠ 显式列清，因为这是唯一不满足纯窗口的家族）

以下家族的值在窗口起点处**依赖 start 之前的历史**，因此只把 **end（及可用日）**
下推，不把 start 下推：

| 家族 | 表 | 为什么必须读 start 之前 |
|---|---|---|
| `analyst_score` / `analyst_tp` | `analyst_rating` | 前向填充：窗口首日要取「最后一份已发布研报」，可能在几年前 |
| `upgrade` / `downgrade` | `analyst_rating` | 事件按 `report_date` 映射；窗口前的旧事件不会进窗口，但必须保留映射连续性 |
| `roe_*` / `*_growth` / `current_ratio` 等 | `fundamental_indicators` | PIT as-of：窗口首日要用「已披露的最新一期财报」，可能在一年前 |
| `ths_*` | `ths_income_statements` / `ths_balance_sheets` + `fundamental_indicators` | 同上（年报 as-of） |
| `fpit_*` | `finance_pit`（4 张载荷表） | 报告期层面 as-of，`load_pit_panel` 是唯一实现 |
| `holder_change` | `holder_number` | 变化率相对**上一条**披露；且 as-of 前向填充要求「最后一条合法 change」无论多老都保留 ⇒ **读全表**（56 万行，见 `_merge_holder_change`；F1 订正） |
| `insider_net` | `insider_trades` | 公告日 → 下一个**市场**交易日（不随个股停牌顺延）；早于 start-90d 的事件映射日早已 < start ⇒ 无需读更早 |

⚠ 这些表的 **end 侧**仍然下推（`report_date <= end` / `pub_date <= end` /
`ann_date <= end`）：晚于 end 的报告不可能在窗口内可用，读它只会白占内存。

## 明确不支持（且原因）

- `total_assets` / `deducted_net_profit` / `cfo_to_assets`：**不是**注册因子的输入
  （`FACTORS[*].inputs` 与 `raw_columns()` 都不含），只被库外/临时脚本直接读
  `fundamental_indicators`。⛔ 本加载器不猜它们的口径；需要时走 `UnsupportedColumn`
  并在调用方显式取表。
- `index:<code>` 宇宙：缺 PIT 成分股快照 ⇒ 抛 `UnsupportedUniverse`，⛔ 不回退 `all`。

⚠ 本模块**只读** DB，不写任何表；连接用完即关。
"""
from __future__ import annotations

import os
import sqlite3
import warnings
from datetime import date as _date
from datetime import datetime as _datetime
from datetime import timedelta
from typing import Iterable

import numpy as np
import pandas as pd

# ⚠ 复用 factor_backtester 的**同一份** PIT 纯函数（见模块 docstring 表末行）。
#   只 import 函数，⛔ 不修改该文件。
from src.agent.factor_backtester import (
    PIT_MODE_EVENT,
    _asof_join_analyst,
    _asof_join_fundamental,
    _available_date,
    _report_avail,
)
from src.agent import finance_pit_factors
from src.utils.st_filter import LIMITED_PIT, LIMITED_PIT_NOTE, is_st_name

__all__ = [
    "COLUMN_FAMILIES",
    "UnsupportedColumn",
    "UnsupportedUniverse",
    "supported_columns",
    "load_panel",
]

# 市场库默认路径（与 factor_backtester.DB 相同；⛔ 不 import 常量以免多一条耦合）
DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
# 股东增减持独立库（web_server 持 market_data.db 写锁，故分离；同 _load_qfq）
INSIDER_DB = r"<EXCLUDED_DATA_ROOT>\database\insider_trades.db"


class UnsupportedColumn(ValueError):
    """请求了本加载器**没有实现**的列 / 家族。⛔ 消费方不得把异常读成「没有数据」。"""


class UnsupportedUniverse(ValueError):
    """请求了未实现的股票宇宙（如 ``index:000300``）。⛔ 绝不退回 ``"all"``。"""


# ── 列 → 家族（显式 dict；supported_columns() 直接由它导出）──────────────────
_QFQ_COLS = (
    "open", "high", "low", "close", "pre_close", "change_pct", "turnover",
    "volume", "amount", "pe_ttm", "pb", "total_mv", "circ_mv",
)

COLUMN_FAMILIES: dict[str, str] = {
    # 结构
    "code": "结构", "date": "结构", "is_st": "结构", "delist": "结构",
    # 价格（stock_daily_qfq / stock_daily）
    "close": "价格", "open": "价格", "high": "价格", "low": "价格",
    "pre_close": "价格", "close_nom": "价格",
    # 量价
    "change_pct": "量价", "turnover": "量价", "volume": "量价", "amount": "量价",
    # 估值
    "pe_ttm": "估值", "pb": "估值", "pb_bs": "估值", "ps_ttm": "估值", "pcf_ncf": "估值",
    # 规模
    "total_mv": "规模", "circ_mv": "规模",
    # 分类
    "industry": "分类", "list_date": "分类", "delist_date": "分类",
    # 机构事件
    "inst_net": "机构事件", "insider_net": "机构事件",
    "block_wp": "机构事件", "block_amt": "机构事件", "block_inst_net": "机构事件",
    # 股东户数变化（不在 raw_columns 里，但 FACTORS["holder_change"].inputs 需要它）
    "holder_change": "机构事件",
    # 资金流
    "main_net": "资金流", "super_large": "资金流", "large": "资金流",
    # 基本面（fundamental_indicators，已做 PIT as-of join）
    "roe_avg": "基本面", "roe_weighted": "基本面", "roa": "基本面",
    "net_margin": "基本面", "operating_margin": "基本面",
    "revenue_growth": "基本面", "profit_growth": "基本面",
    "equity_growth": "基本面", "asset_growth": "基本面",
    "debt_to_asset": "基本面", "current_ratio": "基本面", "quick_ratio": "基本面",
    "eps_diluted": "基本面", "bvps": "基本面", "ocfps": "基本面",
    # 基本面（ths 年报口径）
    "ths_ebit_lyr": "基本面", "ths_book_lf": "基本面",
    "ths_total_debt_lyr": "基本面", "ths_cash_lyr": "基本面",
    # 研报（as-of join）
    "analyst_score": "研报", "analyst_tp": "研报",
    "upgrade": "研报", "downgrade": "研报",
    # finance_pit 派生（报告期层面的 PIT as-of join）
    "fpit_sq_rev_yoy": "基本面PIT", "fpit_sale_exp_ratio": "基本面PIT",
    "fpit_cash_ratio": "基本面PIT", "fpit_sq_np_yoy": "基本面PIT",
    "fpit_fin_exp_ratio": "基本面PIT", "fpit_inv_income_dep": "基本面PIT",
    "fpit_nonop_dep": "基本面PIT", "fpit_wc_ratio": "基本面PIT",
    "fpit_ap_days": "基本面PIT", "fpit_intang_ratio": "基本面PIT",
    "fpit_icf_ratio": "基本面PIT", "fpit_ncf_ratio": "基本面PIT",
    "fpit_sue": "基本面PIT",
}

_PIT_COLS = tuple(c for c, fam in COLUMN_FAMILIES.items() if fam == "基本面PIT")

_FUND_COLS = tuple(c for c, fam in COLUMN_FAMILIES.items() if fam == "基本面"
                   and not c.startswith("ths_"))


def supported_columns() -> set[str]:
    """本加载器**已实现**的全部列名。"""
    return set(COLUMN_FAMILIES)


# ── 小工具 ────────────────────────────────────────────────────────────────────
def _as_date(value, name: str) -> _date:
    if isinstance(value, _datetime):
        return value.date()
    if isinstance(value, _date):
        return value
    if isinstance(value, str):
        try:
            return _date.fromisoformat(value[:10])
        except ValueError as e:
            raise ValueError(f"load_panel: {name}={value!r} 不是合法日期") from e
    raise TypeError(f"load_panel: {name} 须为 datetime.date/str，得到 {type(value)!r}")


def _isod(d: _date) -> str:
    return d.isoformat()


def _universe_sql(universe: str, alias: str = "") -> str:
    p = f"{alias}." if alias else ""
    if universe == "all":
        return f"substr({p}code,1,1) NOT IN ('5','1')"
    return f"substr({p}code,1,2) IN ('60','00')"


def _validate_universe(universe: str) -> None:
    if universe in ("all", "main"):
        return
    if universe.startswith("index:"):
        raise UnsupportedUniverse(
            f"universe={universe!r} 暂未实现（指数成分股宇宙）；⛔ 不回退到 'all'。"
            "需要时先落一份成分股 PIT 快照再接进来。")
    raise UnsupportedUniverse(
        f"universe={universe!r} 未定义；可用值：'all' | 'main'（'index:...' 暂未实现）。")


def _resolve_requested(columns: Iterable[str], pit_columns: Iterable[str]):
    """校验并解析要产出的列；返回 (extra, pit_want)。

    · ``columns`` 里的 ``code`` / ``date`` 是结构列（输出里已有 ``symbol`` / ``date``），忽略；
    · ``pit_columns`` 里的每个名字必须是 finance_pit 的 13 列之一，否则 UnsupportedColumn；
    · ``columns`` 里出现的 ``fpit_*`` 自动并入 ``pit_columns``（否则调了却拿不到）。
    """
    extra: list[str] = []
    for c in columns:
        if not isinstance(c, str):
            raise UnsupportedColumn(f"列名须为 str，得到 {type(c)!r}: {c!r}")
        if c not in COLUMN_FAMILIES:
            raise UnsupportedColumn(
                f"列 {c!r} 不在 supported_columns() 中；⛔ 不会静默少列。"
                " 见 src.research.panel.COLUMN_FAMILIES")
        if c in ("code", "date"):
            continue
        if c not in extra:
            extra.append(c)

    pit_want: list[str] = []
    for c in pit_columns:
        if c not in COLUMN_FAMILIES:
            raise UnsupportedColumn(
                f"pit_columns 含未知列 {c!r}；须为 finance_pit 的 13 列之一：{_PIT_COLS}")
        if COLUMN_FAMILIES[c] != "基本面PIT":
            raise UnsupportedColumn(
                f"pit_columns 只能放 finance_pit 派生列（family=基本面PIT），得到 {c!r}")
        if c not in pit_want:
            pit_want.append(c)
    for c in extra:
        if COLUMN_FAMILIES[c] == "基本面PIT" and c not in pit_want:
            pit_want.append(c)
    for c in pit_want:
        if c not in extra:
            extra.append(c)
    return extra, pit_want


# ── 基础日频帧 ────────────────────────────────────────────────────────────────
def _load_base(con: sqlite3.Connection, start: str, end: str,
               extra: list[str], universe: str,
               sample_clause: str = "") -> pd.DataFrame:
    """窗口内的 qfq 基础帧（只 select 需要的列）。

    ``sample_clause`` 是 R4 新颖性筛查的日期子集过滤（``AND date IN (temp table)``）：
    转调方必须把同一子集写进 temp 表 —— 见 :func:`load_panel` 的 ``sample_every``。
    """
    sel = [c for c in _QFQ_COLS if c in extra]
    sql = (
        "SELECT code, date" + (", " + ", ".join(sel) if sel else "") +
        " FROM stock_daily_qfq"
        " WHERE close>0 AND date>=? AND date<=? AND " + _universe_sql(universe, "stock_daily_qfq") +
        sample_clause +
        " ORDER BY code, date"
    )
    dtype = {c: "float64" for c in sel}
    return pd.read_sql_query(sql, con, params=(start, end), dtype=dtype)


def _load_prev_close(con: sqlite3.Connection, start: str,
                     codes) -> pd.DataFrame:
    """窗口前每只股票最后一条 ``close>0`` 记录（供 |ret|>30% 守卫的 shift 语义）。

    ⚠ 逐 code 走 ``(code,date)`` 主键倒序 + LIMIT 1：实测 3,924 个 code 共 **0.03 s**。
      ⛔ 不用 `GROUP BY code / MAX(date)` 再 JOIN —— 实测那条要 **16.2 s**（每次 ALL 扫描
      11.9M 行索引项），而且计划器形状脆弱。
    """
    sql = ("SELECT close FROM stock_daily_qfq "
           "WHERE code=? AND close>0 AND date<? ORDER BY date DESC LIMIT 1")
    out_c, out_v = [], []
    for code in codes:
        row = con.execute(sql, (code, start)).fetchone()
        if row is not None:
            out_c.append(code)
            out_v.append(row[0])
    return pd.DataFrame({"code": out_c, "close": np.asarray(out_v, dtype="float64")})


def _apply_close_break_guard(df: pd.DataFrame, warm: pd.DataFrame) -> pd.DataFrame:
    """逐字复刻 ``_load_qfq`` 的 |日收益|>30% 守卫（窗口首行的前收由 warm 补齐）。

    ⚠ 只改 ``close`` 列（置 NaN），⛔ 不改 ``change_pct``（DB 侧已置 NULL）。
    """
    if df.empty or "close" not in df.columns:
        return df
    df = df.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)
    prev = df.groupby("code", sort=False)["close"].shift(1)
    if len(warm):
        wmap = dict(zip(warm["code"].to_numpy(), warm["close"].to_numpy()))
        need = prev.isna() & df["code"].isin(wmap)
        if bool(need.any()):
            prev = prev.copy()
            prev.loc[need] = df.loc[need, "code"].map(wmap)
    ret = df["close"] / prev - 1.0
    broken = (ret.abs() > 0.30) & prev.notna()
    if bool(broken.any()):
        df.loc[broken, "close"] = np.nan
    return df


# ── 各家族 ────────────────────────────────────────────────────────────────────
def _merge_close_nom(con, df, start, end):
    nom = pd.read_sql_query(
        "SELECT code, date, close AS close_nom FROM stock_daily "
        "WHERE date>=? AND date<=?", con, params=(start, end),
        dtype={"close_nom": "float64"})
    return df.merge(nom, on=["code", "date"], how="left")


def _merge_valuation(con, df, start, end, extra):
    # ⚠ `pb_bs` 是**别名**：源列叫 `pb`（同 _load_qfq 的 `pb AS pb_bs`）
    exprs = {"ps_ttm": "ps_ttm", "pcf_ncf": "pcf_ncf", "pb_bs": "pb AS pb_bs"}
    cols = [c for c in ("ps_ttm", "pcf_ncf", "pb_bs") if c in extra]
    if not cols:
        return df
    sql = "SELECT symbol AS code, date, " + ", ".join(exprs[c] for c in cols) + \
          " FROM valuation_baostock_hist WHERE date>=? AND date<=?"
    val = pd.read_sql_query(sql, con, params=(start, end),
                            dtype={c: "float64" for c in cols})
    return df.merge(val, on=["code", "date"], how="left")


def _merge_inst_net(con, df, start, end):
    inst = pd.read_sql_query(
        "SELECT date, code, SUM(net) AS inst_net FROM dragon_tiger_seat "
        "WHERE seat_type='机构' AND date>=? AND date<=? GROUP BY date, code",
        con, params=(start, end), dtype={"inst_net": "float64"})
    return df.merge(inst, on=["code", "date"], how="left")


def _merge_block(con, df, start, end, extra):
    """大宗交易：全字段去重 → (code,date) 聚合；只算被请求的那几列。"""
    want = [c for c in ("block_wp", "block_amt", "block_inst_net") if c in extra]
    if not want:
        return df
    bt = pd.read_sql_query(
        "SELECT date, code, deal_price, premium_ratio, deal_amt, buyer_name, seller_name "
        "FROM block_trades WHERE premium_ratio IS NOT NULL AND deal_amt > 0 "
        "AND substr(code,1,1) IN ('0','3','6') AND date>=? AND date<=?",
        con, params=(start, end))
    if not len(bt):
        for c in want:
            df[c] = np.nan
        return df
    bt = bt.drop_duplicates().copy()
    bt["block_wp"] = bt["premium_ratio"] * bt["deal_amt"]
    bt["inst_buy"] = np.where(bt["buyer_name"].str.contains("机构专用", na=False),
                              bt["deal_amt"], 0.0)
    bt["inst_sell"] = np.where(bt["seller_name"].str.contains("机构专用", na=False),
                               bt["deal_amt"], 0.0)
    agg = (bt.groupby(["code", "date"], sort=False)
           .agg(block_amt=("deal_amt", "sum"), block_wp=("block_wp", "sum"),
                block_inst_buy=("inst_buy", "sum"), block_inst_sell=("inst_sell", "sum"))
           .reset_index())
    agg["block_inst_net"] = agg["block_inst_buy"] - agg["block_inst_sell"]
    return df.merge(agg[["code", "date", *want]], on=["code", "date"], how="left")


def _merge_money_flow(con, df, start, end, extra):
    cols = [c for c in ("main_net", "super_large", "large") if c in extra]
    sql = "SELECT symbol AS code, date, " + ", ".join(cols) + \
          " FROM money_flow_daily WHERE date>=? AND date<=?"
    mf = pd.read_sql_query(sql, con, params=(start, end),
                           dtype={c: "float64" for c in cols})
    return df.merge(mf, on=["code", "date"], how="left")


def _calendar(con, start: _date, end: _date, universe: str, df) -> np.ndarray:
    """[start-90d, end+30d] 的交易日历（见模块 docstring「事件家族的窗口化」）。"""
    lo = _isod(start - timedelta(days=90))
    hi = _isod(end + timedelta(days=30))
    rows = con.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE close>0 "
        "AND date>=? AND date<=? AND " + _universe_sql(universe) + " ORDER BY date",
        (lo, hi)).fetchall()
    arr = np.array([r[0] for r in rows], dtype=object)
    if arr.size == 0:  # 极端：窗口外无数据 ⇒ 退回本窗口的日期（仍不引入窗口后信息）
        arr = np.array(sorted(df["date"].unique().tolist()), dtype=object)
    return arr


def _merge_insider(con, df, start, end, universe, cal, missing_sources):
    if not os.path.exists(INSIDER_DB):
        # ⛔ 不静默：列全 NaN **且** 在 attrs + warning 里点名缺的是哪个源。
        df["insider_net"] = np.nan
        if "insider_trades" not in missing_sources:
            missing_sources.append("insider_trades")
        df.attrs["missing_sources"] = list(missing_sources)
        warnings.warn(
            f"load_panel: 源 {INSIDER_DB} 不存在 ⇒ insider_net 全 NaN（⛔ 不是 0）；"
            "已记入 df.attrs['missing_sources']",
            RuntimeWarning, stacklevel=2)
        return df
    con.execute(f"ATTACH DATABASE '{INSIDER_DB}' AS insider")
    lo = _isod(start - timedelta(days=90))
    ins = pd.read_sql_query(
        "SELECT code, ann_date, in_de, change_ratio FROM insider.insider_trades "
        "WHERE change_ratio IS NOT NULL AND ann_date>=? AND ann_date<=?",
        con, params=(lo, _isod(end)))
    if not len(ins):
        df["insider_net"] = np.nan
        return df
    ins = ins.copy()
    ins["signed"] = np.where(ins["in_de"].astype(str).str.upper() == "IN",
                             ins["change_ratio"], -ins["change_ratio"])
    dt_ann = pd.to_datetime(ins["ann_date"]).values
    ins["date"] = _available_date(dt_ann, cal, mode=PIT_MODE_EVENT)
    agg = (ins.groupby(["code", "date"], sort=False)["signed"]
           .sum().rename("insider_net").reset_index())
    return df.merge(agg, on=["code", "date"], how="left")


def _merge_analyst(con, df, start, end, cal, which):
    """研报评级（as-of 前向填充）与调高/调低事件。"""
    lo = _isod(start - timedelta(days=90))
    if "analyst_score" in which or "analyst_tp" in which:
        ar = pd.read_sql_query(
            "SELECT code, report_date, rating_score, max_price FROM analyst_rating "
            "WHERE report_date<=? AND report_date IS NOT NULL",
            con, params=(_isod(end),))
        if len(ar):
            ar = ar.dropna(subset=["rating_score", "max_price"], how="all")
            ar = (ar.groupby(["code", "report_date"], as_index=False)
                  .agg(analyst_score=("rating_score", "mean"),
                       analyst_tp=("max_price", "mean"))
                  .sort_values(["code", "report_date"]))
            # 窗口前的旧报告先压成「每 code 最后一份」：避免多份旧报告被钳到历首同一天后
            # sort_values 的非稳定排序选错（见模块 docstring）。
            old = ar[ar["report_date"] < lo].groupby("code", sort=False).tail(1)
            new = ar[ar["report_date"] >= lo]
            ar = pd.concat([old, new], ignore_index=True).sort_values(
                ["code", "report_date"])
            dt_rep = pd.to_datetime(ar["report_date"]).values
            ar = ar.copy()
            ar["signal_date"] = _available_date(dt_rep, cal, mode=PIT_MODE_EVENT)
            df = _asof_join_analyst(df, ar)
        else:
            for c in ("analyst_score", "analyst_tp"):
                if c in which:
                    df[c] = np.nan
    if "upgrade" in which or "downgrade" in which:
        rc = pd.read_sql_query(
            "SELECT code, report_date, rating_change FROM analyst_rating "
            "WHERE rating_change IN ('调高','调低') AND report_date>=? AND report_date<=?",
            con, params=(lo, _isod(end)))
        if len(rc):
            rc = rc.copy()
            dt_rc = pd.to_datetime(rc["report_date"]).values
            rc["date"] = _available_date(dt_rc, cal, mode=PIT_MODE_EVENT)
            rc["upgrade"] = (rc["rating_change"] == "调高").astype(int)
            rc["downgrade"] = (rc["rating_change"] == "调低").astype(int)
            agg = (rc.groupby(["code", "date"], as_index=False)
                   .agg(upgrade=("upgrade", "sum"), downgrade=("downgrade", "sum")))
            df = df.merge(agg[["code", "date", *[c for c in ("upgrade", "downgrade")
                                                  if c in which]]],
                          on=["code", "date"], how="left")
            for c in ("upgrade", "downgrade"):
                if c in which:
                    df[c] = df[c].fillna(0)
        else:
            for c in ("upgrade", "downgrade"):
                if c in which:
                    df[c] = 0
    return df


def _merge_holder_change(con, df, start, end, cal):
    """股东户数变化率（``factor_library.FACTORS["holder_change"].inputs``）。

    逐条对齐 ``_load_qfq`` 的 holder_number 块：
    ``ann_date``(YYYYMMDD) → 首个 > ann_date 的交易日（event PIT），as-of 前向填充；
    同日多份披露按 (code,ann_date) 保留 **max end_date**；变化率 = 相对**上一份披露**的
    ``holder_num`` pct_change；``prev/当前 holder_num < 100`` 视为占位符 ⇒ NaN；
    clip ±0.5。

    ## 窗口化为什么是**读全表**（⚠ 2026-12-06 审查 F1 订正）

    旧实现只取 ``ann_date ∈ [start-90d, end]`` 的行 + 窗口内有行的 code 的 base ⇒
    「最后一条合法 change 早于 start-90d、窗口内无披露」的 code 会变成 NaN，而
    ``_load_qfq`` 有前向填充值（实测 2024-01 窗口 9 个 code / 144 行单向差异）。
    ⇒ 现在**读全表** ``holder_number``（56 万行，廉价；F7 已把 holder 列为 start
    下推豁免），在全历史上算 change，然后：

    - ``ann_date > end`` 的行丢弃（可用日 > ann_date > end，进不了窗口）；
    - ``ann_date ∈ [start-90d, end]`` 的行用窗口交易日历精确映射到次日交易日；
    - ``ann_date < start-90d`` 的行**只保留每个 code 最后一条合法 change**，并把
      ``signal_date`` 钳到历首前一天 —— 它作为 as-of 前向填充基线（≤ start），
      且排序上一定输给任何窗口内/近窗口的行。
    """
    end_ymd = _isod(end).replace("-", "")
    cutoff_ymd = _isod(start - timedelta(days=90)).replace("-", "")
    if len(cal) == 0:
        df["holder_change"] = np.nan
        return df

    hold = pd.read_sql_query(
        "SELECT code, ann_date, end_date, holder_num FROM holder_number", con)
    if not len(hold):
        df["holder_change"] = np.nan
        return df
    hold = hold[hold["ann_date"].astype(str).str.len() == 8]
    hold = hold.dropna(subset=["holder_num"])
    hold = hold.sort_values(["code", "ann_date", "end_date"])
    hold = hold.drop_duplicates(["code", "ann_date"], keep="last")
    hold["holder_change"] = hold.groupby("code", sort=False)["holder_num"].pct_change()
    prev_num = hold.groupby("code", sort=False)["holder_num"].shift(1)
    hold.loc[(prev_num < 100) | (hold["holder_num"] < 100), "holder_change"] = np.nan
    hold["holder_change"] = hold["holder_change"].clip(-0.5, 0.5)
    hold = hold.dropna(subset=["holder_change"])
    # ⚠ ann_date 是 YYYYMMDD；边界转成同格式再比（ISO 直接比会错，见上一版注释）
    hold = hold[hold["ann_date"] <= end_ymd]
    if not len(hold):
        df["holder_change"] = np.nan
        return df

    hold = hold.copy()
    dt_h = pd.to_datetime(hold["ann_date"], format="%Y%m%d",
                          errors="coerce").to_numpy()
    hold["signal_date"] = _available_date(dt_h, cal, mode=PIT_MODE_EVENT)

    old = (hold["ann_date"] < cutoff_ymd).to_numpy()
    if old.any():
        cal0 = np.asarray(cal).astype(str)[0]
        before = (_date.fromisoformat(cal0) - timedelta(days=1)).isoformat()
        sig = hold["signal_date"].to_numpy(dtype=object)
        sig[old] = before
        hold["signal_date"] = sig
        old_rows = (hold.loc[old]
                    .sort_values(["code", "ann_date"])
                    .groupby("code", sort=False).tail(1))
        hold = pd.concat([old_rows, hold.loc[~old]], ignore_index=True)
    hold = hold[["code", "signal_date", "holder_change"]]
    return _asof_join_analyst(df, hold)


def _merge_fundamental(con, df, end, extra):
    """fundamental_indicators 季频 PIT as-of join（同 _load_qfq 的 fund 块）。"""
    cols = [c for c in _FUND_COLS if c in extra]
    if not cols:
        return df
    fund = pd.read_sql_query(
        "SELECT code, report_date, pub_date, " + ", ".join(cols) +
        " FROM fundamental_indicators WHERE report_date<=?", con, params=(_isod(end),))
    if not len(fund):
        for c in cols:
            df[c] = np.nan
        return df
    fund = fund.copy()
    pub = pd.to_datetime(fund["pub_date"], errors="coerce")
    avail = (pub + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    fallback = fund["report_date"].map(_report_avail)
    fund["avail_date"] = avail.where(pub.notna(), fallback)
    fund = fund.drop(columns=["pub_date"])
    return _asof_join_fundamental(df, fund)


def _merge_ths(con, df, end, extra):
    """ths 年报口径（同 _load_qfq 的 ann 块；只取年报 + pub_date 非空）。"""
    cols = [c for c in ("ths_ebit_lyr", "ths_book_lf", "ths_total_debt_lyr",
                        "ths_cash_lyr") if c in extra]
    if not cols:
        return df
    ann = pd.read_sql_query(
        "SELECT f.code AS code, f.report_date AS report_date, f.pub_date AS pub_date, "
        "       t.operating_profit AS ths_ebit_lyr, "
        "       t.holder_equity_total AS ths_book_lf, "
        "       t.total_debt AS ths_total_debt_lyr, t.cash AS ths_cash_lyr "
        "FROM fundamental_indicators f JOIN ("
        "  SELECT i.ticker AS code, "
        "         date(i.period_end_ms/1000 + 28800, 'unixepoch') AS report_date, "
        "         i.operating_profit, b.holder_equity_total, b.total_debt, b.cash "
        "  FROM ths_income_statements i "
        "  LEFT JOIN ths_balance_sheets b "
        "    ON b.ticker = i.ticker AND b.period_end_ms = i.period_end_ms"
        ") t ON t.code = f.code AND t.report_date = f.report_date "
        "WHERE substr(f.report_date, 6, 5) = '12-31' "
        "  AND f.pub_date IS NOT NULL AND f.pub_date != '' "
        "  AND f.pub_date <= ? "
        "  AND t.operating_profit IS NOT NULL", con, params=(_isod(end),))
    if not len(ann):
        for c in cols:
            df[c] = np.nan
        return df
    ann = ann.copy()
    ann["avail_date"] = (pd.to_datetime(ann["pub_date"])
                         + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    ann = ann.drop(columns=["pub_date"])
    return _asof_join_fundamental(df, ann)


def _merge_pit(con, df, pit_want):
    """finance_pit 派生列的 as-of join（同 _join_pit_columns 的 report_date 还原纪律）。"""
    if not pit_want:
        return df
    pit = finance_pit_factors.load_pit_panel(con, log=lambda *a, **k: None)
    if not len(pit):
        for c in pit_want:
            df[c] = np.nan
        return df
    pit = pit[["code", "report_date", "avail_date", *pit_want]]
    rd_before = df["report_date"].copy() if "report_date" in df.columns else None
    df = _asof_join_fundamental(df, pit)
    if rd_before is not None:
        # ⚠ 只加列：fpit_* 各自的报告期不外露；report_date 归还 fi 口径
        df["report_date"] = rd_before
    return df


def _merge_classification(con, df, extra):
    """is_st / industry / delist / list_date / delist_date + 退市行剔除。"""
    rows = con.execute(
        "SELECT code, name, industry_sw_l1, list_date, delist_date FROM stocks").fetchall()
    st_codes = {r[0] for r in rows if is_st_name(r[1])}
    ind = {r[0]: (r[2] or "未知") for r in rows}
    list_date = {r[0]: (r[3] if r[3] not in (None, "") else None) for r in rows}
    delist_date = {r[0]: (r[4] if r[4] not in (None, "") else None) for r in rows}

    if "is_st" in extra:
        df["is_st"] = df["code"].isin(st_codes)
    if "industry" in extra:
        df["industry"] = df["code"].map(ind).fillna("未知")
    if "list_date" in extra:
        df["list_date"] = df["code"].map(list_date)
    if "delist_date" in extra:
        df["delist_date"] = df["code"].map(delist_date)
    # 退市当日及以后剔除（同 _drop_rows_after_delist）
    dl = {c: str(d)[:10] for c, d in delist_date.items() if d}
    eff = df["code"].map(dl).fillna("9999-12-31")
    df = df[df["date"] < eff].copy()
    if "delist" in extra:
        df["delist"] = df["code"].map(dl).fillna("9999-12-31")
    return df


# ── 主入口 ────────────────────────────────────────────────────────────────────
def load_panel(
    start: _date,
    end: _date,
    columns: list[str],
    pit_columns: tuple[str, ...] = (),
    universe: str = "all",
    db_path: str | None = None,
    assert_end=None,
    sample_every: int = 1,
) -> pd.DataFrame:
    """加载 ``[start, end]``（**含两端**）的长表面板。

    Parameters
    ----------
    start, end : datetime.date
        窗口边界，**包含**。下推到 SQL。
    columns : list[str]
        请求的列（见 :func:`supported_columns`）。``code``/``date`` 是结构列，忽略。
    pit_columns : tuple[str, ...]
        finance_pit 的 13 列中要 join 的子集；``columns`` 里出现的 ``fpit_*`` 自动并入。
    universe : str
        ``"all"``（默认，剔 5/1 前缀）| ``"main"``（60/00）| ``"index:<code>"``（暂抛）。
    db_path : str | None
        默认 :data:`DEFAULT_DB`。
    assert_end : callable | None
        封存期检查；**在打开任何 DB 之前**调用 ``assert_end(end)``，异常向上冒。
    sample_every : int
        ``>1`` ⇒ 只保留每 n 个交易日中的 1 天（**日期子集下推到 SQL**，与
        ``factor_backtester._load_qfq`` 的 R0b ``sample_every`` **同一机制**）。
        专供**新颖性筛查**（R4）：⛔ 不是判决面板，⛔ 不用于任何 ``evaluate``。

        ⚠ 采样模式下**不跑** |日收益|>30% 的送转断点守卫（它需要相邻交易日；
        采样后相邻行相隔 n 个交易日，30% 阈值会把正常 n 日波动误判成断点 ——
        与 ``_load_qfq`` 的既有口径一致）。
        ⚠ 事件的 PIT 映射仍用**全交易日历**（``_calendar`` 直接查库，不受采样影响）。
    """
    start = _as_date(start, "start")
    end = _as_date(end, "end")
    if start > end:
        raise ValueError(f"load_panel: start={start} 晚于 end={end}")
    if sample_every is None:
        sample_every = 1
    if (not isinstance(sample_every, int) or isinstance(sample_every, bool)
            or sample_every < 1):
        raise ValueError(f"sample_every 须为 >=1 的整数，得到 {sample_every!r}")
    _validate_universe(universe)
    extra, pit_want = _resolve_requested(columns, pit_columns)

    # ⛔ 封存期检查必须在打开 DB 之前
    if assert_end is not None:
        assert_end(end)

    db = db_path or DEFAULT_DB
    con = sqlite3.connect(db)
    con.execute("PRAGMA busy_timeout=5000")
    missing_sources: list[str] = []
    try:
        s, e = _isod(start), _isod(end)
        sample_clause = ""
        if sample_every > 1:
            dates = [r[0] for r in con.execute(
                "SELECT DISTINCT date FROM stock_daily_qfq WHERE close>0 "
                "AND date>=? AND date<=? AND " + _universe_sql(universe) +
                " ORDER BY date", (s, e))]
            keep = dates[::sample_every]
            # temp 表 ⇒ 避开 SQLite 的变量个数上限（同 _load_qfq 的 R0b 修法）
            con.execute("DROP TABLE IF EXISTS temp._panel_sample_dates")
            con.execute("CREATE TEMP TABLE _panel_sample_dates (date TEXT PRIMARY KEY)")
            con.executemany("INSERT INTO _panel_sample_dates(date) VALUES (?)",
                            [(d,) for d in keep])
            sample_clause = (" AND date IN (SELECT date FROM temp._panel_sample_dates)")
        df = _load_base(con, s, e, extra, universe, sample_clause)
        if "close" in extra and sample_every == 1:
            warm = _load_prev_close(con, s, df["code"].unique().tolist())
            df = _apply_close_break_guard(df, warm)
            del warm
        if "close_nom" in extra:
            df = _merge_close_nom(con, df, s, e)
        df = _merge_valuation(con, df, s, e, extra)
        if "inst_net" in extra:
            df = _merge_inst_net(con, df, s, e)
        if any(c in extra for c in ("block_wp", "block_amt", "block_inst_net")):
            df = _merge_block(con, df, s, e, extra)
        if any(c in extra for c in ("main_net", "super_large", "large")):
            df = _merge_money_flow(con, df, s, e, extra)
        # 事件 / 研报 / 基本面家族需要（窗口外延的）交易日历
        need_cal = any(c in extra for c in (
            "insider_net", "analyst_score", "analyst_tp", "upgrade", "downgrade",
            "holder_change"))
        if need_cal:
            cal = _calendar(con, start, end, universe, df)
            if "insider_net" in extra:
                df = _merge_insider(con, df, start, end, universe, cal, missing_sources)
            if any(c in extra for c in ("analyst_score", "analyst_tp",
                                        "upgrade", "downgrade")):
                df = _merge_analyst(con, df, start, end, cal, set(extra))
            if "holder_change" in extra:
                df = _merge_holder_change(con, df, start, end, cal)
        df = _merge_ths(con, df, end, extra)
        df = _merge_fundamental(con, df, end, extra)
        df = _merge_pit(con, df, pit_want)
        df = _merge_classification(con, df, extra)
    finally:
        con.close()

    missing = [c for c in extra if c not in df.columns]
    if missing:
        # ⛔ 绝不静默少列：到这一步还缺 = 家族实现有洞
        raise UnsupportedColumn(f"内部错误：以下列未能产出 {missing}；⛔ 拒绝返回不完整面板")

    out = df[["date", "code", *extra]].rename(columns={"code": "symbol"}).copy()
    out["symbol"] = out["symbol"].astype(str)
    # ⚠ pandas 3.0 的 to_datetime 默认解析成 datetime64[us]；契约要求 ns，显式钉住
    out["date"] = pd.to_datetime(out["date"]).astype("datetime64[ns]")
    out = out.sort_values(["date", "symbol"], kind="mergesort").reset_index(drop=True)

    out.attrs[LIMITED_PIT] = LIMITED_PIT_NOTE
    out.attrs["sample_every"] = int(sample_every)
    out.attrs["industry_snapshot"] = (
        "industry = stocks.industry_sw_l1 当前快照，无历史 PIT（同 factor_backtester._load_industry）")
    out.attrs["window"] = (start.isoformat(), end.isoformat())
    out.attrs["universe"] = universe
    out.attrs["pit_columns"] = tuple(pit_want)
    out.attrs["missing_sources"] = list(missing_sources)
    return out
