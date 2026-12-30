"""只读探针 2: 候选备用源实测(itick fund / 东财 fund_etf_hist_em / mairui)。
不打印任何 token/licence, 只打印结果与耗时。
"""
from __future__ import annotations

import sys
import time
import traceback

sys.path.insert(0, r"C:/Users/<USER>\finagent")


def timed(fn):
    t0 = time.perf_counter()
    try:
        r = fn()
        n = len(r) if hasattr(r, "__len__") else (0 if r is None else 1)
        return n, round(time.perf_counter() - t0, 2), None
    except Exception as e:  # noqa: BLE001
        return -1, round(time.perf_counter() - t0, 2), f"{type(e).__name__}: {e}"


def probe_eastmoney() -> None:
    print("=== 东财 fund_etf_hist_em (akshare) ===")
    import akshare as ak
    for code in ("510300", "159915"):
        n, s, err = timed(lambda c=code: ak.fund_etf_hist_em(
            symbol=c, period="daily", start_date="20260801", end_date="20260918", adjust=""))
        print(f"  {code}: {n}行 {s}s {str(err)[:70]}")
        time.sleep(1)


def probe_itick() -> None:
    print("=== itick fund 产品 (ETF 覆盖?) ===")
    from src.data.sources import itick_client as it
    n, s, err = timed(lambda: it.symbol_list("fund", region="cn"))
    print(f"  symbol/list type=fund region=cn: {n}条 {s}s {str(err)[:70]}")
    if err:
        n, s, err = timed(lambda: it.symbol_list("fund"))
        print(f"  symbol/list type=fund (无region): {n}条 {s}s {str(err)[:70]}")
    for code in ("510300", "159915"):
        n, s, err = timed(lambda c=code: it.kline("fund", "cn", c, limit=10))
        print(f"  kline fund/cn/{code}: {n}根 {s}s {str(err)[:70]}")
    n, s, err = timed(lambda: it.klines("fund", "cn", ["510300", "510050", "588000", "159915"], limit=10))
    print(f"  klines 批量4只: {n}键 {s}s {str(err)[:70]}")


def probe_baostock() -> None:
    print("=== baostock (周六 12:xx 是否可用) ===")
    from src.data.sources.baostock_client import get_stock_daily
    for code in ("510300", "159915"):
        n, s, err = timed(lambda c=code: get_stock_daily(c, "20260918", "20260918"))
        print(f"  {code}: {n}行 {s}s {str(err)[:70]}")


if __name__ == "__main__":
    for fn in (probe_eastmoney, probe_itick, probe_baostock):
        try:
            fn()
        except Exception:
            traceback.print_exc()
        print()
