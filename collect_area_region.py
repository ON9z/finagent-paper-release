# -*- coding: utf-8 -*-
"""补全 stocks.area(注册地域, 32省市) — tushare stock_basic 单次拉取。

地域板块是用户 Part3「发散维度」里的新轴(此前 stocks 无 area 列, 只有 market=SH/SZ/BJ 交易所)。
用于地域轮动/区域政策 regime 回测。数据源 tushare(可达, 非限频), 非东财/同花顺(校园网封)。

用法: python collect_area_region.py
"""
import os, sqlite3, sys, time
sys.path.insert(0, '.')
from src.utils.env_boot import load_env_for
load_env_for(__file__)
import tushare as ts

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

def main():
    ts.set_token(os.getenv("TUSHARE_TOKEN", ""))
    pro = ts.pro_api()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")
    # 幂等加列
    cols = [r[1] for r in conn.execute("PRAGMA table_info(stocks)").fetchall()]
    if "area" not in cols:
        conn.execute("ALTER TABLE stocks ADD COLUMN area TEXT")
        conn.commit()
        print("已加列 stocks.area", flush=True)

    df = pro.stock_basic(list_status="L", fields="ts_code,name,area,market")
    code2area = {str(r['ts_code']).split('.')[0].zfill(6): r['area']
                 for _, r in df.iterrows() if r['area']}
    print(f"stock_basic L: {len(df)} 行, 有地域 {len(code2area)} 只", flush=True)

    updated = 0
    for code, area in code2area.items():
        cur = conn.execute("UPDATE stocks SET area=? WHERE code=?", (area, code))
        updated += cur.rowcount
    conn.commit()

    n = conn.execute("SELECT COUNT(*) FROM stocks WHERE area IS NOT NULL AND area != ''").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM stocks WHERE delist_date IS NULL").fetchone()[0]
    print(f"UPDATE 命中 {updated}, 在库存活股 {total} 只中 {n} 已有地域", flush=True)
    # 地域分布 top
    print("地域分布(top10):")
    for area, cnt in conn.execute(
        "SELECT area, COUNT(*) c FROM stocks WHERE area IS NOT NULL GROUP BY area ORDER BY c DESC LIMIT 10"):
        print(f"  {area}: {cnt}")
    conn.close()

if __name__ == "__main__":
    main()
