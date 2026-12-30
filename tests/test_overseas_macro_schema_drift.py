# -*- coding: utf-8 -*-
"""`observation_overseas_macro` 的 **schema 漂移**守卫 —— 一个连丢 5 个交易日的静默故障。

## 缺陷（2026-09-20 发现并修复）
`src/data/overseas_macro.py` 的写路径是：
```python
    c.execute(SCHEMA)          # ← CREATE TABLE IF NOT EXISTS
    c.execute(INSERT_SQL)      # ← INSERT OR REPLACE ...(date, ..., au_futures_close,
                               #    ag_futures_close, ...) —— **显式点名 18 列**
```
`CREATE TABLE IF NOT EXISTS` 对**已存在**的表是**空操作** ⇒ 09-12 之后加进 `SCHEMA` 的
`au_futures_close` / `ag_futures_close` **从未被迁移**；而 `INSERT` 是**显式列名**
⇒ 必然抛 `OperationalError: ... has no column named au_futures_close`。

**实测（只读）**：活表 **16 列**（缺那两列）、表内**只有 1 行**（`2026-09-12`，上线当天的
手工测试，正好 16 值）。调用点 `web_server.py` 的 `except Exception: pass` 全吞
⇒ **09-14/15/16/17/18 五个交易日静默丢失、零告警**。

**⇒ 这是 `finagent-macro-gold-blindspot`（缺海外宏观/贵金属传感器）的补丁本身在流血**：
模块 docstring 明写它就是为了补那个盲区而建，而它**从建立起一次都没成功过**。

**不可自愈**：`gold_autd`/`gold_comex` 是**实时快照**，那天过了造不回来
⇒ 不回补（拿今天的实时值写成 09-14 = 伪造值代缺失值，正是本项目三病根之一）。

## 这个守卫守什么
不是「那两列存在」，而是**「SCHEMA 声明的列，活表里都有」这个不变式** ——
守**类别**（漂移），不守**形状**（那两个具体列名）。将来再加列，本守卫照样抓到。

## 已知坏版本喂靶
`test_pre_fix_path_fails_on_existing_table` **实测复刻修前路径**（只 `execute(SCHEMA)` 不迁移），
断言它**必然抛** —— 证明这套断言不是恒绿。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

# 2026-09-20 只读实测得到的**旧（漂移）活表**列序
_OLD_COLS = ["date", "gold_518880_close", "gold_518880_chg", "gold_autd", "gold_autd_chg",
             "gold_comex", "gold_comex_chg", "us2y", "us10y", "us10y_chg", "cn10y",
             "cpi_date", "cpi_release_date", "cpi_yoy", "cpi_prev", "collected_at"]

_OLD_DDL = ("CREATE TABLE observation_overseas_macro ("
            + ", ".join(f"{c} REAL" if c not in ("date", "cpi_date", "cpi_release_date",
                                                 "collected_at") else f"{c} TEXT"
                        for c in _OLD_COLS)
            + ", PRIMARY KEY (date))")


def _load(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "om_mod", str(_ROOT / "src" / "data" / "overseas_macro.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["om_mod"] = m
    spec.loader.exec_module(m)
    return m


def _fake_data(au=612.3, ag=7450.0):
    return {"gold_518880_date": "2026-09-15", "gold_518880_close": 8.94,
            "gold_518880_chg": -1.57, "gold_autd": 939.5, "gold_autd_chg": 0.01,
            "gold_comex": 4394.668, "gold_comex_chg": -0.29,
            "au_futures_close": au, "ag_futures_close": ag,
            "us2y": 4.63, "us10y": 4.96, "us10y_chg": 1.0, "cn10y": 1.6899,
            "cpi_date": "2026-08-01", "cpi_release_date": "2026-09-11",
            "cpi_yoy": 3.4, "cpi_prev": 3.4, "fetched_at": "2026-09-15T08:30:00"}


def _old_table(path: Path) -> None:
    c = sqlite3.connect(path)
    c.execute(_OLD_DDL)
    c.commit()
    c.close()


def test_pre_fix_path_fails_on_existing_table(tmp_path):
    """**已知坏版本喂靶**：复刻修前路径（`execute(SCHEMA)` 不迁移）⇒ 必须抛。

    这就是连丢 5 个交易日的机制本身。若它**不**抛，说明本文件的其余断言失去意义。
    """
    db = tmp_path / "t.db"
    _old_table(db)
    m = _load(tmp_path)
    c = sqlite3.connect(db)
    c.execute(m.SCHEMA)                       # 修前路径：对已存在的表是**空操作**
    cols = {r[1] for r in c.execute("PRAGMA table_info(observation_overseas_macro)")}
    assert "au_futures_close" not in cols, "喂靶构造失败：旧表不该有这列"
    with pytest.raises(sqlite3.OperationalError, match="no column named"):
        c.execute("""INSERT OR REPLACE INTO observation_overseas_macro
                     (date, gold_518880_close, gold_518880_chg, gold_autd, gold_autd_chg,
                      gold_comex, gold_comex_chg, au_futures_close, ag_futures_close,
                      us2y, us10y, us10y_chg, cn10y,
                      cpi_date, cpi_release_date, cpi_yoy, cpi_prev, collected_at)
                     VALUES ('2026-09-15','a','b','c','d','e','f','g','h','i','j','k','l',
                             'm','n',1.0,2.0,'o')""")
    c.close()


def test_migrate_makes_the_write_succeed(tmp_path, monkeypatch):
    """**核心判据**：旧表 + 修后路径 ⇒ 迁移补列 ⇒ 写入成功，且值正确落库。"""
    db = tmp_path / "t.db"
    _old_table(db)
    m = _load(tmp_path)
    monkeypatch.setattr(m, "DB", str(db))
    monkeypatch.setattr(m, "fetch_overseas_macro", lambda force=False: _fake_data())

    ok = m.record_overseas_macro("2026-09-15")
    assert ok is True, "修后仍写失败 ⇒ 迁移没生效"

    c = sqlite3.connect(db)
    cols = {r[1] for r in c.execute("PRAGMA table_info(observation_overseas_macro)")}
    assert {"au_futures_close", "ag_futures_close"} <= cols, f"迁移后仍缺列: {sorted(cols)}"
    row = c.execute("SELECT au_futures_close, ag_futures_close FROM observation_overseas_macro "
                    "WHERE date='2026-09-15'").fetchone()
    c.close()
    assert row == (612.3, 7450.0), f"新列的值没落对: {row}"


def test_schema_declared_columns_all_exist_after_migrate(tmp_path, monkeypatch):
    """**守类别而非形状**：`SCHEMA` 里声明的**每一列**都必须在迁移后的活表里。

    将来若有人再往 `SCHEMA` 加列，本断言自动覆盖新列 —— 不依赖硬编码的那两个名字。
    """
    db = tmp_path / "t.db"
    _old_table(db)
    m = _load(tmp_path)
    monkeypatch.setattr(m, "DB", str(db))
    monkeypatch.setattr(m, "fetch_overseas_macro", lambda force=False: _fake_data())
    m.record_overseas_macro("2026-09-15")

    declared = {ln.split()[0] for ln in m.SCHEMA.splitlines()
                if ln.strip() and not ln.strip().startswith(("CREATE", ")", "--"))
                and ln.split()[0] not in ("PRIMARY", "date")}
    c = sqlite3.connect(db)
    have = {r[1] for r in c.execute("PRAGMA table_info(observation_overseas_macro)")}
    c.close()
    missing = {d for d in declared if d not in have}
    assert not missing, (
        f"SCHEMA 声明了但活表没有的列: {sorted(missing)} —— 这就是 schema 漂移，"
        f"INSERT 会抛 'no column named' 并被静默吞掉")


def test_migrate_is_idempotent(tmp_path, monkeypatch):
    """迁移必须幂等（每次写入前都调它，不能第二次就报 duplicate column）。"""
    db = tmp_path / "t.db"
    _old_table(db)
    m = _load(tmp_path)
    monkeypatch.setattr(m, "DB", str(db))
    monkeypatch.setattr(m, "fetch_overseas_macro", lambda force=False: _fake_data())
    assert m.record_overseas_macro("2026-09-15") is True
    assert m.record_overseas_macro("2026-09-16") is True     # 第二次走同一条迁移路径
    c = sqlite3.connect(db)
    n = c.execute("SELECT COUNT(*) FROM observation_overseas_macro").fetchone()[0]
    c.close()
    assert n == 2
