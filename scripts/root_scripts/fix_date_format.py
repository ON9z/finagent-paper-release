"""统一日期格式: YYYYMMDD → YYYY-MM-DD (纯 UPDATE, 不删除数据)。

问题: stock_daily 表存在两种日期格式
  - '20260811' (无连字符, 旧代码)
  - '2026-08-11' (有连字符, 新代码)

方案: 用 UPDATE OR IGNORE 把无连字符日期转为有连字符。
  - 目标日期不存在 → 转换成功
  - 目标日期已存在(同code) → 保留已有的有连字符版本, 跳过
  - 不删除任何数据
"""

import sqlite3

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

def fix_dates():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=10000")

    # 1. 找出所有无连字符日期(8位纯数字)
    bad_dates = conn.execute(
        "SELECT DISTINCT date FROM stock_daily WHERE date NOT LIKE '%-%'"
    ).fetchall()
    print(f"发现 {len(bad_dates)} 个无连字符日期")

    # 2. 逐个转换
    converted = 0
    skipped = 0
    for (bad,) in bad_dates:
        try:
            # 统一转字符串处理(int 或 str 都可能)
            bad_str = str(bad)
            # YYYYMMDD → YYYY-MM-DD
            if len(bad_str) == 8 and bad_str.isdigit():
                good = f"{bad_str[:4]}-{bad_str[4:6]}-{bad_str[6:8]}"

                # UPDATE OR IGNORE: 冲突时跳过(保留已有有连字符数据)
                cur = conn.execute(
                    "UPDATE OR IGNORE stock_daily SET date=? WHERE date=?",
                    (good, bad)
                )
                changed = cur.rowcount
                if changed > 0:
                    converted += 1
                    print(f"  {bad_str} → {good} (转换 {changed} 行)")
                else:
                    skipped += 1
            else:
                skipped += 1
        except Exception as e:
            print(f"  {bad} 处理失败: {e}")

    conn.commit()

    # 3. 验证
    print("\n=== 修复后 ===")
    bad_remaining = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE date NOT LIKE '%-%'"
    ).fetchone()[0]
    print(f"剩余无连字符日期: {bad_remaining} 行")

    dates = conn.execute(
        "SELECT date, COUNT(DISTINCT code) FROM stock_daily WHERE close>0 "
        "GROUP BY date ORDER BY date DESC LIMIT 10"
    ).fetchall()
    print("\n最近10个日期(股票数):")
    for d, cnt in dates:
        print(f"  {d}: {cnt} 只")

    conn.close()
    return converted, skipped

if __name__ == "__main__":
    print("=== 日期格式统一 (非破坏性) ===\n")
    converted, skipped = fix_dates()
    print(f"\n完成: 转换 {converted} 个日期, 跳过 {skipped} 个")
