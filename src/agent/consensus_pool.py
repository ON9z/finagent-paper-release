"""机构共识池 (institutional consensus pool) — PIT 披露日对齐构建。

背景: 用户动因分析「机构共识池内有质量过滤的动量」出路。fund_holdings 是季报前10重仓,
共识池 = 被多家基金共同重仓的股票。核心难点 = PIT 披露日对齐: 季报滞后披露 15~90 天,
用 quarter(报告期季末 as-of)直接构造 = look-ahead, 同 revenue_growth 栽过的坑
(pub_date PIT 证伪后 t 从 4.7 塌到 0.11, 见 [[finagent-fundamental-factor]])。

数据源 fund_holdings 无披露日字段(ak.fund_portfolio_hold_em 只给「季度」报告期,
已核实源码列 = 序号/股票代码/股票名称/占净值比例/持股数/持仓市值/季度), 故默认用
「法定披露截止日」做保守对齐 —— 取晚于真实截止的日期, 保证永不 look-ahead:

    Q1 季报     → 4/30 (法定 ≈ 季末+15工作日 ≈ 4/22)
    Q2 季报     → 7/31 (≈ 7/22)
    Q3 季报     → 10/31 (≈ 10/25)
    Q4 年度报告 → 次年 4/30 (法定 年末+90日 = 3/31)

升级钩子: 将来补到精确公告日(巨潮 fund_report_stock_cninfo), 只需替换 quarter_available(),
下游 _iter_events / build_consensus_snapshots / pool_on 全部不变。

关键语义: 某基金在日期 d 的「已知持仓」= available_date ≤ d 的最近一期报告的前10重仓。
新一季披露会整体 REPLACE 旧季持仓(基金「减仓」一只股票 = 它跌出前10 = 不再持有)。

⚠ β 换壳自检(必读): 共识池天然向大盘/低波/优质倾斜, 用它做动量必须先 neutralize sector,size,
否则「共识池内动量」只是 size 马甲。见 [[finagent-composite-no-increment-float32]]。
"""
from __future__ import annotations

import sqlite3
from datetime import date

import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 法定披露截止日(保守: 取晚于真实截止的月/季末, 保证可用日严格晚于报告期结束)
_Q_END = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}


def quarter_available(quarter: str) -> date | None:
    """报告期 → 保守可用日(法定披露截止日取整)。Q1→4/30, Q2→7/31, Q3→10/31, Q4→次年4/30。"""
    q = str(quarter).strip()
    if len(q) < 6:
        return None
    try:
        year = int(q[:4])
        qnum = int(q[5])
    except ValueError:
        return None
    if qnum not in _Q_END:
        return None
    if qnum == 1:
        return date(year, 4, 30)
    if qnum == 2:
        return date(year, 7, 31)
    if qnum == 3:
        return date(year, 10, 31)
    return date(year + 1, 4, 30)  # Q4 年度报告


def quarter_end(quarter: str) -> date | None:
    """报告期 → 季末日期, 用于 look-ahead 自检(可用日必须晚于季末)。"""
    q = str(quarter).strip()
    if len(q) < 6:
        return None
    try:
        year = int(q[:4])
        qnum = int(q[5])
    except ValueError:
        return None
    if qnum not in _Q_END:
        return None
    m, d = _Q_END[qnum]
    return date(year, m, d)


def load_holdings(db: str = DB, fund_types: tuple[str, ...] | None = None) -> pd.DataFrame:
    """载入 fund_holdings, 映射 available 日期, 过滤到可交易 A 股宇宙。

    fund_types 非空时, 通过 funds 表按 fund_type 过滤(默认 None = 全部, 但 fund_holdings
    本就从股票型+混合型回补, 已无指数/债券/货币型污染)。
    """
    c = sqlite3.connect(db, timeout=30)
    if fund_types:
        q = ("SELECT h.fund_code, h.stock_code, h.ratio, h.market_value, h.quarter "
             "FROM fund_holdings h JOIN funds f ON h.fund_code = f.code "
             "WHERE f.fund_type IN (%s) AND h.quarter IS NOT NULL" %
             ",".join("?" * len(fund_types)))
        df = pd.read_sql_query(q, c, params=tuple(fund_types))
    else:
        df = pd.read_sql_query(
            "SELECT fund_code, stock_code, ratio, market_value, quarter "
            "FROM fund_holdings WHERE quarter IS NOT NULL", c)
    # 可交易宇宙 = stock_daily_qfq 里的 A 股(同时剔除港股/基金/债等非股票代码)
    uni = pd.read_sql_query("SELECT DISTINCT code FROM stock_daily_qfq", c)
    c.close()

    uni_set = set(uni["code"].astype(str))
    df = df[df["stock_code"].astype(str).isin(uni_set)].copy()
    df["available"] = pd.to_datetime(df["quarter"].map(quarter_available))
    df = df.dropna(subset=["available"])
    return df


