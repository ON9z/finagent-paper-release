"""手动运维脚本: 删除指定时间测试交易记录。⚠ 禁止接入调度(.bat/计划任务), 手动运行。"""
import os


def main():
    if os.environ.get("FINAGENT_SCHEDULED") == "1":
        raise SystemExit("⚠ 手动运维脚本, 禁止接入调度运行 (FINAGENT_SCHEDULED=1)")
    import sqlite3
    c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    # ⚠⚠ 2026-09-27 改（自查发现；账本 `67` 同族）：`executed_at`/`placed_at` 这一列**并存两种时间戳格式**
    #   （带 `T` 的 `.isoformat()` 与带空格的旧写法）⇒ ⛔ 原来那两条 `LIKE '… …%'` **只匹配空格形**，
    #   **带 `T` 的行会被静默漏删**（⚠ 而这是个 `DELETE` ⇒ 漏删**看不出来**）。
    #   ⭐ 把那个分隔符换成 SQL **单字符通配 `_`** ⇒ **两种格式都匹配**；⚠ **两个模式的范围（分钟 vs 十分钟）
    #   是有意不同的，⛔ 不统一**。
    cur = c.execute("DELETE FROM sim_trades WHERE executed_at LIKE '2026-08-10_15:14%'")
    print("trades deleted:", cur.rowcount)
    cur = c.execute("DELETE FROM sim_orders WHERE placed_at LIKE '2026-08-10_15:1%'")
    print("orders deleted:", cur.rowcount)
    c.commit(); c.close(); print("done")


if __name__ == "__main__":
    main()
