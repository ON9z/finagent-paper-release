# -*- coding: utf-8 -*-
"""L0 环境编码器 — 5 干预轴(趋势/回撤/波动率/宽度/杠杆), 因果桶边界(无前视)。

把「市场环境」编码成每日 5 轴向量, 供 L1 描述层 + L3 干预层使用。

铁律(数据本体严格 > 统计严格): 分位桶边界用**扩展窗口**(只用 ≤t-1 数据), 不用全样本——
全样本三分位会把 OOS 段的未来信息漏进桶标签。

5 干预轴(故意少、尽量正交):
  trend       bull/bear          MA200 shift(1)        已因果
  drawdown    高位/调整/危机     绝对阈值 -5%/-15%     经济含义(不随未来变, 唯一保留绝对阈值)
  volatility  低波/中波/高波     扩展三分位(ann_vol)    非平稳→滚动分位(2016 vs 2024 的"高波"绝对值差数倍)
  breadth     普涨/中性/普跌     扩展三分位(上涨家数比)  非平稳→滚动分位
  leverage    低杠杆/中杠杆/高杠杆 扩展三分位(融资余额/总市值) 拥挤度代理; 盲区③「拥挤」轴

「分化」(二八)不是单轴桶, 而是 trend×breadth 的联合态(bull & 普跌), 在 L1/L3 作联合 regime。

shift(1) 口径与 param_tuner._prep_inputs 一致: environment[t] 描述「t-1 收盘已知」的市场态,
gate 的是 t 形成的篮子(t+1 开盘入场)。比「只用 t-1 之前」多一天安全边际, 无前视。

生产/研究表分离: environment_daily(生产 forward-only 幂等) / environment_research(研究可回填带版本)。
回测只读研究表, 实盘只读生产表。

用法:
  python -m src.agent.environment_encoder backfill  # 回填历史 → environment_research
  python -m src.agent.environment_encoder daily     # 写最新 → environment_daily
  python -m src.agent.environment_encoder selftest  # 无前视测试 + 桶分布摘要
"""
from __future__ import annotations

import sqlite3
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import regime_invariance as ri
from src.simulation.execution_ledger import DB

HS300 = "000300"
MIN_PERIODS_EXPAND = 250           # 扩展三分位暖机(≈1 年)
MIN_STOCKS_BREADTH = 1000          # 当日参与宽度统计的最小个股数(与 market_breadth 同门槛)
DD_HIGH, DD_ADJUST = -0.05, -0.15  # 回撤绝对阈值: 高位>-5% / 调整-15~-5% / 危机≤-15%
RESEARCH_VERSION = "v2"

_TABLE_DAILY = "environment_daily"
_TABLE_RESEARCH = "environment_research"


def _conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def _load_market(code: str = HS300) -> pd.Series:
    c = _conn()
    try:
        df = pd.read_sql_query(
            "SELECT date, close FROM index_daily WHERE code=? AND close>0 ORDER BY date",
            c, params=(code,))
    finally:
        c.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"]


def _load_breadth(min_stocks: int = MIN_STOCKS_BREADTH) -> pd.Series:
    """上涨家数占比 up_down_ratio(0-1), 单次 SQL groupby(非逐日 Python 循环)。

    点内口径: stock_daily 每行是 (code,date) 当时存在, 涨跌停/退市已回补进宇宙,
    故该序列天然 point-in-time(不含幸存者偏差)。"""
    c = _conn()
    try:
        df = pd.read_sql_query(
            """SELECT date,
                      COUNT(*) AS total,
                      SUM(CASE WHEN change_pct > 0 THEN 1 ELSE 0 END) AS up_n
               FROM stock_daily
               WHERE close > 0 AND change_pct IS NOT NULL
               GROUP BY date
               HAVING COUNT(*) >= ?
               ORDER BY date""",
            c, params=(min_stocks,))
    finally:
        c.close()
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date")
    return df["up_n"] / df["total"]


def _load_leverage() -> pd.Series:
    """杠杆率 = 沪深两市融资余额(margin_trading.margin_balance, 元) / 全市场总市值(stock_daily_qfq.total_mv 求和, 万元)。

    经济含义: 市场被借来的钱抬多高(拥挤度/杠杆代理), ≈1%~2.4%, 相对平稳但仍有趋势
    → 与 volatility/breadth 同用扩展三分位。total_mv 已随 qfq_daily 每日刷新(2026-09-13 修复),
    北交所 total_mv 为 NULL 不入分母(融资余额本就只覆盖沪深, 口径一致)。
    """
    c = _conn()
    try:
        mb = pd.read_sql_query(
            "SELECT date, margin_balance FROM margin_trading "
            "WHERE margin_balance IS NOT NULL AND margin_balance > 0 ORDER BY date", c)
        mv = pd.read_sql_query(
            "SELECT date, SUM(total_mv) AS mkt_mv FROM stock_daily_qfq "
            "WHERE total_mv IS NOT NULL AND total_mv > 0 GROUP BY date ORDER BY date", c)
    finally:
        c.close()
    mb["date"] = pd.to_datetime(mb["date"])
    mv["date"] = pd.to_datetime(mv["date"])
    mb = mb.set_index("date")["margin_balance"]
    mv = mv.set_index("date")["mkt_mv"]
    return (mb / (mv * 1e4)).dropna()


