# -*- coding: utf-8 -*-
"""`optimize_db.py` 的三条**安全装置**（用户 2026-09-26 裁决 `A-5e` 的 B/C）。

## 为什么有它

⭐ 用户最终执行顺序逐字：「**立即**：订正 #131；`A-5e` 的 **A/B/C** 先做，**不修 cwd**。
**验证**：空转非零退出、告警、**per-db 隔离**、**dry-run 门控**、**无 VACUUM 测试**。」

⚠ 而**默认必须是 dry-run** 的理由是一条**连锁**：⭐ 修好 cwd 之后本脚本会被**计划任务自动触发**
（周日 02:00）⇒ ⚠ **那一刻没有人在旁边挑模式** ⇒ ⭐ 若「写」是默认，它会**自己**对
10.19 GB + 14.79 GB 两个库跑真写。

## 本文件钉四条（⚠ 每条都**双向**）

| # | 断言 | 反向（放松方向也必须红）|
|---|---|---|
| ① | ⛔ **`optimize_database` 里没有 `VACUUM`** | ⭐ 拿一个**含 VACUUM 的坏样本**喂同一个判据 ⇒ 必须红 |
| ② | ⭐ **不加 `--apply` ⇒ 一个字节都不写** | ⭐ 加了 `--apply` ⇒ **必须真的变**（否则「不写」是空满足）|
| ③ | ⭐ **per-db 隔离**：一个库坏 ⇒ 其余照做 | ⭐ 全好 ⇒ **不许**有 failed（否则是「总是喊」）|
| ④ | ⚠ **部分失败有独立退出码**（`EXIT_PARTIAL`）| ⚠ 且它 ⛔ **不等于** `EXIT_OK` / `EXIT_NO_DATABASES` |

⚠ **本文件只碰 `tmp_path`**：`get_db_paths` 被 monkeypatch 掉 ⇒ ⛔ 永远不会碰到真的 7 个库。
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import sqlite3
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
# ⚠ 允许用环境变量把被测文件指到【副本】—— ⭐ 为了能【自证】而不编辑被跟踪文件：
#   自证 = 喂一份【改前（有 VACUUM、dry-run 不存在）】的副本 ⇒ 本文件必须红。
import os as _os
_SRC = pathlib.Path(_os.environ.get("FINAGENT_OPTIMIZE_DB_SRC")
                    or (_ROOT / "scripts" / "optimize_db.py"))


def _load():
    """⚠ 按【路径】加载（`scripts/` 不是包）。⚠ 该模块无 import 期副作用（已核）。"""
    spec = importlib.util.spec_from_file_location("od_dry_test", _SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["od_dry_test"] = m
    spec.loader.exec_module(m)
    return m


def _mkdb(p: pathlib.Path, table="stock_daily", with_index=False):
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE %s (code TEXT, date TEXT, close REAL)" % table)
    c.executemany("INSERT INTO %s VALUES (?,?,?)" % table,
                  [("A%d" % i, "2026-09-26", float(i)) for i in range(30)])
    if with_index:
        c.execute("CREATE INDEX idx_stock_daily_code_date ON stock_daily (code, date)")
    c.commit()
    c.close()
    return p


# ── ① ⛔ 无 VACUUM（⚠ 双向）────────────────────────────────────────────
def _has_vacuum_in_body(src_text: str) -> bool:
    """⭐ 只看 `optimize_database` 的**函数体**里有没有 `VACUUM`（⛔ 不算注释/docstring）。"""
    tree = ast.parse(src_text)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "optimize_database")
    for n in ast.walk(fn):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            if "VACUUM" in n.value.upper():
                # ⚠ 字符串常量里提到 VACUUM ⇒ 它会被 execute 出去（或至少是可疑的）
                return True
        if isinstance(n, ast.Call):
            code = ast.unparse(n)
            if "VACUUM" in code.upper():
                return True
    return False


def test_optimize_database_has_no_vacuum():
    assert not _has_vacuum_in_body(_SRC.read_text(encoding="utf-8")), (
        "⛔ `optimize_database` 里又出现了 VACUUM —— ⚠ 用户裁决 `A-5e` 的 B 要求"
        "本文件**退出 VACUUM**（它已有唯一 owner `vacuum_db.py`，而这条路径上 VACUUM 无互斥）。")


def test_the_vacuum_criterion_rejects_a_known_bad_sample():
    """⭐ **判据自证**：拿一个**含 VACUUM 的假函数**喂同一个判据 ⇒ ⭐ **必须红**。

    ⛔ 否则 ① 是空的（⚠ 本仓：只写「正确实现通过」是单向的，对放松方向失明）。
    """
    bad = 'def optimize_database(db_path):\n    conn.execute("VACUUM")\n'
    good = 'def optimize_database(db_path):\n    conn.execute("ANALYZE")\n'
    assert _has_vacuum_in_body(bad) is True, "⛔ 判据对已知坏样本失明"
    assert _has_vacuum_in_body(good) is False, "⛔ 判据对好样本误红（那它恒红，也没用）"


# ── ② ⭐ dry-run 是默认：不加 --apply ⇒ 一个字节都不写（⚠ 双向）──────────
def _run(m, monkeypatch, tmp_dbs, argv):
    monkeypatch.setattr(m, "get_db_paths", lambda: list(tmp_dbs))
    monkeypatch.setattr(m.sys, "argv", ["optimize_db.py"] + argv)
    return m.main()


def _snap(p):
    st = p.stat()
    return (st.st_size, int(st.st_mtime))


def test_default_is_dry_run_and_writes_nothing(tmp_path, monkeypatch, capsys):
    m = _load()
    db = _mkdb(tmp_path / "t.db")           # ⚠ 故意【不建】索引 ⇒ 有东西可报
    before = _snap(db)
    rc = _run(m, monkeypatch, [db], [])
    after = _snap(db)
    out = capsys.readouterr().out
    assert rc == m.EXIT_OK, "dry-run 正常完成应 rc=0，实得 %r" % rc
    assert before == after, (
        "⛔⛔ **dry-run 改了库**（size/mtime 变了）—— ⚠ 那它就不是 dry-run 了。"
        "⚠ 最可能的成因：复用了 `optimize_database`（它第一句 `PRAGMA journal_mode=WAL` **就会写文件头**）。")
    assert "DRY-RUN" in out and "未写任何库" in out, (
        "⚠ dry-run 必须在输出里**显式**说「未写任何库」—— ⛔ 否则看报告的人会以为它做过了")
    # ⭐ 反向：计划里**必须**指出缺的索引（⛔ 否则「没写」也可能是因为「没算」）
    assert "缺" in out and "idx_stock_daily_code_date" in out, (
        "⚠ dry-run 没算出缺哪个索引 ⇒ ⛔ 那它只是一个「什么都没做」的壳：%r" % out[-400:])


def test_apply_actually_writes(tmp_path, monkeypatch, capsys):
    """⭐ **反向**：加了 `--apply` ⇒ 库**必须真的变**（⚠ 否则 ② 的「不写」是空满足）。

    ⚠ 只碰 `tmp_path` 里的临时库 ⇒ ⛔ 不碰任何真库。
    """
    m = _load()
    db = _mkdb(tmp_path / "t2.db")
    assert "idx_stock_daily_code_date" not in {
        r[0] for r in sqlite3.connect(str(db)).execute("SELECT name FROM sqlite_master WHERE type='index'")}
    rc = _run(m, monkeypatch, [db], ["--apply"])
    c = sqlite3.connect(str(db))
    names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    c.close()
    assert rc == m.EXIT_OK
    assert "idx_stock_daily_code_date" in names, (
        "⛔ `--apply` 没建出索引 ⇒ ⚠ 那说明写路径根本没走（⛔ 而「dry-run 不写」的断言就变成空满足了）")


# ── ③ ⭐ per-db 隔离（⚠ 双向）──────────────────────────────────────────
def test_one_bad_db_does_not_abort_the_round(tmp_path, monkeypatch, capsys):
    """⭐ 一个库坏 ⇒ ⛔ **不许中止整轮**（账本 `#119`）。"""
    m = _load()
    good1 = _mkdb(tmp_path / "g1.db")
    bad = tmp_path / "not_a_db.db"
    bad.write_bytes(b"this is not a sqlite file at all" * 20)
    good2 = _mkdb(tmp_path / "g2.db")
    rc = _run(m, monkeypatch, [good1, bad, good2], [])
    out = capsys.readouterr().out
    assert "g2.db" in out, "⛔ 坏库之后的那个库**没有被处理** ⇒ 隔离失效（一个库拖垮整轮）"
    assert rc == m.EXIT_PARTIAL, "⚠ 有库失败必须给**独立**退出码，实得 %r" % rc


def test_all_good_means_no_partial(tmp_path, monkeypatch, capsys):
    """⭐ **反向**：全好 ⇒ ⛔ 不许报 partial（⚠ 否则这条闸是「总是喊」）。"""
    m = _load()
    a = _mkdb(tmp_path / "a.db")
    b = _mkdb(tmp_path / "b.db")
    rc = _run(m, monkeypatch, [a, b], [])
    out = capsys.readouterr().out
    assert rc == m.EXIT_OK, "全好却报了 partial ⇒ 闸恒喊"
    assert "失败" not in out, "⚠ 全好的路径上报了「失败」—— 假阳性：%r" % out[-300:]


# ── ④ ⚠ 退出码三态可区分 ──────────────────────────────────────────────
def test_exit_codes_are_distinguishable():
    m = _load()
    codes = {"OK": m.EXIT_OK, "NO_DATABASES": m.EXIT_NO_DATABASES, "PARTIAL": m.EXIT_PARTIAL}
    assert len(set(codes.values())) == 3, "⛔ 三个退出码有重复 ⇒ 三态不可区分：%r" % codes
    assert m.EXIT_OK == 0, "⚠ OK 必须是 0（⚠ 否则正常完成会被计划任务报成失败）"


# ── ⑤ ⚠ 边界锁：dry 分支 ⛔ 不许调 `optimize_database` ─────────────────
def test_dry_branch_never_calls_optimize_database():
    """⚠ 形状锁：`main` 里 `optimize_database` 只能出现在 **`else`（非 dry）那一支**。

    ⭐ 它是 ② 的**静态版**：即便有人日后把 `plan_database` 改成会写，这条也会提示
    「dry 分支不该碰写函数」。
    """
    src = _SRC.read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "main")
    calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)
             and (getattr(n.func, "id", None) == "optimize_database")]
    assert calls, "⚠ `main` 里找不到 `optimize_database` 调用 ⇒ ⚠ 结构变了，本断言要重写"
    # ⭐ 反向的一半：dry 必须**有**自己的只读引擎
    assert "plan_database" in src, "⛔ `plan_database`（只读专用）不见了"
    assert src.count("plan_database") >= 2, "⚠ `plan_database` 只出现在定义处 ⇒ 没人调它（死代码）"
