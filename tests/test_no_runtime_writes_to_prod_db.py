# -*- coding: utf-8 -*-
"""`conftest` 那道「运行期写生产库」闸的**喂靶自证**（⚠ 双向 + 边界，⛔ 不碰真生产库）。

⭐ 守的是什么（⚠ 出处是事故文档，⛔ 不是我猜的）：
   `docs/incident-20260926-prod-write-by-selftest.md` 记着一次事故 —— 拿 `git show HEAD:`
   的**原版**脚本当「已知坏样本」跑，而**原版把库路径硬编码在函数体内** ⇒ monkeypatch 无效
   ⇒ ⭐ **它连的是生产库并跑了 3 次** ✓
   ⚠ 而 §4 点了**放大因素**：「harness … **没有断言『脚本实际连到哪』**
   ⇒ 两个库的数并存，界面看起来「正常」，把真实写入完全遮住」✓
   ⇒ ⭐ **本闸就是「断言它实际写到哪」** ✓

⭐⭐ **判据 = 「在数据目录下」∧「文件名是那三个真库之一」** —— ⚠ **两个条件都要** ✓
   ⚠⚠ 而这是**本会话实测逼出来的**：⭐ 第一版只写 `("FinAgentData",)` ⇒ 第一次全套就误报
   `<EXCLUDED_DATA_ROOT>\\cache\\cache.db ⇒ total_changes=6` —— ⚠ 而那是
   `src/utils/sqlite_cache.py` 的**缓存库**，写它本身**就是它的测试在做的事**
   ⇒ ⭐ **「设计如此」，⛔ 不是事故** ⇒ ✅ 按「收紧要减掉已知坏值」收窄 ✓

⚠ 本文件**⛔ 不碰真生产库**：⭐ 它把两个标记都**指到临时目录**，
   于是在 `tmp_path` 上就能验证「本闸会不会红 / 会不会误红」✓
（⚠ 这正是 `work-style-guard-must-fail-on-known-bad` 要的：**先拿已知坏样本证明它会红**）
"""
from __future__ import annotations

import importlib.util
import pathlib
import sqlite3

import pytest

# ⚠ `import conftest` 不通（⭐ `tests/` 不在 `sys.path` 上）⇒ **按路径加载** ✓
_p = pathlib.Path(__file__).resolve().parent / "conftest.py"
_cf = importlib.util.module_from_spec(importlib.util.spec_from_file_location("_cfg", _p))
importlib.util.spec_from_file_location("_cfg", _p).loader.exec_module(_cf)
assert hasattr(_cf, "_prod_db_writes"), "⛔ 没加载到 conftest 的那个函数 ⇒ 本文件的加载方式要改"


def _arm(monkeypatch, tmp_path, db_name="fake_market_data.db"):
    """⭐ 把两个标记都指到临时目录，并返回那个将被连接的文件路径 ✓"""
    marker = "PRODFAKE_" + str(tmp_path.name)
    monkeypatch.setattr(_cf, "PROD_DB_DIR_MARKERS", (marker,))
    monkeypatch.setattr(_cf, "PROD_DB_NAMES", (db_name,))
    d = tmp_path / marker
    d.mkdir(exist_ok=True)
    return d / db_name


def test_markers_are_not_empty():
    """⭐ 下界：两个标记表都非空 —— ⛔ 否则本闸**恒真**
    （⚠ 本仓：「数出来的闸必须断言下界」）✓"""
    assert _cf.PROD_DB_NAMES, "⛔ `PROD_DB_NAMES` 为空 ⇒ `_is_prod_db` 恒 False ⇒ **本闸永远绿**"
    assert _cf.PROD_DB_DIR_MARKERS, "⛔ `PROD_DB_DIR_MARKERS` 为空 ⇒ 同上 ✓"
    # ⭐ 且默认标记必须真的指向那个数据目录（⚠ 防有人把它清空来消红）
    assert any("FinAgentData" in m for m in _cf.PROD_DB_DIR_MARKERS), (
        "⛔ 默认标记里没有 `FinAgentData` ⇒ ⭐ 那道闸对真库失效了 ✓")


