# -*- coding: utf-8 -*-
"""回补 stock_daily.amount / turnover（源 = stock_daily_qfq）。

⚠ 这是【存量回补】，用户常设规矩已覆盖（「以后数据有缺失请你回补」）。
范围 = money_flow_daily 在 date>=2026-05-01 且分母不可得的行所对应的 stock_daily 行
       （= B 桶 45,631 行，日期 2026-05-06..2026-09-04）。

**安全判据（逐条，全部当场可复跑）**
 1. `stock_daily_qfq` 是**前复权**表 ⇒ 它的 amount 在复权因子≠1 时不是原始成交额。
    判别器 = `sd.volume == qfq.volume`（复权会同时缩放 volume 与 amount）。
    实测：B 桶 45,631/45,631 **全部通过**；全时代 <2026-09-07 上「vol 同」者 10,923,894 行里
    amount 差 <1e-6 的占 99.81%，差 ≥1% 的仅 2,972 行（0.027%）。
 2. 量纲：turnover 两表同尺度（同值率 99.95%）；amount 同值率 96.17%。
 3. 时代：只在 `<2026-09-07` 写（该侧同值 96.17%；`>=2026-09-07` 同值仅 20.09% ⇒ 不碰）。
 4. 可逆：旧值（全部 NULL）与 rowid 落盘到 `stock_daily` 旁的备份表 + JSON 文件。

用法：
  python -X utf8 scripts/backfill_stock_daily_amount_20261007.py            # dry-run（默认）
  python -X utf8 scripts/backfill_stock_daily_amount_20261007.py --apply
  python -X utf8 scripts/backfill_stock_daily_amount_20261007.py --revert   # 用备份表回滚
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
WIN = "2026-05-01"
ERA_END = "2026-09-07"          # 只写 < 这个日期
BACKUP_TABLE = "stock_daily_backfill_20261007"
LOG = Path("logs/tmp/_345/backfill_stock_daily_amount_20261007.json")

SCOPE = f"""
FROM money_flow_daily x
JOIN stock_daily s ON s.code = x.symbol AND s.date = x.date
JOIN stock_daily_qfq q ON q.code = s.code AND q.date = s.date
WHERE x.date >= '{WIN}' AND x.date < '{ERA_END}'
  AND (s.amount IS NULL OR s.amount <= 0)
  AND q.amount > 0
  AND ABS(s.volume - q.volume) < 1e-6 * MAX(s.volume, 1)
  AND s.volume > 0 AND q.volume > 0
"""


def counts(cur, label):
    n, amt_null, to_null = cur.execute(
        f"SELECT COUNT(*), SUM(s.amount IS NULL OR s.amount<=0), "
        f"SUM(s.turnover IS NULL) {SCOPE}").fetchone()
    print(f"  [{label}] 范围内 {n:,} 行 · amount 仍空/<=0 = {amt_null or 0:,} · turnover 空 = {to_null or 0:,}")
    return n, amt_null or 0, to_null or 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revert", action="store_true")
    a = ap.parse_args()

    c = sqlite3.connect(DB, isolation_level=None, timeout=60)
    cur = c.cursor()
    # ⚠ web_server 在跑（同一台机）⇒ 给足争锁等待，且事务内⛔ 无网络 I/O。
    cur.execute("PRAGMA busy_timeout=60000")
    print("库 =", DB)
    print("范围 = money_flow_daily date>=%s 且 < %s 且分母不可得，且 volume 与 qfq 相等" % (WIN, ERA_END))

    if a.revert:
        has = cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                          (BACKUP_TABLE,)).fetchone()
        if not has:
            sys.exit("⛔ 没有备份表 %s ⇒ 不能回滚" % BACKUP_TABLE)
        n = cur.execute(f"SELECT COUNT(*) FROM {BACKUP_TABLE}").fetchone()[0]
        print(f"备份表 {BACKUP_TABLE} 有 {n:,} 行 ⇒ 回滚")
        cur.execute("BEGIN IMMEDIATE")
        cur.execute(f"UPDATE stock_daily SET amount=NULL, turnover=NULL "
                    f"WHERE rowid IN (SELECT rowid FROM {BACKUP_TABLE})")
        print("  更新了", cur.rowcount, "行")
        cur.execute("COMMIT")
        return

    n, amt_null, to_null = counts(cur, "改前")

    print("\n  样本（前 5 行将要写入的值）：")
    for r in cur.execute(f"SELECT s.code, s.date, s.volume, s.amount, q.amount, s.turnover, q.turnover {SCOPE} LIMIT 5"):
        print(f"    {r[0]} {r[1]}: amount {r[3]} → {r[4]:,.2f} (vol sd={r[2]:,.0f}) | turnover {r[5]} → {r[6]}")

    if not a.apply:
        print("\n⛔ dry-run（未写）。加 --apply 执行。")
        return

    cur.execute("BEGIN IMMEDIATE")
    cur.execute(f"""CREATE TABLE IF NOT EXISTS {BACKUP_TABLE} (
        rowid INTEGER PRIMARY KEY, code TEXT, date TEXT,
        old_amount REAL, old_turnover REAL, new_amount REAL, new_turnover REAL,
        backed_up_at TEXT)""")
    cur.execute(f"""INSERT OR REPLACE INTO {BACKUP_TABLE}
        (rowid, code, date, old_amount, old_turnover, new_amount, new_turnover, backed_up_at)
        SELECT s.rowid, s.code, s.date, s.amount, s.turnover, q.amount, q.turnover,
               datetime('now','localtime') {SCOPE}""")
    saved = cur.rowcount
    print(f"\n  备份 {saved:,} 行 → {BACKUP_TABLE}")
    cur.execute(f"""UPDATE stock_daily SET amount = (SELECT b.new_amount FROM {BACKUP_TABLE} b
                        WHERE b.rowid = stock_daily.rowid)
                    WHERE rowid IN (SELECT rowid FROM {BACKUP_TABLE})""")
    up_a = cur.rowcount
    cur.execute(f"""UPDATE stock_daily SET turnover = (SELECT b.new_turnover FROM {BACKUP_TABLE} b
                        WHERE b.rowid = stock_daily.rowid)
                    WHERE rowid IN (SELECT rowid FROM {BACKUP_TABLE} WHERE new_turnover IS NOT NULL)""")
    up_t = cur.rowcount
    cur.execute("COMMIT")
    print(f"  写入 amount {up_a:,} 行 · turnover {up_t:,} 行")

    n2, amt_null2, to_null2 = counts(cur, "改后")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps({
        "db": DB, "scope": SCOPE.strip(), "before": {"rows": n, "amount_null": amt_null, "turnover_null": to_null},
        "after": {"rows": n2, "amount_null": amt_null2, "turnover_null": to_null2},
        "backup_table": BACKUP_TABLE, "backup_rows": saved,
        "updated": {"amount": up_a, "turnover": up_t},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("  日志 →", LOG)
    c.close()


if __name__ == "__main__":
    main()
