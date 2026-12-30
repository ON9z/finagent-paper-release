"""检查日线覆盖情况 + 验证重复数据。"""
import sqlite3

conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

# 1. 残留的无连字符日期
bad = conn.execute(
    "SELECT date, COUNT(*) FROM stock_daily WHERE date NOT LIKE '%-%' GROUP BY date"
).fetchall()
print("=== 残留无连字符日期 ===")
for d, cnt in bad:
    print(f"  {d}: {cnt} 行")

# 2. 验证: 残留的 20260811 是否与 2026-08-11 重复
if bad:
    for bad_date, _ in bad:
        bad_str = str(bad_date)
        good_date = f"{bad_str[:4]}-{bad_str[4:6]}-{bad_str[6:8]}"
        # 残留的code
        bad_codes = set(r[0] for r in conn.execute(
            "SELECT code FROM stock_daily WHERE date=?", (bad_date,)
        ).fetchall())
        # 目标日期的code
        good_codes = set(r[0] for r in conn.execute(
            "SELECT code FROM stock_daily WHERE date=?", (good_date,)
        ).fetchall())
        overlap = bad_codes & good_codes
        print(f"\n  {bad_date} vs {good_date}:")
        print(f"    残留: {len(bad_codes)} 只, 目标: {len(good_codes)} 只, 重叠: {len(overlap)} 只")
        if overlap:
            # 对比重叠股票的数据是否一致
            sample = list(overlap)[:3]
            for code in sample:
                bad_row = conn.execute(
                    "SELECT close, volume FROM stock_daily WHERE date=? AND code=?", (bad_date, code)
                ).fetchone()
                good_row = conn.execute(
                    "SELECT close, volume FROM stock_daily WHERE date=? AND code=?", (good_date, code)
                ).fetchone()
                print(f"    {code}: 残留close={bad_row[0]} vs 目标close={good_row[0]} {'✅一致' if bad_row==good_row else '⚠️不一致'}")

# 3. 日线覆盖总览
print("\n=== 日线覆盖总览 ===")
total_dates = conn.execute(
    "SELECT COUNT(DISTINCT date) FROM stock_daily WHERE close>0"
).fetchone()[0]
total_stocks = conn.execute(
    "SELECT COUNT(DISTINCT code) FROM stock_daily WHERE close>0"
).fetchone()[0]
master = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
print(f"  日期数: {total_dates}")
print(f"  股票数: {total_stocks}/{master} ({total_stocks/master*100:.0f}%)")

# 4. 最近完整日期
print("\n=== 最近日期覆盖 ===")
recent = conn.execute(
    "SELECT date, COUNT(DISTINCT code) FROM stock_daily WHERE close>0 "
    "GROUP BY date ORDER BY date DESC LIMIT 8"
).fetchall()
for d, cnt in recent:
    pct = cnt/master*100
    print(f"  {d}: {cnt} 只 ({pct:.0f}%)")

conn.close()