def _dd_bucket(dd: pd.Series) -> pd.Series:
    """回撤绝对阈值分桶(与 param_tuner._regime_labels 同口径)。"""
    out = pd.Series("高位", index=dd.index, dtype=object)
    out[dd <= DD_ADJUST] = "危机"
    out[(dd > DD_ADJUST) & (dd <= DD_HIGH)] = "调整"
    return out


def _expanding_tercile(s: pd.Series, min_periods: int, labels) -> pd.Series:
    """扩展窗口三分位: t 的 low/mid/high 边界只用 ≤t-1 数据(.shift(1)), 无前视。

    .shift(1) 是铁律核心: 若不加, t 时刻的边界会吃掉 t 自身值 → 微弱前视。
    暖机(<min_periods)期间返回 pd.NA(样本不足不贴标签)。"""
    q33 = s.expanding(min_periods=min_periods).quantile(1 / 3).shift(1)
    q67 = s.expanding(min_periods=min_periods).quantile(2 / 3).shift(1)
    out = pd.Series(labels[1], index=s.index, dtype=object)
    out[s < q33] = labels[0]
    out[s > q67] = labels[2]
    out[q33.isna() | q67.isna()] = pd.NA
    return out


def _compute(market: pd.Series, breadth: pd.Series, leverage: pd.Series) -> pd.DataFrame:
    """纯函数: 由 market(指数收盘) + breadth(上涨家数比) + leverage(融资余额/总市值) 算 5 轴环境(供环境/自检复用)。"""
    # trend: 昨日收盘 vs 昨日 MA200(shift(1) 无前视)
    trend = ri.ma200_regime(market.index, market)
    trend_raw = market.shift(1) / market.rolling(200).mean().shift(1) - 1.0

    # drawdown: 250d 峰值回撤, shift(1)
    m_prev = market.shift(1)
    peak = market.rolling(250, min_periods=1).max().shift(1)
    dd = m_prev / peak - 1.0

    # volatility: 60d 年化波动率, shift(1)
    rets = market.pct_change()
    ann_vol = rets.rolling(60).std().shift(1) * np.sqrt(252)

    # breadth: shift(1) 与其它轴口径一致
    breadth_prev = breadth.shift(1)

    # leverage: 融资余额/总市值, shift(1) 无前视(分母 total_mv 是 t 收盘, 融资余额是 t 收盘)
    lev_prev = leverage.shift(1)

    df = pd.DataFrame({
        "trend": trend,
        "trend_raw": trend_raw,
        "drawdown": _dd_bucket(dd),
        "drawdown_raw": dd,
        "volatility": _expanding_tercile(ann_vol, MIN_PERIODS_EXPAND, ("低波", "中波", "高波")),
        "volatility_raw": ann_vol,
        "breadth": _expanding_tercile(breadth_prev, MIN_PERIODS_EXPAND, ("普跌", "中性", "普涨")),
        "breadth_raw": breadth_prev,
        "leverage": _expanding_tercile(lev_prev, MIN_PERIODS_EXPAND, ("低杠杆", "中杠杆", "高杠杆")),
        "leverage_raw": lev_prev,
    }, index=market.index)
    df.index.name = "date"
    return df


def environment(since=None) -> pd.DataFrame:
    """加载市场 + 宽度 + 杠杆, 输出对齐到市场交易日的 5 轴环境。

    trend/drawdown/volatility 用 HS300 全历史(2002+)计算以保留暖机, 但输出默认截到
    breadth/leverage 起点(2016-01-04, stock_daily/margin_trading 回补上限)——2016 前
    二者不存在, 环境不完整。故 environment 默认只覆盖因子期(2016+)。since 可覆盖(如 '2016-01-01')。
    """
    market = _load_market()
    breadth = _load_breadth().reindex(market.index).ffill()
    leverage = _load_leverage().reindex(market.index).ffill()
    df = _compute(market, breadth, leverage)
    if since is None:
        since = max(breadth.dropna().index.min(), leverage.dropna().index.min())
    return df[df.index >= since]


def _ensure_tables(c):
    c.execute(f"""CREATE TABLE IF NOT EXISTS {_TABLE_DAILY} (
        date TEXT PRIMARY KEY,
        trend TEXT, trend_raw REAL,
        drawdown TEXT, drawdown_raw REAL,
        volatility TEXT, volatility_raw REAL,
        breadth TEXT, breadth_raw REAL,
        leverage TEXT, leverage_raw REAL
    )""")
    c.execute(f"""CREATE TABLE IF NOT EXISTS {_TABLE_RESEARCH} (
        date TEXT, version TEXT,
        trend TEXT, trend_raw REAL,
        drawdown TEXT, drawdown_raw REAL,
        volatility TEXT, volatility_raw REAL,
        breadth TEXT, breadth_raw REAL,
        leverage TEXT, leverage_raw REAL,
        PRIMARY KEY (date, version)
    )""")
    # 迁移: 旧库(4 轴时代)缺 leverage 列 → ALTER TABLE 补列(幂等, 只补一次)
    for tbl in (_TABLE_DAILY, _TABLE_RESEARCH):
        cols = {r[1] for r in c.execute(f"PRAGMA table_info({tbl})")}
        if "leverage" not in cols:
            c.execute(f"ALTER TABLE {tbl} ADD COLUMN leverage TEXT")
        if "leverage_raw" not in cols:
            c.execute(f"ALTER TABLE {tbl} ADD COLUMN leverage_raw REAL")


