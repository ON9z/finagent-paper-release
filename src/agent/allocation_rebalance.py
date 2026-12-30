"""配置引擎接线执行轨的活数据助手 — Track A 第 3 步 (09-06)。

把 risk_budget.py 的活决策层接进 execution_ledger 时, 需要两类「盘后实时」输入:
  1. 权益已实现波动率 (驱动逆波动率权重 w_eq = 7% / realized_vol)
  2. 国债 ETF / 恐慌 ETF 的收盘价 (债券 sleeve 与恐慌市值)

本模块只提供这两个无状态纯读函数 (不碰账本、不改库), 决策逻辑在 risk_budget.py,
再平衡编排在 execution_pipeline.run_allocation_rebalance。

价格源:
  波动率 → index_daily 红利低波指数 000922 (退 930955 / 000300), 250 日滚动年化,
           与 allocation_engine.load_equity_vol 同口径 (rolling(250, min 60).std * sqrt(250))。
  ETF 价 → stock_daily 原生 close (511010 国债ETF / 510300 沪深300ETF, 2016 起有数据)。
"""
from __future__ import annotations

import math
import sqlite3
from datetime import date

from src.simulation.execution_ledger import DB

BOND_ETF = "511010"                              # 国债ETF(唯一已证负相关的结构分散器)
EQ_VOL_PROXIES = ("000922", "930955", "000300")  # 红利低波优先, 退沪深300


def realized_vol(asof: date) -> float | None:
    """权益已实现波动率: 红利低波指数(000922/930955, 退 000300) 250 日滚动年化。

    与 allocation_engine.load_equity_vol 同口径: 取 < asof 的最近 251 根收盘, 对数/简单
    收益的样本标准差 × sqrt(250), 至少 60 个收益才出数, 否则 None。
    """
    conn = sqlite3.connect(DB)
    try:
        for code in EQ_VOL_PROXIES:
            rows = conn.execute(
                "SELECT close FROM index_daily WHERE code=? AND close>0 AND date<=? "
                "ORDER BY date DESC LIMIT 251", (code, asof.isoformat())).fetchall()
            closes = [float(r[0]) for r in reversed(rows)]
            if len(closes) >= 61:  # 至少 60 个收益
                rets = [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes))]
                n = len(rets)
                mean = sum(rets) / n
                var = sum((x - mean) ** 2 for x in rets) / (n - 1)
                return math.sqrt(var) * math.sqrt(250)
    finally:
        conn.close()
    return None


def etf_close(asof: date, code: str) -> float | None:
    """ETF 最近收盘价 (date<=asof, close>0)。缺数据返回 None。"""
    conn = sqlite3.connect(DB)
    try:
        r = conn.execute(
            "SELECT close FROM stock_daily WHERE code=? AND close>0 AND date<=? "
            "ORDER BY date DESC LIMIT 1", (code, asof.isoformat())).fetchone()
        return float(r[0]) if r and r[0] else None
    finally:
        conn.close()
