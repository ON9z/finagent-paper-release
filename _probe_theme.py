# -*- coding: utf-8 -*-
"""探针: 领先题材回测所需数据实况(涨停原因文本 + 概念成分表)。只读, 不写任何表。"""
import sqlite3, sys
sys.stdout.reconfigure(encoding="utf-8")
db = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row

def q(sql, args=()):
    return [dict(r) for r in conn.execute(sql, args).fetchall()]

print("=== limitup_pool_ths 概览 ===")
for r in q("SELECT MIN(trade_date) mn, MAX(trade_date) mx, COUNT(*) n, COUNT(DISTINCT trade_date) ndays FROM limitup_pool_ths"):
    print(r)

print("=== reason 覆盖率 ===")
for r in q("SELECT COUNT(*) n, SUM(limit_up_reason IS NOT NULL AND limit_up_reason!='') has_reason FROM limitup_pool_ths"):
    print(r)

print("=== reason 样本(近 20 条) ===")
for r in q("SELECT trade_date, code, name, limit_up_reason, continue_day_cnt, limit_up_time FROM limitup_pool_ths WHERE limit_up_reason IS NOT NULL AND limit_up_reason!='' ORDER BY trade_date DESC LIMIT 20"):
    print(f"{r['trade_date']} {r['code']} {r['name']} | 封板{r['limit_up_time']} 连板{r['continue_day_cnt']} | {r['limit_up_reason']}")

print("=== 概念/板块相关表 ===")
for r in q("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE '%concept%' OR name LIKE '%board%')"):
    print(" ", r["name"])

for tbl in ("stock_board_concept", "concept_member_snapshot"):
    print(f"=== {tbl} schema ===")
    try:
        for r in q(f"PRAGMA table_info({tbl})"):
            print("  ", r["name"], r["type"])
        print("   行数:", q(f"SELECT COUNT(*) c FROM {tbl}"))
    except Exception as e:
        print("   err", e)

print("=== concept_member_snapshot 日期范围 ===")
try:
    for r in q("SELECT MIN(snapshot_date) mn, MAX(snapshot_date) mx, COUNT(DISTINCT concept_name) nconcept FROM concept_member_snapshot"):
        print(r)
except Exception as e:
    print("   err", e)
