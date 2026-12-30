"""检查所有用到行业分类的股票池，找出"待分类"的股票。"""
import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# SinaLearner 采样池(learn_market_movers 的 sample)
sina_sample = [
    "000001","600519","000858","300750","601318","600036","000333","002415",
    "601012","600809","000651","603259","300059","688981","601166","000002",
    "600276","601888","002594","300015","000568","600887","300124","600030",
    "000063","002230","601398","600900","000725","300274","600585","000338",
    "002142","601857","600031","000792","600104","002049","300408","600745",
    "000977","601899","600489","000630","002371","300782","002460","600438",
]

conn = sqlite3.connect(DB)

print("=== SinaLearner 采样池行业分类 ===")
unclassified = []
for code in sina_sample:
    r = conn.execute(
        "SELECT name, industry_sw_l1 FROM stocks WHERE code=?", (code,)
    ).fetchone()
    if r:
        ind = r[1] or "NULL"
        flag = "⚠️ 待分类" if (not ind or ind == "待分类") else "✅"
        if not ind or ind == "待分类":
            unclassified.append(code)
        print(f"  {code} {r[0] or '?'}: {ind} {flag}")
    else:
        print(f"  {code} 未找到")

print(f"\n待分类: {len(unclassified)} 只 → {unclassified}")

# 活跃持仓的行业分类
print("\n=== 活跃持仓行业分类 ===")
pos = conn.execute("""
    SELECT DISTINCT p.symbol, s.name, s.industry_sw_l1
    FROM sim_positions p LEFT JOIN stocks s ON s.code=p.symbol
    WHERE p.total_qty>0
""").fetchall()
for sym, name, ind in pos:
    flag = "✅" if (ind and ind != "待分类") else "⚠️待分类"
    print(f"  {sym} {name or '?'}: {ind or 'NULL'} {flag}")

conn.close()
