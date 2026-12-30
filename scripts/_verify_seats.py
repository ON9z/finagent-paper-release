# -*- coding: utf-8 -*-
"""验证: 龙虎榜席位采集 + 分类。"""
import ast, sys, sqlite3
sys.path.insert(0, r"C:/Users/<USER>\finagent")
OUT = r"C:/Users/<USER>\finagent\scripts\_verify_seats_out.txt"
L = []
def p(s=""):
    L.append(str(s))

try:
    ast.parse(open(r"C:/Users/<USER>\finagent\src\data\market\dragon_tiger.py", encoding="utf-8").read())
    p("语法OK: dragon_tiger.py")
except SyntaxError as e:
    p(f"语法错误: {e}")

from src.data.market.dragon_tiger import fetch_dragon_tiger_seats, _classify_seat

p("\n席位分类单测:")
for nm in ["机构专用", "深股通专用", "沪股通专用", "东方财富证券拉萨团结路第二证券营业部", "中信证券上海分公司"]:
    p(f"  {nm} -> {_classify_seat(nm)}")

p("\n实际抓取 2026-08-24 席位...")
try:
    n = fetch_dragon_tiger_seats("2026-08-24")
    p(f"落库 {n} 条")
except Exception as e:
    import traceback
    p(f"抓取失败: {e}")
    p(traceback.format_exc())

# 查库验证
c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
p("\nseat_type 分布:")
for r in c.execute("SELECT seat_type, COUNT(*) FROM dragon_tiger_seat WHERE date='2026-08-24' GROUP BY seat_type ORDER BY 2 DESC").fetchall():
    p(f"  {r[0]}: {r[1]}")
p("\n样本(机构/拉萨 各取2条):")
for r in c.execute("SELECT code, name, seat_name, seat_type, buy, sell, net FROM dragon_tiger_seat WHERE date='2026-08-24' AND seat_type IN ('机构','拉萨天团','沪深股通') LIMIT 8").fetchall():
    p(f"  {r[0]} {r[1]} [{r[3]}] {r[2]} 买{r[4]} 卖{r[5]} 净{r[6]}")
c.close()

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(L))
print("done")
