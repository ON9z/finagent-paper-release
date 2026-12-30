"""09-06 回补红利低波指数 2016-2017 历史(index_daily), 供估值择时(股息率分位)用。

铁律: tushare trade_date 是 YYYYMMDD, index_daily.date 是 YYYY-MM-DD(日期口径不一致坑)。
只回补 2016-2017(2018+ 已有), INSERT OR IGNORE 防重(UNIQUE(code,date))。
"""
import os
import sqlite3

from src.utils.env_boot import load_env_for

load_env_for(__file__)
import tushare as ts

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main():
    ts.set_token(os.getenv("TUSHARE_TOKEN", ""))
    pro = ts.pro_api()
    c = sqlite3.connect(DB)
    cur = c.cursor()
    total = 0
    for code in ["H30269", "H20269"]:
        df = pro.index_daily(ts_code=code + ".CSI", start_date="20160101", end_date="20171231")
        if df is None or len(df) == 0:
            print(f"{code}: 无数据")
            continue
        rows = []
        for _, r in df.iterrows():
            d = f"{r['trade_date'][:4]}-{r['trade_date'][4:6]}-{r['trade_date'][6:8]}"
            rows.append((code, d, None, None, None, r["close"], r["pre_close"],
                         r["vol"], r["amount"], r["pct_chg"], None, None))
        cur.executemany(
            "INSERT OR IGNORE INTO index_daily"
            "(code,date,open,high,low,close,pre_close,volume,amount,change_pct,pe,pb) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        print(f"{code}: {len(df)} 行")
        total += len(df)
    c.commit()
    # 验证: 现在 index_daily 里两 code 的日期范围
    for code in ["H30269", "H20269"]:
        cur.execute("SELECT MIN(date), MAX(date), COUNT(*) FROM index_daily WHERE code=?", (code,))
        print(f"验证 {code}: {cur.fetchone()}")
    c.close()
    print(f"commit 完成, 共 {total} 行")


if __name__ == "__main__":
    main()
