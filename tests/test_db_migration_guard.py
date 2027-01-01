# -*- coding: utf-8 -*-
"""`migrate_with_checks` 的三道闸 —— 用【今晚那个真 bug】当靶（2026-09-24）。

## ⚠ 本文件守什么
⚠ **不守"函数能跑"** —— ⚠ 守的是【三道闸各自真的会红】，且**第三道是唯一的防线**。

⚠ 真 bug（A29 迁移的指令里给的 SQL）：
```sql
substr(x,1,4)||'-'||substr(x,5,6)||'-'||substr(x,7,8)   -- ⇒ '2026-0820-20'（长度 12）
```
⚠ **类型闸与行数闸对它【全部通过】**（值确实变 text 了、行数确实没变）
⇒ ⭐ 本文件里有一条测试**专门证明这件事**（⛔ 否则第三道闸的价值不可见）。
"""

from __future__ import annotations

import sqlite3
import sys
import pathlib as P

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.utils.db_migration import MigrationFailed, migrate_with_checks  # noqa: E402

BAD_SQL = ("UPDATE stocks SET list_date = "
           "substr(list_date,1,4)||'-'||substr(list_date,5,6)||'-'||substr(list_date,7,8) "
           "WHERE typeof(list_date)='integer'")
GOOD_SQL = ("UPDATE stocks SET list_date = "
            "substr(list_date,1,4)||'-'||substr(list_date,5,2)||'-'||substr(list_date,7,2) "
            "WHERE typeof(list_date)='integer'")
GLOB = "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'"
BAD_VALUE = (f"SELECT COUNT(*) FROM stocks WHERE list_date IS NOT NULL "
             f"AND NOT (length(list_date)=10 AND list_date GLOB {GLOB})")


@pytest.fixture()
def conn(tmp_path):
    """⚠ 小库（tmp_path）—— 本项目铁律：测试绝不碰生产库。"""
    c = sqlite3.connect(tmp_path / "t.db")
    c.execute("CREATE TABLE stocks (code TEXT PRIMARY KEY, list_date, delist_date)")
    c.executemany("INSERT INTO stocks VALUES (?,?,?)", [
        ("600000", 20260820, None),      # integer ⇒ 本次迁移目标
        ("600001", 20200901, None),      # integer
        ("600002", "2016-01-04", None),  # 已是 text ⇒ 不该被动
        ("600003", 19991231, 20091229),  # integer ×2
    ])
    c.commit()
    yield c
    c.close()


def _touched(c, sql):
    """⚠ 现算「会触及几行」—— ⛔ 不写死（写死正是今晚近失①）。"""
    return c.execute("SELECT COUNT(*) FROM stocks WHERE typeof(list_date)='integer'").fetchone()[0]


# ───────── ⭐ 本文件最重要的一条：证明第三道闸是唯一防线 ─────────

def test_the_bad_sql_PASSES_gates_A_and_B(conn):
    """⚠⚠ **证明 fixture 真的造出了目标场景**（准则 10：⛔ 不许"守卫没触发"被读成"没问题"）。

    ⚠ 用**真 bug** 的 SQL：它会写出 `'2026-0820-20'`（长度 12）。
    ⚠ 而**类型残留 == 0**、**表总行数不变** ⇒ ⚠ **我原定的"双向判据"两条都会通过**。
    ⇒ ⭐ 这条测试把「为什么必须有闸 C」变成**可执行的证据**，⛔ 不是一句注释。
    """
    expect = _touched(conn, BAD_SQL)
    n_before = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    conn.execute("BEGIN IMMEDIATE")
    touched = conn.execute(BAD_SQL).rowcount
    leftover_int = conn.execute(
        "SELECT COUNT(*) FROM stocks WHERE typeof(list_date)='integer'").fetchone()[0]
    n_after = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    bad = conn.execute(BAD_VALUE).fetchone()[0]
    conn.execute("ROLLBACK")

    assert touched == expect, "闸A 在这个坏样本上应【通过】"
    assert leftover_int == 0, "闸A(类型) 在这个坏样本上应【通过】"
    assert n_after == n_before, "闸B 在这个坏样本上应【通过】"
    assert bad > 0, "⚠ 而闸C 必须能看见它（坏值计数应 > 0）"


# ───────── 闸 C：值级谓词（⭐ 唯一能挡上面那条的） ─────────

def test_gate_C_rejects_the_known_bad_transform(conn):
    """⚠ 喂**已知坏**的 transform ⇒ 必须 `MigrationFailed` 且 **库未变**。"""
    expect = _touched(conn, BAD_SQL)
    with pytest.raises(MigrationFailed, match="闸C"):
        migrate_with_checks(conn, [(BAD_SQL, [])], table="stocks",
                            expect_touched=expect, bad_value_sql=BAD_VALUE, dry_run=False)
    # ⚠ 双向：库必须**原样**
    assert conn.execute("SELECT COUNT(*) FROM stocks WHERE typeof(list_date)='integer'") \
        .fetchone()[0] == expect, "⚠ ROLLBACK 没生效 ⇒ 库被写坏了"


