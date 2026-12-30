#!/usr/bin/env python
"""P3: 核实 shift(1) 事件因子的原始事件日是否全部为交易日（是否双滞后）。

背景（#317 三轮）: insider 原「side="left" + factor shift(1)」对非交易日(周末/节假日)公告
会双滞后 1 天（side="left" 先映射到下一交易日，再 shift(1) 又多 1 天）。insider 已改为
_available_date(盘后→次日)+factor 不 shift。本脚本核实其余仍用 shift(1) 的因子
（dt_inst_net=龙虎榜, block_premium/block_inst_net=大宗）其原始事件日是否恒为交易日：
  - 若恒为交易日 → shift(1) 不双滞后（交易日 T → shift(1) 后 T+1 可见，正确）。
  - 若含非交易日 → 同 insider 双滞后 bug，需改为 _available_date。

对照: 也核实 insider_trades.ann_date 非交易日占比（已知会发生，量化）。

只读，不写任何账本。
"""
from __future__ import annotations

import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
INSIDER_DB = r"<EXCLUDED_DATA_ROOT>\database\insider_trades.db"


def check(name, event_dates, trading_days_set, as_ymd8=False):
    """event_dates: list[str]; trading_days_set: set[str 'YYYY-MM-DD']。"""
    if as_ymd8:
        norm = [d[:4] + "-" + d[4:6] + "-" + d[6:8] if len(d) == 8 else d for d in event_dates]
    else:
        norm = list(event_dates)
    norm = [d for d in norm if d and d[:4].isdigit()]
    n = len(norm)
    if n == 0:
        print(f"[{name}] 无事件", flush=True)
        return
    non_trading = [d for d in norm if d not in trading_days_set]
    n_nt = len(non_trading)
    # 非交易日里再分: 周末(周六/周日) vs 工作日节假日
    def dow(d):
        try:
            return pd.Timestamp(d).dayofweek  # 0=Mon ... 6=Sun
        except Exception:
            return None
    weekend = [d for d in non_trading if dow(d) in (5, 6)]
    holiday = [d for d in non_trading if dow(d) not in (5, 6) and dow(d) is not None]
    print(f"[{name}] 事件日总数={n}  非交易日={n_nt} ({n_nt/n:.4%})  "
          f"其中周末={len(weekend)} 工作日节假日={len(holiday)}", flush=True)
    if non_trading:
        # 抽样打印前 5 个非交易日
        sample = sorted(set(non_trading))[:5]
        print(f"   样例非交易日: {sample}", flush=True)


def main():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")

    # 交易日全集 = stock_daily_qfq 的 distinct date（与 _load_qfq 的 trading_dates 同源）
    trading_days = pd.read_sql_query(
        "SELECT DISTINCT date FROM stock_daily_qfq ORDER BY date", c)["date"].tolist()
    tds = set(trading_days)
    print(f"交易日全集 {len(tds)} 天 ({trading_days[0]} ~ {trading_days[-1]})", flush=True)

    # 1. 龙虎榜机构席位 (dt_inst_net 的 inst_net)
    dt = pd.read_sql_query(
        "SELECT DISTINCT date FROM dragon_tiger_seat WHERE seat_type='机构'", c)["date"].tolist()
    check("dragon_tiger_seat(龙虎榜, dt_inst_net 分子)", dt, tds)

    # 2. 大宗交易 (block_premium / block_inst_net)
    bt = pd.read_sql_query(
        "SELECT DISTINCT date FROM block_trades WHERE premium_ratio IS NOT NULL AND deal_amt>0 "
        "AND substr(code,1,1) IN ('0','3','6')", c)["date"].tolist()
    check("block_trades(大宗, block_* 分子分母)", bt, tds)

    c.close()

    # 3. 增减持 (insider_net, ann_date YYYYMMDD)
    if not __import__("os").path.exists(INSIDER_DB):
        print("[insider_trades] 库不存在", flush=True)
        return
    ic = sqlite3.connect(INSIDER_DB)
    ic.execute("PRAGMA busy_timeout=5000")
    ann = pd.read_sql_query(
        "SELECT DISTINCT ann_date FROM insider_trades WHERE change_ratio IS NOT NULL", ic)["ann_date"].tolist()
    ic.close()
    check("insider_trades(增减持, ann_date)", ann, tds, as_ymd8=True)


if __name__ == "__main__":
    main()
