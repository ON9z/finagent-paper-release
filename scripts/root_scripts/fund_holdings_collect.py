"""基金季报重仓股采集 — 季度运行，采集头部基金经理重仓股。

数据源: AKShare 东财接口（fund_portfolio_hold_em）。
落库: fund_holdings 独立表。
用法:
    python fund_holdings_collect.py           # 采集当前年份
    python fund_holdings_collect.py 2026      # 采集指定年份
"""
import sys
from datetime import datetime

sys.path.insert(0, ".")
from src.data.market.fund_holdings import collect_all

if len(sys.argv) > 1:
    year = sys.argv[1]
else:
    # 智能年份: 1-3月采集上一年(3月底披露上年年报), 4-12月采集当年
    _now = datetime.now()
    year = str(_now.year - 1) if _now.month <= 3 else str(_now.year)

print(f"=== 基金季报重仓股采集 {datetime.now().strftime('%Y-%m-%d %H:%M')} (年份 {year}) ===")
total = collect_all(year)
print(f"\n累计落库 {total} 条基金持仓")
