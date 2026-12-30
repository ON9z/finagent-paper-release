import sys; sys.path.insert(0, ".")
from src.data.unlock_fetcher import UnlockFetcher

uf = UnlockFetcher()
upcoming = uf.get_upcoming(days=14)
print(f"未来14天限售解禁: {len(upcoming)} 只")
for r in upcoming[:10]:
    print(f"  {r['symbol']} {r['free_date']}: 解禁市值{r['market_cap']/1e8:.1f}亿 类型{r['free_type']}")

# 检查当前持仓风险
import sqlite3
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
held = [r[0] for r in c.execute("SELECT DISTINCT symbol FROM sim_positions WHERE total_qty>0")]
c.close()
risks = uf.check_portfolio_risk(held, days=14)
print(f"\n持仓解禁风险: {len(risks)} 只")
for r in risks:
    print(f"  ⚠️ {r['symbol']} {r['free_date']}: 解禁{r['market_cap']/1e8:.1f}亿")
