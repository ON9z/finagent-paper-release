import sys, time
sys.path.insert(0, ".")

print("=== mootdx 隔离测试 ===")

# 1. 日线数据
print("\n[1] 日线数据 (get_k_data 600519 贵州茅台)")
try:
    from mootdx.quotes import Quotes
    client = Quotes.factory(market='std', bestip=True, timeout=15)
    t = time.time()
    df = client.get_k_data(code="600519", start_date="2026-07-01", end_date="2026-08-13")
    print(f"  耗时 {time.time()-t:.1f}s, 返回 {len(df)} 行")
    if len(df) > 0:
        print(df.tail(3).to_string())
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

# 2. 实时行情
print("\n[2] 实时行情 (quotes)")
try:
    t = time.time()
    q = client.quotes(symbol=["600519", "000001", "300750"])
    print(f"  耗时 {time.time()-t:.1f}s, 返回 {len(q) if q is not None else 0} 行")
    if q is not None and len(q) > 0:
        print(q.to_string())
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

# 3. 分钟线（offset 模式）
print("\n[3] 分钟线 (bars offset)")
try:
    t = time.time()
    bars = client.bars(symbol="600519", frequency=1, offset=10)
    print(f"  耗时 {time.time()-t:.1f}s, 返回 {len(bars) if bars is not None else 0} 行")
except Exception as e:
    print(f"  ERR: {type(e).__name__}: {e}")

print("\n完成")