def _clean(v):
    """pd.NA/np.nan → None(可绑定 SQLite), numpy 标量 → Python 标量。"""
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, np.generic):
        return v.item()
    return v


def _fields(r):
    """10 个字段值(无日期/版本), 供 daily/research 两种表各自拼日期/版本前缀。"""
    return tuple(_clean(r[k]) for k in (
        "trend", "trend_raw", "drawdown", "drawdown_raw",
        "volatility", "volatility_raw", "breadth", "breadth_raw",
        "leverage", "leverage_raw"))


def backfill_research(version: str = RESEARCH_VERSION) -> int:
    """回填全历史到研究表(可回填、带版本、幂等 INSERT OR REPLACE)。"""
    env = environment()
    c = _conn()
    try:
        _ensure_tables(c)
        rows = []
        for d, r in env.iterrows():
            rows.append((d.strftime("%Y-%m-%d"), version) + _fields(r))
        c.executemany(
            f"""INSERT OR REPLACE INTO {_TABLE_RESEARCH}
                (date, version, trend, trend_raw, drawdown, drawdown_raw,
                 volatility, volatility_raw, breadth, breadth_raw,
                 leverage, leverage_raw)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", rows)
        c.commit()
        return len(rows)
    finally:
        c.close()


def write_daily() -> bool:
    """写最新完整交易日到生产表(forward-only, 幂等 INSERT OR REPLACE)。"""
    env = environment()
    done = env.dropna(subset=["trend", "drawdown", "volatility", "breadth", "leverage"])
    if done.empty:
        return False
    last = done.iloc[-1]
    d = last.name
    c = _conn()
    try:
        _ensure_tables(c)
        c.execute(
            f"""INSERT OR REPLACE INTO {_TABLE_DAILY}
                (date, trend, trend_raw, drawdown, drawdown_raw,
                 volatility, volatility_raw, breadth, breadth_raw,
                 leverage, leverage_raw)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (d.strftime("%Y-%m-%d"),) + _fields(last))
        c.commit()
        return True
    finally:
        c.close()


def _self_test():
    """无前视测试: 桶标签[t] 必须不依赖 >t 的数据(截断重算不变)。"""
    market = _load_market()
    breadth = _load_breadth().reindex(market.index).ffill()
    leverage = _load_leverage().reindex(market.index).ffill()
    idx = market.index
    full = _compute(market, breadth, leverage)
    rng = np.random.default_rng(42)
    picks = sorted(rng.choice(np.arange(400, len(idx)), size=8, replace=False))
    for pi in picks:
        t = idx[pi]
        m_trunc = market[market.index <= t]
        b_trunc = breadth[breadth.index <= t]
        lev_trunc = leverage[leverage.index <= t]
        trunc = _compute(m_trunc, b_trunc, lev_trunc)
        for col in ("trend", "drawdown", "volatility", "breadth", "leverage"):
            f = full.loc[t, col]
            tt = trunc.loc[t, col]
            same = (pd.isna(f) and pd.isna(tt)) or (f == tt)
            assert same, f"无前视违反: {col} @ {t.date()}: 全样本={f} 截断={tt}"
    print(f"✅ 无前视测试通过: 8 个随机日期 × 5 轴, 桶标签不依赖未来数据")

    # 桶分布摘要(人工核对用, 用截断后的 environment=2016+ 因子期)
    env = environment()
    print("\n=== 桶分布(2016+ 因子期) ===")
    for col, label in (("trend", "趋势"), ("drawdown", "回撤"),
                       ("volatility", "波动率"), ("breadth", "宽度"),
                       ("leverage", "杠杆")):
        vc = env[col].value_counts(dropna=False)
        print(f"  {label}: " + ", ".join(f"{k}={v}" for k, v in vc.items()))

    # 分化(二八)样本: trend=bull 且 breadth=普跌 → 指数涨但多数个股跌
    diverge = env[(env["trend"] == "bull") & (env["breadth"] == "普跌")]
    print(f"\n=== 分化候选(trend=bull & breadth=普跌, 共 {len(diverge)} 日) ===")
    print("  最近 5 个分化日:", ", ".join(d.strftime("%Y-%m-%d") for d in diverge.index[-5:]))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "backfill":
        n = backfill_research()
        print(f"backfilled environment_research: {n} rows")
    elif cmd == "daily":
        ok = write_daily()
        print(f"environment_daily written: {ok}")
    elif cmd == "selftest":
        _self_test()
    else:
        print("unknown cmd: backfill|daily|selftest")


if __name__ == "__main__":
    main()
