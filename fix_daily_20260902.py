"""一次性修复 2026-09-02 盘后数据采集(ps/pcf 回补占 market_data.db 写锁导致采集失败)。

根因: 今日 8:40–15:17 backfill_valuation_universe.py(ps/pcf) 每 50 只 commit 一次(~200s 锁窗),
把 web_server 盘后采集的 stock_daily/index/宇宙同步全堵死(日志大量 "database is locked")。
链式后果: stock_daily 今日仅 1 行 → collect_money_flow 成交额匹配率 0.0% → 18:30 重跑放弃。

按依赖顺序重跑(全部幂等, 可安全重跑):
  1. stock_daily + index_daily + 宇宙同步  (DailyPipeline.fetch_market_data, ~20min)
  2. valuation_daily  (collect_valuation.collect, 依赖 stock_daily 算活跃池 Top50)
  3. money_flow_daily (collect_money_flow.collect, 依赖 stock_daily 算成交额匹配率)

用法:
    python fix_daily_20260902.py
"""
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TODAY = date(2026, 9, 2)


def step1():
    from src.data.pipeline import DailyPipeline
    with DailyPipeline() as pl:
        r = pl.fetch_market_data(TODAY)
    print(f"[1/3] stock_daily+index 完成: stocks_daily={r.get('stocks_daily')} "
          f"indices={r.get('indices')} stocks_master={r.get('stocks_master')} "
          f"universe={r.get('universe')}", flush=True)


def step2():
    import collect_valuation
    collect_valuation.collect()
    print("[2/3] valuation 完成", flush=True)


def step3():
    import collect_money_flow
    collect_money_flow.collect()
    print("[3/3] money_flow 完成", flush=True)


if __name__ == "__main__":
    step1()
    step2()
    step3()
    print("ALL DONE", flush=True)
