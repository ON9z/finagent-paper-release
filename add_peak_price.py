"""给 sim_positions 表加 peak_price 列(移动止盈用)。"""
import sqlite3


def main():

    c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    # 检查列是否存在
    cols = [r[1] for r in c.execute("PRAGMA table_info(sim_positions)").fetchall()]
    print(f"当前列: {cols}")
    if "peak_price" not in cols:
        c.execute("ALTER TABLE sim_positions ADD COLUMN peak_price REAL DEFAULT 0")
        c.commit()
        print("已加 peak_price 列")
    else:
        print("peak_price 列已存在")
    c.close()


if __name__ == "__main__":
    main()
