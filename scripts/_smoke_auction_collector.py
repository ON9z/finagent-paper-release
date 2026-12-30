# -*- coding: utf-8 -*-
"""冒烟测试: auction_collector 观察层落库端到端(用小宇宙 + 哨兵日期, 测完自清)。

不写真实日期(避免 9:30 正式采集被 INSERT OR IGNORE 遮蔽), 用 date="smoke" 哨兵键。
"""
import sqlite3
import sys


def main():

    sys.path.insert(0, ".")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    from src.agent import auction_collector as ac

    MD = ac.DB
    TABLE = ac.TABLE

    # 1. 宇宙: 数量 + thscode 格式
    uni = ac._universe()
    print(f"[1] universe={len(uni)} 前3={uni[:3]}", flush=True)
    assert uni and all("." in t for t in uni[:5]), "thscode 格式错误"

    # 2. 建表
    c = sqlite3.connect(MD)
    c.execute("PRAGMA busy_timeout=5000")
    c.executescript(ac.SCHEMA)
    c.commit()
    c.close()
    print("[2] schema 建表 OK", flush=True)

    # 3. 真实 API 采集(小宇宙 2 批, 哨兵日期)
    ac._universe = lambda: uni[:200]
    res = ac.collect("smoke")
    print(f"[3] collect(smoke): {res}", flush=True)

    # 4. 回读核对字段
    c = sqlite3.connect(MD)
    c.execute("PRAGMA busy_timeout=5000")
    rows = c.execute(
        f"SELECT date,thscode,name,auction_price,auction_pct,auction_volume_ratio,"
        f"auction_phase,data_status FROM {TABLE} WHERE date='smoke'").fetchall()
    print(f"[4] 落库行数={len(rows)}", flush=True)
    for r in rows[:3]:
        print("   ", r, flush=True)

    # 5. 自清
    c.execute(f"DELETE FROM {TABLE} WHERE date='smoke'")
    c.commit()
    left = c.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE date='smoke'").fetchone()[0]
    c.close()
    print(f"[5] 自清后残留={left}", flush=True)
    print("SMOKE_DONE", flush=True)


if __name__ == "__main__":
    main()
