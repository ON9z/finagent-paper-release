import sys; sys.path.insert(0, ".")
from src.agent.sina_learner import SinaLearner

sl = SinaLearner(cache_enabled=False)
movers = sl.learn_market_movers()
print("=== 板块检测验证 ===")
for ins in movers.get("insights", []):
    print(f"  {ins}")

# 检查 cached_stock_pool 的行业分类（举一反三）
import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
pool = [r[0] for r in c.execute(
    "SELECT code FROM stock_daily WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
    "AND close>0 AND amount>10000000 AND code NOT LIKE '1%' AND code NOT LIKE '5%' "
    "AND code NOT LIKE '92%' "
    "AND code NOT LIKE '8%' ORDER BY amount DESC LIMIT 50").fetchall()]
unclassified = []
for code in pool:
    r = c.execute("SELECT industry_sw_l1 FROM stocks WHERE code=?", (code,)).fetchone()
    if not r or not r[0] or r[0] == "待分类":
        unclassified.append(code)
print(f"\n活跃股票池(Top50)待分类: {len(unclassified)} 只")
if unclassified:
    print(f"  {unclassified}")
c.close()
