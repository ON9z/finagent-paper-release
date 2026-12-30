"""补全 stocks 表的申万一级行业分类。

从 akshare 获取 31 个申万一级行业的成分股, UPDATE stocks.industry_sw_l1。
此前 98.5% 股票为「待分类」(industry_sw_l1 缺失), 补全后可供知识图谱/行业轮动/筛选使用。

用法:
    python collect_industry.py
"""
import sqlite3
import sys
import time

sys.path.insert(0, '.')

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def collect():
    import akshare as ak
    print(f"=== 行业分类补全 {time.strftime('%H:%M:%S')} ===")

    # 1. 申万一级行业列表
    sw = ak.sw_index_first_info()
    print(f"获取 {len(sw)} 个申万一级行业")

    # 2. 每个行业的成分股
    code_map = {}
    for _, row in sw.iterrows():
        sw_code = str(row['行业代码']).split('.')[0]
        name = row['行业名称']
        try:
            cons = ak.index_component_sw(symbol=sw_code)
            for _, c in cons.iterrows():
                stock_code = str(c['证券代码']).zfill(6)
                code_map[stock_code] = name
            print(f"  {name}: {len(cons)} 只")
            time.sleep(0.5)
        except Exception as e:
            print(f"  {name} 失败: {e}")

    # 3. UPDATE stocks
    conn = sqlite3.connect(DB)
    for code, industry in code_map.items():
        conn.execute("UPDATE stocks SET industry_sw_l1=? WHERE code=?", (industry, code))
    conn.commit()
    # 统计
    classified = conn.execute(
        "SELECT COUNT(*) FROM stocks WHERE industry_sw_l1 IS NOT NULL AND industry_sw_l1 != '待分类'").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    conn.close()
    print(f"\n完成: 补全 {len(code_map)} 只, 现有分类 {classified}/{total} 只")


if __name__ == '__main__':
    collect()