def test_gate_C_accepts_the_corrected_transform(conn):
    """⚠ 反向：修正版必须 **COMMIT** 且值真的合规（⛔ 不是"没报错就算过"）。"""
    expect = _touched(conn, GOOD_SQL)
    res = migrate_with_checks(conn, [(GOOD_SQL, [])], table="stocks",
                              expect_touched=expect, bad_value_sql=BAD_VALUE, dry_run=False)
    assert res["committed"] is True
    assert conn.execute("SELECT COUNT(*) FROM stocks WHERE typeof(list_date)='integer'") \
        .fetchone()[0] == 0
    assert conn.execute(BAD_VALUE).fetchone()[0] == 0
    assert conn.execute("SELECT list_date FROM stocks WHERE code='600000'").fetchone()[0] \
        == "2026-08-20", "⚠ 值必须真的对，⛔ 不是只要「不是 integer」就行"


# ───────── 闸 A / 闸 B ─────────

def test_gate_A_catches_a_WRONG_expected_count(conn):
    """⚠ 闸A：期望值写错 ⇒ 必须红（⚠ 今晚近失①：我抄来的 662 vs 真值 664）。"""
    expect = _touched(conn, GOOD_SQL)
    with pytest.raises(MigrationFailed, match="闸A"):
        migrate_with_checks(conn, [(GOOD_SQL, [])], table="stocks",
                            expect_touched=expect + 2, bad_value_sql=BAD_VALUE, dry_run=False)


def test_gate_B_catches_a_row_count_change(conn):
    """⚠ 闸B：行数变了 ⇒ 必须红（防 DELETE / 误删）。"""
    expect = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    with pytest.raises(MigrationFailed, match="闸B"):
        migrate_with_checks(conn, [("DELETE FROM stocks WHERE code='600002'", [])],
                            table="stocks", expect_touched=1,
                            bad_value_sql="SELECT 0", dry_run=False)
    assert conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0] == expect


# ───────── dry_run 语义 ─────────

def test_dry_run_does_not_write(conn):
    """⚠ `dry_run=True` ⇒ **三闸真跑**、但**库回滚**（⛔ 不许"干跑"变成"真跑"）。"""
    expect = _touched(conn, GOOD_SQL)
    res = migrate_with_checks(conn, [(GOOD_SQL, [])], table="stocks",
                              expect_touched=expect, bad_value_sql=BAD_VALUE, dry_run=True)
    assert res["committed"] is False
    assert conn.execute("SELECT COUNT(*) FROM stocks WHERE typeof(list_date)='integer'") \
        .fetchone()[0] == expect, "⚠ dry_run 竟然写进去了"


def test_empty_updates_is_refused(conn):
    """⚠ 空 updates ⇒ 拒绝 —— ⚠ 否则 `touched=0` 会**平凡地**通过闸A（⚠ 空满足）。"""
    with pytest.raises(ValueError):
        migrate_with_checks(conn, [], table="stocks",
                            expect_touched=0, bad_value_sql="SELECT 0")


def test_database_init_backup_drop_roundtrip(tmp_path):
    """`finagent db init` / `db backup` 依赖的三个函数存在且闭环（2027-01-01 修：
    此前 db_commands 导入的 init_db/drop_db/backup_db 在 database.py 里根本不存在）。"""
    import src.data.storage.database as db

    dbf = tmp_path / "market.db"
    db.init_db(str(dbf))
    assert dbf.exists() and dbf.stat().st_size > 0
    con = sqlite3.connect(str(dbf))
    try:
        tabs = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    finally:
        con.close()
    assert "stocks" in tabs, f"init_db 未建出表（实际 {sorted(tabs)[:8]}）"
    assert len(tabs) >= 28, f"模型数 28 —— 实际建出 {len(tabs)} 张表"

    out = tmp_path / "backup" / "backup.db"
    db.backup_db(str(out))               # 不传 db_path：应使用当前活动引擎的路径
    assert out.exists() and out.stat().st_size > 0
    con = sqlite3.connect(str(out))
    try:
        tabs2 = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    finally:
        con.close()
    assert tabs2 == tabs, "备份与源库的表集合不一致"

    db.drop_db(str(dbf))
    assert not dbf.exists()
    assert not P.Path(str(dbf) + "-wal").exists()


def test_default_db_path_uses_config_not_redacted_placeholder(tmp_path, monkeypatch):
    """默认 DB 路径走 config 的 system.data_root；仍是脱敏占位符时退到 FINAGENT_DATA_DIR，
    绝不按字面量创建 `<EXCLUDED_DATA_ROOT>/...` 目录。"""
    import src.utils.config_loader as cl
    import src.data.storage.database as db

    monkeypatch.setattr(cl, "get_data_dir", lambda: tmp_path / "root")
    assert P.Path(db._default_db_path()) == (tmp_path / "root" / "database" / "market_data.db")

    monkeypatch.setattr(cl, "get_data_dir", lambda: P.Path("<EXCLUDED_DATA_ROOT>"))
    monkeypatch.setenv("FINAGENT_DATA_DIR", str(tmp_path / "envroot"))
    assert P.Path(db._default_db_path()) == (
        tmp_path / "envroot" / "database" / "market_data.db")
