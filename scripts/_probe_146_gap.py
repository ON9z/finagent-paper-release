# -*- coding: utf-8 -*-
"""#146 定性: 主表 `stock_daily_qfq` 的逐年缺口 = 真缺口(A) 还是有意剔除(B)?

判据（用户 2026-09-17 追问）:
  假设 B「主表有意剔除上市不足 N 日的股票」⇒ 越早年份缺口越大（早年次新股多）。
  检验: 抽「主表缺失但 _2018_adj 有」的 (code,date), 查该股 `list_date`
        ⇒ 距该 date 天数 < N（如 60 日）→ 支持 B
        ⇒ 早已上市（如 > 1 年）→ 支持 A（真缺口）
  另: 主表是否也有 _2018_adj 没有的 (code,date) ⇒ 两表互补 vs 单向缺口。

用法: python scripts/_probe_146_gap.py
"""
from __future__ import annotations

import sqlite3
import sys
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
YEARS = ("2016", "2018", "2020", "2025")


def main() -> None:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=900)

    # 复权因子 → (code, date)，code 去后缀
    adj = set()
    for tc, d in c.execute(
            "SELECT DISTINCT ts_code, date FROM stock_daily_qfq_2018_adj"):
        adj.add((tc.split(".")[0], d))
    main_set = set(c.execute("SELECT DISTINCT code, date FROM stock_daily_qfq"))
    print(f"_2018_adj 唯一对={len(adj):,}   主表唯一对={len(main_set):,}")

    only_adj = adj - main_set      # 复权因子有、主表无
    only_main = main_set - adj     # 主表有、复权因子无
    print(f"仅 _2018_adj 有 = {len(only_adj):,}")
    print(f"仅 主表 有      = {len(only_main):,}")
    print("⇒ 两表" + ("互补" if (only_adj and only_main) else "单向缺口"))

    lst = dict(c.execute(
        "SELECT code, list_date FROM stocks WHERE list_date IS NOT NULL").fetchall())
    dls = dict(c.execute(
        "SELECT code, delist_date FROM stocks WHERE delist_date IS NOT NULL AND delist_date!=''").fetchall())

    print("\n" + "=" * 84)
    print("逐年抽样: 仅 _2018_adj 有的 (code,date)，按 list_date 距该日的天数分桶")
    print("=" * 84)
    for y in YEARS:
        rows = [(cd, d) for cd, d in only_adj if d.startswith(y)]
        if not rows:
            print(f"\n  {y}: 无")
            continue
        import datetime as _dt
        buckets = Counter()
        codes = set()
        for code, d in rows:
            codes.add(code)
            ld = lst.get(code)
            if not ld:
                buckets["无 list_date"] += 1
                continue
            try:
                delta = (_dt.date.fromisoformat(d) - _dt.date.fromisoformat(str(ld)[:10])).days
            except Exception:
                buckets["日期异常"] += 1
                continue
            if delta < 0:
                buckets["上市前(异常)"] += 1
            elif delta <= 60:
                buckets["上市≤60日"] += 1
            elif delta <= 365:
                buckets["上市61~365日"] += 1
            else:
                buckets["上市>1年"] += 1
        tot = len(rows)
        print(f"\n  {y}: 仅adj行={tot:,}  涉及code={len(codes):,}  已退市code={sum(1 for x in codes if x in dls)}")
        for k, v in buckets.most_common():
            print(f"      {k:<14}{v:>9,}  {100*v/tot:>5.1f}%")
    c.close()


if __name__ == "__main__":
    main()