def trade_dates(db: str = DB) -> pd.DatetimeIndex:
    c = sqlite3.connect(db, timeout=30)
    d = pd.read_sql_query("SELECT DISTINCT date FROM stock_daily_qfq ORDER BY date", c)
    c.close()
    return pd.DatetimeIndex(d["date"])


def _iter_events(h: pd.DataFrame) -> list[tuple[pd.Timestamp, str, dict[str, tuple[float, float]]]]:
    """把持仓表压成披露事件流 [(available, fund, {stock: (ratio, mv)}), ...], 按 available 升序。

    同一 fund 同一 available 的多行重仓合并成一个事件(该期前10整体生效)。
    """
    events = []
    for (fund, avail), g in h.groupby(["fund_code", "available"], sort=True):
        port = {}
        for _, r in g.iterrows():
            ratio = r["ratio"] if pd.notna(r["ratio"]) else 0.0
            mv = r["market_value"] if pd.notna(r["market_value"]) else 0.0
            port[str(r["stock_code"])] = (float(ratio), float(mv))
        events.append((avail, str(fund), port))
    events.sort(key=lambda t: t[0])
    return events


class _State:
    """逐日推进的共识池状态机: 每只股票被多少基金持有 + 合计持仓市值/净值占比。"""

    def __init__(self):
        self.cur = {}          # fund -> {stock: (ratio, mv)} 当前已知持仓
        self.holders = {}      # stock -> set(fund)
        self.stock_mv = {}     # stock -> sum market_value(万元)
        self.stock_ratio = {}  # stock -> sum ratio(%)

    def apply(self, fund: str, new: dict[str, tuple[float, float]]):
        old = self.cur.get(fund, {})
        for s, (r_old, mv_old) in old.items():
            if s not in new:
                self.holders[s].discard(fund)
                self.stock_mv[s] -= mv_old
                self.stock_ratio[s] -= r_old
                if not self.holders[s]:
                    del self.holders[s]
                    self.stock_mv.pop(s, None)
                    self.stock_ratio.pop(s, None)
        for s, (r_new, mv_new) in new.items():
            if s in old:
                r_old, mv_old = old[s]
                self.stock_mv[s] += mv_new - mv_old
                self.stock_ratio[s] += r_new - r_old
            else:
                self.holders.setdefault(s, set()).add(fund)
                self.stock_mv[s] = self.stock_mv.get(s, 0.0) + mv_new
                self.stock_ratio[s] = self.stock_ratio.get(s, 0.0) + r_new
        self.cur[fund] = new

    def snapshot(self, n_min: int) -> pd.DataFrame:
        rows = [(s, len(self.holders[s]), self.stock_mv[s], self.stock_ratio[s])
                for s in self.holders if len(self.holders[s]) >= n_min]
        return pd.DataFrame(rows, columns=["stock_code", "n_funds", "sum_mv", "sum_ratio"])


def pool_on(h: pd.DataFrame, asof: pd.Timestamp | str, n_min: int = 3) -> set[str]:
    """查询某日期的共识池(被 ≥n_min 只基金共同重仓的股票集合)。"""
    asof = pd.Timestamp(asof)
    st = _State()
    for avail, fund, port in _iter_events(h):
        if avail > asof:
            break
        st.apply(fund, port)
    return {s for s, fs in st.holders.items() if len(fs) >= n_min}


def build_consensus_snapshots(db: str = DB, n_min: int = 3, sample_every: int = 20,
                              fund_types: tuple[str, ...] | None = None) -> dict[pd.Timestamp, pd.DataFrame]:
    """逐交易日推进共识池, 每 sample_every 个交易日(≈月度)落一个快照。

    Returns:
        {date: DataFrame[stock_code, n_funds, sum_mv, sum_ratio]}(只含 n_funds ≥ n_min 的股票)
    """
    h = load_holdings(db, fund_types=fund_types)
    dates = trade_dates(db)
    events = _iter_events(h)
    st = _State()
    ei = 0
    out = {}
    for i, d in enumerate(dates):
        while ei < len(events) and events[ei][0] <= d:
            _, fund, port = events[ei]
            st.apply(fund, port)
            ei += 1
        if i % sample_every == 0 or i == len(dates) - 1:
            out[d] = st.snapshot(n_min)
    return out


def lookahead_audit(h: pd.DataFrame) -> tuple[int, int]:
    """自检: 每条持仓的 available(披露截止日)必须严格晚于 quarter_end(报告期结束)。

    Returns (违规数, 总数)。0 违规 = 无 look-ahead(保守截止日按构造保证)。
    """
    ends = pd.to_datetime(h["quarter"].map(quarter_end))
    viol = int((h["available"] <= ends).sum())
    return viol, len(h)
