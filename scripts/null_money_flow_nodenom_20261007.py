# -*- coding: utf-8 -*-
"""把 money_flow_daily 里「分母在世界里不存在」的 996 行五列 0.0 → NULL。

⚠ 这是【用户 2026-10-07 逐字点名】的改动 1（第五次解冻，类型①）。

**范围（逐字钉死，⛔ 不许写成「所有五列全 0 的行」）**
   x.date >= '2026-05-01'
 ∧ stock_daily 无该 (code==symbol, date) 行        ← 无 K 线 = 无成交 = 分母不存在
 ∧ 五列**同时**为 0.0                              ← 占位值，不是真值
实测 = **996 行**。
⚠ 窗口内「五列全 0.0」共 **1,064 行**：A 桶 996 + B 桶 5 + **C 类 63（分母可用却全 0）**。
  ⇒ C 类不是本改动对象（它有分母，是另一件事）；B 桶 5 行已在回补脚本里获得分母 + 真值。
⛔ 所以**不能**用「五列全 0.0」当范围 —— 那会误伤 63 行。

用法：
  python -X utf8 scripts/null_money_flow_nodenom_20261007.py          # dry-run
  python -X utf8 scripts/null_money_flow_nodenom_20261007.py --apply
  python -X utf8 scripts/null_money_flow_nodenom_20261007.py --revert
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
WIN = "2026-05-01"
BACKUP_TABLE = "money_flow_daily_nullbackup_20261007"
LOG = Path("logs/tmp/_345/null_money_flow_996_20261007.json")

SCOPE = f"""
FROM money_flow_daily x
LEFT JOIN stock_daily s ON s.code = x.symbol AND s.date = x.date
WHERE x.date >= '{WIN}'
  AND s.code IS NULL
  AND x.main_net = 0 AND x.super_large = 0 AND x.large = 0
  AND x.medium = 0 AND x.small = 0
"""
COLS = ["main_net", "super_large", "large", "medium", "small"]


def report(cur, label):
    n = cur.execute(f"SELECT COUNT(*) {SCOPE}").fetchone()[0]
    alln = cur.execute(
        "SELECT COUNT(*) FROM money_flow_daily WHERE date>=? AND " +
        " AND ".join(f"{c} IS NULL" for c in COLS), (WIN,)).fetchone()[0]
    allz = cur.execute(
        "SELECT COUNT(*) FROM money_flow_daily WHERE date>=? AND " +
        " AND ".join(f"{c}=0" for c in COLS), (WIN,)).fetchone()[0]
    print(f"  [{label}] 范围内五列全0 = {n:,} · 窗口内五列全NULL = {alln:,} · 窗口内五列全0 = {allz:,}")
    return n, alln, allz


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revert", action="store_true")
    a = ap.parse_args()

    c = sqlite3.connect(DB, isolation_level=None, timeout=60)
    cur = c.cursor()
    cur.execute("PRAGMA busy_timeout=60000")
    print("库 =", DB)

    if a.revert:
        if not cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                           (BACKUP_TABLE,)).fetchone():
            sys.exit("⛔ 无备份表 ⇒ 不能回滚")
        cur.execute("BEGIN IMMEDIATE")
        for col in COLS:
            cur.execute(f"UPDATE money_flow_daily SET {col}=0.0 "
                        f"WHERE rowid IN (SELECT rowid FROM {BACKUP_TABLE})")
        cur.execute("COMMIT")
        print("已回滚（五列置回 0.0）")
        return

    n, _, _ = report(cur, "改前")
    if n != 996:
        print(f"  ⚠⚠ 实测 {n} ≠ 记录里的 996 ⇒ ⛔ 停下，先查为什么（可能是上游又变了）")
        if not a.apply:
            return
        sys.exit("⛔ 范围与记录不符，拒绝 apply")

    print("\n  样本（前 3 行）：")
    for r in cur.execute(f"SELECT x.symbol, x.date, x.main_net, x.super_large, x.large, x.medium, x.small {SCOPE} ORDER BY x.date LIMIT 3"):
        print("   ", r)

    if not a.apply:
        print("\n⛔ dry-run（未写）。加 --apply 执行。")
        return

    cur.execute("BEGIN IMMEDIATE")
    cur.execute(f"""CREATE TABLE IF NOT EXISTS {BACKUP_TABLE} (
        rowid INTEGER PRIMARY KEY, symbol TEXT, date TEXT,
        main_net REAL, super_large REAL, large REAL, medium REAL, small REAL,
        backed_up_at TEXT)""")
    cur.execute(f"""INSERT OR REPLACE INTO {BACKUP_TABLE}
        (rowid, symbol, date, main_net, super_large, large, medium, small, backed_up_at)
        SELECT x.rowid, x.symbol, x.date, x.main_net, x.super_large, x.large, x.medium, x.small,
               datetime('now','localtime') {SCOPE}""")
    saved = cur.rowcount
    print(f"\n  备份 {saved:,} 行 → {BACKUP_TABLE}")
    cur.execute(f"""UPDATE money_flow_daily SET main_net=NULL, super_large=NULL, large=NULL,
                        medium=NULL, small=NULL
                    WHERE rowid IN (SELECT rowid FROM {BACKUP_TABLE})""")
    up = cur.rowcount
    cur.execute("COMMIT")
    print(f"  置 NULL {up:,} 行")

    n2, alln2, _ = report(cur, "改后")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps({
        "db": DB, "scope": SCOPE.strip(), "before_all_zero_in_scope": n,
        "after_all_zero_in_scope": n2, "after_all_null_in_window": alln2,
        "backup_table": BACKUP_TABLE, "backup_rows": saved, "updated": up,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("  日志 →", LOG)
    c.close()


if __name__ == "__main__":
    main()
