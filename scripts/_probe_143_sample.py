# -*- coding: utf-8 -*-
"""#143 抽样: `_2018_adj` / `_adj` 独有 (code,date) 是**退市股**还是**在市股主表缺口**？

判据（用户 2026-09-17 追问 #2）:
  退市股 → 主表本就不该有 → 这些独有对无价值 → 可删
  在市股 → 主表缺口 → 不可删（复权因子是补缺的依据）

用法: python scripts/_probe_143_sample.py
"""
from __future__ import annotations

import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main() -> None:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=600)
    for t in ("stock_daily_qfq_2018_adj", "stock_daily_qfq_adj"):
        print("=" * 78)
        print(f"表 {t}")
        uniq = c.execute(f"""
            SELECT DISTINCT substr(ts_code,1,instr(ts_code,'.')-1) AS code, date
            FROM "{t}"
            EXCEPT
            SELECT DISTINCT code, date FROM stock_daily_qfq
        """).fetchall()
        print(f"  独有 (code,date) 对 = {len(uniq):,}")
        print(f"  涉及不同 code = {len({u[0] for u in uniq}):,}")
        print(f"  日期范围 = {min(u[1] for u in uniq)} .. {max(u[1] for u in uniq)}")

        # 抽样 10 个 code
        sample_codes = sorted({u[0] for u in uniq})[:10]
        print(f"\n  抽样 10 个 code 的上市状态:")
        print(f"    {'code':<10}{'在 stocks?':<12}{'name':<16}{'delist_date':<14}{'该股独有对数':>12}")
        n_delist = n_active = n_missing = 0
        for code in sample_codes:
            row = c.execute(
                "SELECT name, delist_date FROM stocks WHERE code=?", (code,)).fetchone()
            cnt = sum(1 for u in uniq if u[0] == code)
            if row is None:
                n_missing += 1
                print(f"    {code:<10}{'❌ 无':<12}{'-':<16}{'-':<14}{cnt:>12}")
            else:
                name, dd = row
                dd = dd or ""
                if dd:
                    n_delist += 1
                else:
                    n_active += 1
                print(f"    {code:<10}{'✓':<12}{str(name)[:14]:<16}{str(dd)[:12]:<14}{cnt:>12}")
        print(f"\n  ⇒ 抽样 10 只: 退市={n_delist} 在市={n_active} 不在 stocks={n_missing}")

        # 全量: 独有对里退市 vs 在市
        codes = {u[0] for u in uniq}
        st = dict(c.execute("SELECT code, delist_date FROM stocks").fetchall())
        dl = [x for x in codes if st.get(x)]
        ac = [x for x in codes if x in st and not st.get(x)]
        mi = [x for x in codes if x not in st]
        print(f"  全量 code 分布: 退市={len(dl)}  在市={len(ac)}  不在 stocks={len(mi)}")
        if mi:
            print(f"    不在 stocks 的例: {sorted(mi)[:8]}")
    c.close()


if __name__ == "__main__":
    main()
