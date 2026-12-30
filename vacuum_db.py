"""VACUUM 数据库，回收删除后的空间。

用法:
    python vacuum_db.py           # VACUUM minute_bars.db + market_data.db
    python vacuum_db.py --stats   # 只看大小，不 VACUUM
"""

import os, sqlite3, sys
from pathlib import Path

DBS = {
    "minute_bars.db": r"<EXCLUDED_DATA_ROOT>\minute_bars.db",
    "market_data.db": r"<EXCLUDED_DATA_ROOT>\database\market_data.db",
    # ⚠ 2026-09-19 订正（A2）：原指仓库根目录下那个 **139 KB 陈旧死文件**；
    #   活库在 `<EXCLUDED_DATA_ROOT>\database\`（1.5 MB，见 src/agent/memory.py:200）。
    #   原来每周 VACUUM 都作用在死文件上 ⇒ 活库从不回收空间，而死文件被反复处理。
    "agent_memory.db": r"<EXCLUDED_DATA_ROOT>\database\agent_memory.db",
}

def db_size(path: str) -> float:
    if os.path.exists(path):
        return os.path.getsize(path) / 1024 / 1024
    return 0

def vacuum(path: str, name: str):
    before = db_size(path)
    print(f"\n{name}: {before:.1f} MB")
    try:
        conn = sqlite3.connect(path)
        # ⚠ #130（2026-09-19 修）：**没有 busy_timeout** ⇒ 只要 `web_server` 在跑
        #   （它常年持有 market_data.db），`VACUUM` 立刻抛 "database is locked" ⇒
        #   被下面的 except 打成「跳过」⇒ **每周 VACUUM 实际上从未生效**，
        #   而它看起来「跑了」（有输出、有打印）。⇒ 给 30s 等待，让它真等到空窗。
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("VACUUM")
        conn.close()
        after = db_size(path)
        saved = before - after
        print(f"  → {after:.1f} MB (回收 {saved:.1f} MB, {saved/before*100:.0f}%)" if before > 0 else "  → done")
    except sqlite3.OperationalError as e:
        if "locked" in str(e).lower():
            print(f"  ⚠️ 数据库被占用，跳过 (web_server运行中?)")
        else:
            print(f"  ⚠️ {e}")
    except Exception as e:
        print(f"  ❌ {e}")

if __name__ == "__main__":
    if "--stats" in sys.argv:
        print("=== DB 大小 ===")
        for name, path in DBS.items():
            print(f"  {name}: {db_size(path):.1f} MB")
    else:
        print("=== VACUUM ===")
        for name, path in DBS.items():
            if os.path.exists(path):
                vacuum(path, name)
        print("\n完成")
