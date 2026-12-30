"""数据墙新维度可得性探针(spike, throwaway)。只探测不上手采集。
股东户数/回购/股权质押/北向持股 四个维度, 各端点 try/except 独立。TUSHARE_TOKEN 绝不打印。
"""
from __future__ import annotations
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.utils.env_boot import load_env_for
load_env_for(__file__)
import tushare as ts

token = os.getenv("TUSHARE_TOKEN", "")
if not token:
    print("[probe] no TUSHARE_TOKEN"); sys.exit(1)
ts.set_token(token)
pro = ts.pro_api()


def probe(name, fn):
    try:
        df = fn()
        if df is None or df.empty:
            print(f"[{name}] 空(可能权限不足或无数据)\n")
            return
        # 找日期列
        datecol = next((c for c in ("end_date", "ann_date", "trade_date") if c in df.columns), None)
        rng = ""
        if datecol:
            vals = sorted(df[datecol].astype(str).unique())
            rng = f"{vals[0]} ~ {vals[-1]} ({len(vals)} 个值)"
        print(f"[{name}] rows={len(df)} cols={list(df.columns)}")
        if rng:
            print(f"  日期: {rng}")
        print("  样例:")
        print(df.head(3).to_string()[:500])
        print()
    except Exception as e:
        print(f"[{name}] ERROR: {str(e)[:200]}\n")


# 股东户数(筹码集中度) — 需具体 ts_code, 历史段 + 近期段各试
probe("stk_holdernumber 000001.SZ 2020-2025",
      lambda: pro.stk_holdernumber(ts_code="000001.SZ", start_date="20200101", end_date="20250901"))
probe("stk_holdernumber 600519.SH 近2年",
      lambda: pro.stk_holdernumber(ts_code="600519.SH", start_date="20240101", end_date="20250901"))
# 回购
probe("repurchase 2024-08 单日",
      lambda: pro.repurchase(ann_date="20240801"))
# 股权质押统计
probe("pledge_stat 000001.SZ",
      lambda: pro.pledge_stat(ts_code="000001.SZ"))
# 股权质押明细
probe("pledge_detail 000001.SZ",
      lambda: pro.pledge_detail(ts_code="000001.SZ"))
# 北向: 港股通持股(南向) vs 陆股通(北向) — 陆股通个股明细 2024-08 后停发
probe("hk_hold(南向港股通持股) 000001.SZ?",
      lambda: pro.hk_hold(trade_date="20240801"))
# 北向资金每日(非个股持仓)
probe("moneyflow_hsgt(北向资金流) 2024-08",
      lambda: pro.moneyflow_hsgt(start_date="20240801", end_date="20240805"))
