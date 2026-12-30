# -*- coding: utf-8 -*-
"""#146 逐年缺口的**成因分解** —— 解释「2016 缺 10.6% → 2025 缺 0.6%」的趋势。

方法（O(n) 字典查表，不逐行查库）:
  预先算每只 code 在主表的 [min_date, max_date]。
  对每个「仅 _2018_adj 有」的 (code, date) 分类:
    A. 区间内 ⇒ 该股在主表有数据、只缺这一天 ⇒ **停牌/无交易**（正常）
    B. 早于主表 min ⇒ 该股在主表**起点就无** ⇒ **上市较晚/北交所编码差异**
    C. 晚于主表 max ⇒ **退市/区间尾差**
    D. code 在主表完全没有 ⇒ **新三板/北交所编码差异**

用法: python scripts/_probe_146_trend.py
"""
from __future__ import annotations

import sqlite3
import sys
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main() -> None:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=900)

    # 每只 code 的主表覆盖区间
    rng = {}
    for code, mn, mx in c.execute(
            "SELECT code, MIN(date), MAX(date) FROM stock_daily_qfq GROUP BY code"):
        rng[code] = (mn, mx)
    print(f"主表 code 数 = {len(rng):,}")

    lst = dict(c.execute("SELECT code, list_date FROM stocks WHERE list_date IS NOT NULL").fetchall())
    dls = dict(c.execute(
        "SELECT code, delist_date FROM stocks WHERE delist_date IS NOT NULL AND delist_date!=''").fetchall())

    by_year = defaultdict(Counter)
    codes_by_year = defaultdict(set)
    for tc, d in c.execute("SELECT DISTINCT ts_code, date FROM stock_daily_qfq_2018_adj"):
        code = tc.split(".")[0]
        if (code, d) in _MAIN:      # 占位，见下
            continue
        y = d[:4]
        codes_by_year[y].add(code)
        r = rng.get(code)
        if r is None:
            by_year[y]["D 主表无此code(新三板/北交所)"] += 1
        elif d < r[0]:
            by_year[y]["B 早于主表起点(上市晚/编码差)"] += 1
        elif d > r[1]:
            by_year[y]["C 晚于主表终点(退市/尾差)"] += 1
        else:
            by_year[y]["A 区间内(停牌/无交易)"] += 1

    print("\n" + "=" * 92)
    print("逐年缺口成因分解")
    print("=" * 92)
    for y in sorted(by_year):
        cnt = by_year[y]
        tot = sum(cnt.values())
        print(f"\n  {y}  仅adj行={tot:>9,}  涉及code={len(codes_by_year[y]):>6,}"
              f"  已退市code={sum(1 for x in codes_by_year[y] if x in dls):>5,}")
        for k, v in cnt.most_common():
            print(f"      {k:<34}{v:>9,}  {100*v/tot:>5.1f}%")
        ac = sum(v for k, v in cnt.items())
        a_cnt = cnt.get("A 区间内(停牌/无交易)", 0)
        print(f"      ⇒ 停牌类(A)占 {100*a_cnt/max(ac,1):.1f}%")
    c.close()


# 预载主表 (code,date) 集合（模块级，main 里用）
_MAIN: set = set()


def _load_main() -> None:
    global _MAIN
    import sqlite3 as _s
    c = _s.connect(f"file:{DB}?mode=ro", uri=True, timeout=900)
    _MAIN = set(c.execute("SELECT code, date FROM stock_daily_qfq"))
    c.close()


if __name__ == "__main__":
    _load_main()
    main()
