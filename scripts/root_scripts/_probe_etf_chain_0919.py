"""只读探针: 实测 ETF 各源耗时/覆盖率。不写库, 不改源码。

用法: python _probe_etf_chain_0919.py
"""
from __future__ import annotations

import sys
import time
import traceback

sys.path.insert(0, r"C:/Users/<USER>\finagent")

SAMPLES = [
    ("510300", "live", "沪ETF 沪深300"),
    ("510050", "live", "沪ETF 上证50"),
    ("588000", "live", "沪科创ETF"),
    ("159915", "live", "深ETF 创业板"),
    ("510331", "delisted_0row", "退市ETF 0行"),
    ("510361", "delisted_0row", "退市ETF 0行"),
    ("510860", "delisted_hasrows", "退市ETF 有行"),
    ("159846", "delisted_hasrows", "退市ETF 有行"),
]

D1, D2 = "20260918", "20260918"
FULL_START = "20160101"


def timed(fn):
    t0 = time.perf_counter()
    try:
        df = fn()
        n = 0 if df is None else len(df)
        return n, round(time.perf_counter() - t0, 2), None
    except Exception as e:  # noqa: BLE001
        return -1, round(time.perf_counter() - t0, 2), f"{type(e).__name__}: {e}"


def main() -> None:
    from src.data.sources.sina_client import SinaClient

    sc = SinaClient(cache_enabled=False, rate_limit_per_minute=60)

    from src.data.sources.tencent_client import get_stock_daily as tencent_daily
    from src.data.sources.zzshare_client import get_stock_daily as zzshare_daily

    print(f"=== 单日取数 {D1}..{D2} (生产形态) ===")
    hdr = f"{'code':8} {'kind':16} {'sina_native':>22} {'ak_etf_sina':>22} {'tencent':>18} {'zzshare':>18}"
    print(hdr)
    for code, kind, _note in SAMPLES:
        a = timed(lambda c=code: sc._fetch_sina_kline(c, D1, D2))
        b = timed(lambda c=code: sc._fetch_daily_etf_sina(c, D1, D2))
        c_ = timed(lambda c=code: tencent_daily(c, D1, D2))
        d_ = timed(lambda c=code: zzshare_daily(c, D1, D2))
        print(f"{code:8} {kind:16} "
              f"{a[0]:>6}行/{a[1]:>6}s/{str(a[2])[:7]:7} "
              f"{b[0]:>6}行/{b[1]:>6}s/{str(b[2])[:7]:7} "
              f"{c_[0]:>5}行/{c_[1]:>5}s "
              f"{d_[0]:>5}行/{d_[1]:>5}s")

    print()
    print(f"=== 全历史取数 {FULL_START}..{D2} (回补形态: sina datalen=500 截断检验) ===")
    for code, kind, _note in SAMPLES[:4] + SAMPLES[4:6]:
        a = timed(lambda c=code: sc._fetch_sina_kline(c, FULL_START, D2))
        b = timed(lambda c=code: sc._fetch_daily_etf_sina(c, FULL_START, D2))
        print(f"{code:8} {kind:16} sina_native={a[0]:>6}行/{a[1]:>6}s  ak_etf_sina={b[0]:>6}行/{b[1]:>6}s")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
