import sys; sys.path.insert(0, ".")
from src.data.northbound_deal import fetch_northbound_deal
rows = fetch_northbound_deal(3)
print(f"北向成交总额 {len(rows)} 行:")
for r in rows[:9]:
    print(f"  {r['date']} {r['mutual_type']}: 成交额{r['deal_amt']/1e4:.0f}亿 活跃股={r['lead_stock_name']} 涨跌={r['lead_change_rate']}%")
