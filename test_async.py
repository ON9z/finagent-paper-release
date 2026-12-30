import sys; sys.path.insert(0, ".")
from src.simulation.async_orders import AsyncOrderManager

aom = AsyncOrderManager()
print(f"初始 pending: {aom.get_pending_stats()}")

# 1. 挂限价单(动态限价)
oid1 = aom.place_limit_order("600519", 100, 1700.0, "main_paper", confidence=0.85)
print(f"限价单: {oid1}")

# 2. 挂分批单(拆3笔)
oids = aom.place_batch_orders("000858", 300, "main_paper")
print(f"分批单: {oids}")

# 3. 挂验证单(次日止损)
oid2 = aom.place_verify_order("600036", 200, 40.0, "main_paper")
print(f"验证单: {oid2}")

print(f"\n挂单后 pending: {aom.get_pending_stats()}")

# 4. 撮合(现在盘后, 应该不撮合)
result = aom.process_pending_auto()
print(f"盘后撮合: {result} (应为0, 盘后不交易)")

# 检查订单状态
import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
rows = c.execute("SELECT id, symbol, direction, order_type, status, quantity, limit_price FROM pending_orders ORDER BY id").fetchall()
for r in rows:
    print(f"  订单{r[0]}: {r[1]} {r[2]} {r[3]} {r[4]} qty={r[5]} limit={r[6]}")
c.close()
