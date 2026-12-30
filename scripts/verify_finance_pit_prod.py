# -*- coding: utf-8 -*-
"""**只读**验收 `finance_pit*` 的**内容**（⛔ 不只数行数）。

⚠ 为什么要有这一件：本仓教训「**冒烟测必须验【值】不验行数**」——
   行数对而内容错的东西（例：一列整体是 NULL，而 SQLite 的 PRIMARY KEY **允许 NULL**
   ⇒ 插入不报错 ⇒ 对行数**完全隐形**）只有靠取一行看值才抓得到。
   外部复核（2026-10-06）也把「只校验行数」列为生产库验收的结构性漏洞之一。

本件做七件事（全部只读，⛔ 不写、⛔ 不建 WAL、⛔ 不开事务）：

  1. `finance_pit` 总行数 + 按 `table_name` 分组
  2. ⭐ **全表重算 `payload_hash` == `sha256(payload_json)`**（内容指纹对不上 = 静默损坏）
  3. ⭐ 全表 `json.loads(payload_json)` 可解析（解析不了的载荷 = 下游会炸）
  4. `code` 非空且非空白 / `payload_json` 非空
  5. `pubDate` / `statDate` 的空值数（⚠ 只报数，⛔ 不预设「必须非空」）
  6. ⭐ **PIT 不变式**：`pubDate > as_of` 的行数（应为 0 ⇒ 服务侧无未来回退）
  7. `finance_pit_coverage`：行数 · `status` 分布 · `expected/present/missing/dup_codes` 合计

用法::

    python -X utf8 scripts/verify_finance_pit_prod.py

退出码：0 = 全部断言成立；1 = 任一条不符。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys

PROD = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BAD = 0


def chk(cond, msg: str) -> None:
    global BAD
    print("  %s %s" % ("✓" if cond else "⛔", msg))
    if not cond:
        BAD += 1


def main() -> int:
    con = sqlite3.connect("file:%s?mode=ro" % PROD.replace("\\", "/"), uri=True)
    try:
        print("[1] 行数与分组")
        total = con.execute("SELECT COUNT(*) FROM finance_pit").fetchone()[0]
        print("  finance_pit 总行数 = %d" % total)
        by_tbl = con.execute(
            "SELECT table_name, COUNT(*), COUNT(DISTINCT as_of), COUNT(DISTINCT code) "
            "FROM finance_pit GROUP BY table_name ORDER BY table_name").fetchall()
        for t, n, n_asof, n_code in by_tbl:
            print("    %-12s 行=%-8d as_of=%-4d code=%-6d" % (t, n, n_asof, n_code))
        chk(total > 0, "finance_pit 非空")
        chk(sum(r[1] for r in by_tbl) == total, "分组之和 == 总数")

        print("[2]/[3]/[4]/[5]/[6] 全表流式扫描（只读）")
        bad_hash = bad_json = empty_code = empty_payload = 0
        null_pub = null_stat = 0
        pit_violation = 0
        n = 0
        cur = con.execute("SELECT table_name, as_of, code, payload_json, payload_hash, "
                          "pubDate, statDate FROM finance_pit")
        for tn, as_of, code, payload, ph, pub, stat in cur:
            n += 1
            if hashlib.sha256(payload.encode("utf-8")).hexdigest() != ph:
                bad_hash += 1
            try:
                json.loads(payload)
            except Exception:                                       # noqa: BLE001
                bad_json += 1
            if not code or not code.strip():
                empty_code += 1
            if not payload or not payload.strip():
                empty_payload += 1
            if pub is None:
                null_pub += 1
            if stat is None:
                null_stat += 1
            if pub and as_of and str(pub) > str(as_of):
                pit_violation += 1
        print("    扫描行数 = %d" % n)
        chk(n == total, "流式扫描行数 == COUNT(*)（%d）" % total)
        chk(bad_hash == 0, "payload_hash 与 sha256(payload_json) 对得上（不符 %d 行）" % bad_hash)
        chk(bad_json == 0, "payload_json 全部可 json.loads（失败 %d 行）" % bad_json)
        chk(empty_code == 0, "code 无空/空白（%d 行）" % empty_code)
        chk(empty_payload == 0, "payload_json 无空（%d 行）" % empty_payload)
        chk(pit_violation == 0, "PIT 不变式：pubDate > as_of 的行数 == 0（实测 %d）" % pit_violation)
        print("    ⚠ 只报数（⛔ 不预设必须非空）：pubDate 空 = %d · statDate 空 = %d"
              % (null_pub, null_stat))

        print("[7] finance_pit_coverage")
        cov = con.execute("SELECT COUNT(*), COUNT(DISTINCT table_name), COUNT(DISTINCT as_of) "
                          "FROM finance_pit_coverage").fetchone()
        print("  coverage 行数=%d 表=%d as_of=%d" % cov)
        for st, k in con.execute("SELECT status, COUNT(*) FROM finance_pit_coverage "
                                 "GROUP BY status ORDER BY status"):
            print("    status=%-16s %d" % (st, k))
        s = con.execute("SELECT COALESCE(SUM(expected),0), COALESCE(SUM(present),0), "
                        "COALESCE(SUM(missing),0), COALESCE(SUM(dup_codes),0) "
                        "FROM finance_pit_coverage").fetchone()
        print("    Σexpected=%d Σpresent=%d Σmissing=%d Σdup_codes=%d" % s)
        nonok = con.execute("SELECT COUNT(*) FROM finance_pit_coverage "
                            "WHERE status <> 'ok'").fetchone()[0]
        chk(cov[0] > 0, "coverage 非空")
        chk(nonok == 0, "coverage 里非 ok 的 as_of == 0（实测 %d）" % nonok)
    finally:
        con.close()

    print()
    print("== finance_pit* 内容验收：%s ==" % ("全部成立" if not BAD else "❌ %d 项不符" % BAD))
    return 1 if BAD else 0


if __name__ == "__main__":
    raise SystemExit(main())