def test_guard_fails_on_known_bad(tmp_path, monkeypatch):
    """⭐⭐ 喂靶：**数据目录下 + 真库名 + 真写一次** ⇒ 判据必须**报出来** ✓"""
    db = _arm(monkeypatch, tmp_path)
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("CREATE TABLE t (a INTEGER)")
        conn.execute("INSERT INTO t VALUES (1)")        # ⭐ 这就是「写」
        conn.commit()
        bad = _cf._prod_db_writes([(str(db), conn)])
        assert bad, ("⛔⛔ 喂了「**数据目录 + 真库名 + 真写**」却没报 ⇒ 本闸是空满足！")
        assert bad[0][1] >= 1, "⛔ 报出来了但 `total_changes` 是 0：%r" % (bad,)
    finally:
        conn.close()


def test_guard_passes_on_readonly(tmp_path, monkeypatch):
    """⭐⭐ 反向夹逼：**同一个路径，但只读** ⇒ 必须**放行** ✓

    ⚠ 这一条**不能省** —— ⭐ 若只测「写会红」，就分不清「判据」与「**凡该路径就红**」；
    ⚠ 而后者会让本闸**误红**（⭐ 本仓大量测试合法地读生产库）✓
    """
    db = _arm(monkeypatch, tmp_path)
    c = sqlite3.connect(str(db))
    c.execute("CREATE TABLE t (a INTEGER)")
    c.commit()
    c.close()
    conn = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
    try:
        conn.execute("SELECT * FROM t").fetchall()      # ⭐ 只读
        assert not _cf._prod_db_writes([(str(db), conn)]), (
            "⛔ 只读却被判成「写了」⇒ ⭐ 本闸**太宽**，会误红合法测试 ✓")
    finally:
        conn.close()


def test_guard_passes_on_cache_under_data_dir(tmp_path, monkeypatch):
    """⭐⭐⭐ **本会话实测逼出来的那一条**：⭐ **数据目录下的【缓存库】⇒ 必须放行** ✓

    ⚠ 第一版只写 `("FinAgentData",)` ⇒ 第一次全套就误报
    `…\\cache\\cache.db ⇒ total_changes=6`；⚠ 而写缓存**就是缓存自己的测试在做的事**
    ⇒ ⭐ 那是「设计如此」⇒ ⛔ 不是事故 ✓
    ⇒ ⭐ 本断言**锁住**那个口径：**光在数据目录下、名字不是真库 ⇒ 放行** ✓
    """
    marker = "PRODFAKE_CACHE_" + str(tmp_path.name)
    monkeypatch.setattr(_cf, "PROD_DB_DIR_MARKERS", (marker,))
    monkeypatch.setattr(_cf, "PROD_DB_NAMES", ("market_data.db",))   # ⚠ 真库名，但下面那个不是
    d = tmp_path / marker
    d.mkdir(parents=True, exist_ok=True)
    cache = d / "cache.db"                                          # ⭐ 缓存名 ≠ 真库名
    conn = sqlite3.connect(str(cache))
    try:
        conn.execute("CREATE TABLE c (a INTEGER)")
        conn.execute("INSERT INTO c VALUES (1)")
        conn.commit()
        assert not _cf._prod_db_writes([(str(cache), conn)]), (
            "⛔ 数据目录下的**缓存库**被当成生产库 ⇒ ⭐ 本闸会**误红**"
            "（⚠ 本会话实测过一次：`cache/cache.db ⇒ total_changes=6`）✓")
    finally:
        conn.close()


def test_guard_ignores_paths_outside_the_dir(tmp_path, monkeypatch):
    """⭐ 反向：**不**在数据目录下，即使叫那三个真库名 ⇒ 放行（⚠ 那正是 `tmp_path` 的用法）✓"""
    monkeypatch.setattr(_cf, "PROD_DB_DIR_MARKERS", ("ABSENT_DIR_XYZ",))
    monkeypatch.setattr(_cf, "PROD_DB_NAMES", ("market_data.db",))
    db = tmp_path / "market_data.db"
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("CREATE TABLE t (a INTEGER)")
        conn.execute("INSERT INTO t VALUES (1)")
        conn.commit()
        assert not _cf._prod_db_writes([(str(db), conn)]), (
            "⛔ 不在数据目录下也被报了 ⇒ ⭐ 目录标记的匹配坏了 ✓")
    finally:
        conn.close()
