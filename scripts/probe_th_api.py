"""一次性探活脚本: 逐端点验证同花顺 Financial-API 返回真实数据(限频, 别被封)。"""
from __future__ import annotations

import time

from src.data.sources.th_finance_client import THFinanceClient, THApiError

c = THFinanceClient()
print(f"api_key_configured={c.api_key_configured}", flush=True)


def probe(label: str, fn):
    t0 = time.time()
    try:
        data = fn()
        dt = time.time() - t0
        if isinstance(data, dict):
            keys = list(data.keys())[:12]
            n = len(data.get("item", [])) if isinstance(data.get("item"), list) else "?"
            print(f"[OK] {label}: {dt:.2f}s keys={keys} item_len={n}", flush=True)
        elif isinstance(data, list):
            print(f"[OK] {label}: {dt:.2f}s list_len={len(data)}", flush=True)
        else:
            print(f"[OK] {label}: {dt:.2f}s type={type(data).__name__}", flush=True)
        return data
    except THApiError as e:
        print(f"[ERR] {label}: {dt:.2f}s {str(e)[:200]}", flush=True)
        return None


# 1. 复权事件流(茅台, 已知 30 事件)
r = probe("adjustment_factors(600519)", lambda: c.adjustment_factors("600519.SH"))
if r and r.get("item"):
    it = r["item"][:2]
    print("   sample:", it, flush=True)
time.sleep(1)

# 2. 集合竞价快照(凌晨市场关闭, 可能空; 看形状)
r = probe("auction_snapshot([600519,000001])", lambda: c.auction_snapshot(["600519.SH", "000001.SZ"]))
if r and r.get("item"):
    print("   sample:", r["item"][:1], flush=True)
time.sleep(1)

# 3. 涨停池
r = probe("limit_up_pool", lambda: c.limit_up_pool(size=5))
if r and r.get("item"):
    print("   sample:", r["item"][:1], flush=True)
time.sleep(1)

# 4. 连板天梯
probe("limit_up_ladder", lambda: c.limit_up_ladder())
time.sleep(1)

# 5. 个股异动
probe("anomaly_list", lambda: c.anomaly_list())
time.sleep(1)

# 6. 龙虎榜
probe("dragon_tiger", lambda: c.dragon_tiger(board_type="all"))
time.sleep(1)

# 7. 估值快照
r = probe("valuation_snapshot([600519])", lambda: c.valuation_snapshot(["600519.SH"]))
if r and r.get("item"):
    print("   sample:", r["item"][:1], flush=True)
time.sleep(1)

# 8. 交易日历
r = probe("trading_days", lambda: c.trading_days())
if r:
    print("   type:", type(r).__name__, "len:", len(r) if isinstance(r, list) else r, flush=True)
time.sleep(1)

# 9. 全市场 Parquet 签名 URL(只取 URL 不下载)
r = probe("adjustment_factors_dump(url)", lambda: c.adjustment_factors_dump())
if r:
    print("   keys:", list(r.keys()) if isinstance(r, dict) else r, flush=True)
    if isinstance(r, dict) and "presigned_url" in r:
        print("   url_present=True expires_at=", r.get("presigned_url_expires_at"), flush=True)
time.sleep(1)

probe("daily_k_dump(url)", lambda: c.daily_k_dump())
time.sleep(1)

probe("daily_k_10d_dump(url)", lambda: c.daily_k_10d_dump())

print("DONE", flush=True)
