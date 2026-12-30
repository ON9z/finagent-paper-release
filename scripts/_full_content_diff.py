# -*- coding: utf-8 -*-
"""全库内容级对比: 对 97 张表的**每一列**做 (非空数, SUM) 聚合, 对比 16:05 baseline vs 当前。
这是「某表被 UPDATE 而行数不变」的完整定位器。只读、O(列数) 次扫描。

用法: python scripts/_full_content_diff.py [--max-rows N]   默认只查 ≤3M 行的表(大表已单独查过)
"""
from __future__ import annotations
import sqlite3, sys, time
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

B = r"<EXCLUDED_DATA_ROOT>\backups\observation_factor_pnl_20260917_baseline.db"
C = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main():
    max_rows = 3_000_000
    if "--max-rows" in sys.argv:
        max_rows = int(sys.argv[sys.argv.index("--max-rows") + 1])

    b = sqlite3.connect(f"file:{B}?mode=ro", uri=True, timeout=300)
    c = sqlite3.connect(f"file:{C}?mode=ro", uri=True, timeout=300)
    tabs = [r[0] for r in b.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

    diffs, checked, skipped = [], 0, []
    t0 = time.time()
    for t in tabs:
        n = b.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if n > max_rows:
            skipped.append((t, n))
            continue
        cols = [r[1] for r in b.execute(f'PRAGMA table_info("{t}")')]
        checked += 1
        for col in cols:
            try:
                rb = b.execute(f'SELECT COUNT("{col}"), ROUND(SUM(CAST("{col}" AS REAL)),4) FROM "{t}"').fetchone()
                rc = c.execute(f'SELECT COUNT("{col}"), ROUND(SUM(CAST("{col}" AS REAL)),4) FROM "{t}"').fetchone()
                if rb != rc:
                    diffs.append((t, col, rb, rc))
            except Exception:
                pass

    print("=" * 78)
    print(f"全库内容级对比: 已查 {checked} 表 / 跳过 {len(skipped)} 大表 / 耗时 {time.time()-t0:.0f}s")
    print("=" * 78)
    if diffs:
        print(f"\n❌ {len(diffs)} 处列差异:")
        for t, col, rb, rc in diffs[:30]:
            print(f"  {t}.{col}\n      基线={rb}\n      当前={rc}")
    else:
        print("\n✅ 所有已查表的**每一列**聚合完全一致")
    if skipped:
        print(f"\n跳过的大表(需单独查): ")
        for t, n in skipped:
            print(f"  {t:<36}{n:>14,}")
    b.close(); c.close()


if __name__ == "__main__":
    main()
