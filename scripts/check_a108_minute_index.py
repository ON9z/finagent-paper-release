# -*- coding: utf-8 -*-
"""`A108` 收口判据（可复跑，只读）—— 分钟大表的组合索引「存在且会被用」，且那个 8192B 假库已不在。

A108 自己写下的待裁前提（见账本 `docs/backlog-master-20260917.md` 该行）：
  ① **建索引** —— `minute_bars(db) (code, timestamp)` 必须真的在库里、且被查询计划选中
     （⛔ 「存在」不算，台账原文的判据是「**它真的会被用**」）。
  ② **删假库** —— `<EXCLUDED_DATA_ROOT>\\database\\minute_bars.db`（那个 8192 字节的 `sqlite_stat1` 空库）
     必须不在场上。
  ③ **能持续维护** —— `sqlite_stat1` 有行（周日那档 `optimize_db.py --apply --analyze-only` 的产物）。

用法：
    python -X utf8 scripts/check_a108_minute_index.py     # exit 0 = 满足 · 1 = 未满足
⛔ 只读（真库以 `mode=ro` 打开）；⛔ 不写任何库、⛔ 不删任何文件、⛔ 不改任何文件。
"""
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")

REAL = os.environ.get("FINAGENT_MINUTE_DB", r"<EXCLUDED_DATA_ROOT>\minute_bars.db")
FAKE = os.environ.get("FINAGENT_FAKE_MINUTE_DB", r"<EXCLUDED_DATA_ROOT>\database\minute_bars.db")
INDEX = "idx_minute_bars_code_time"

bad = []

if not os.path.exists(REAL):
    print(f"A108 判据【判不了】: 真库不存在 {REAL}")
    sys.exit(2)

if os.path.exists(FAKE):
    bad.append(f"② 假库仍在: {FAKE}（{os.path.getsize(FAKE)} 字节）")

try:
    con = sqlite3.connect(f"file:{REAL}?mode=ro", uri=True)
except Exception as e:                                       # ⛔ 判不了 ≠ 通过
    print(f"A108 判据【判不了】: 真库打开失败 {type(e).__name__}: {e}")
    sys.exit(2)

idx = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='minute_bars'")]
if INDEX not in idx:
    bad.append(f"① 索引 {INDEX} 不在库里（现有 {len(idx)} 个: {idx}）")
else:
    plan = " ".join(r[-1] for r in con.execute(
        "EXPLAIN QUERY PLAN SELECT * FROM minute_bars WHERE code=? AND timestamp>?",
        ("600000", 0)))
    if INDEX not in plan or "SEARCH" not in plan:
        bad.append(f"① 索引在但查询计划没用它: {plan!r}")

try:
    n_stat = con.execute("SELECT count(*) FROM sqlite_stat1").fetchone()[0]
except Exception as e:
    n_stat = -1
    bad.append(f"③ 读 sqlite_stat1 失败: {type(e).__name__}: {e}")
con.close()
if n_stat == 0:
    bad.append("③ sqlite_stat1 有 0 行 ⇒ 周日那档 analyze 的产物不在场")

if bad:
    print("A108 判据未满足：")
    for b in bad:
        print("   -", b)
    sys.exit(1)

print(f"A108 判据满足：{INDEX} 在库且被 SEARCH 选中 · 假库不在场 · "
      f"sqlite_stat1={n_stat} 行 · 真库 {os.path.getsize(REAL)} 字节")
