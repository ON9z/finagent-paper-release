# -*- coding: utf-8 -*-
"""`check_fetch_status.py` 的**写能力必须被钉死**（账本 `122`）。

## 缺陷

一个**只读语义**的检查脚本持有一个**可写**连接（`sqlite3.connect(DB)`，无 `mode=ro`）。
⚠ 残余风险（台账逐字）：「一个只读语义的检查脚本用了**可写连接** ⇒ 若将来有人往里加写语句，
它会**静默真写生产库**。」

## ⭐ 形状来自 2026-09-27 的 DeepSeek 咨询（⚠ 提问已抽象化，落盘 `docs/audit-staleness-20260925/`）

> 它给的顺序是 **「更窄等价物 > 静态闸 > 注释」** ⇒ ⭐ 本修**三件都做了**：
> ① **更窄**：主连接 `mode=ro` ⇒ **写不进去**（⛔ 不是靠自觉）；
> ② ⚠ **换不掉的那一处**：判断「库是否被写者占用」**必须**可写 ——
>    ⭐ **只读连接测不出写锁**（`BEGIN IMMEDIATE` 在 `mode=ro` 上以「readonly database」失败，
>    ⚠ **那与「被锁定」无法区分** ⇒ 会把探针变成假阳性）⇒ ⭐ 单独建/单独关，**缩到 3 行**；
> ③ **静态闸**：本文件。

## 自证（⛔ 不是"我说它会红"）

`test_guard_is_not_vacuous` 拿**已知坏样本**（含 `INSERT` 的合成源码 + 一个可写的模块级连接）喂
⇒ ⭐ **必须报出来**。
"""
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "check_fetch_status.py"

WRITE_VERBS = ("INSERT", "UPDATE", "DELETE", "CREATE ", "ALTER", "DROP", "REPLACE ",
               "VACUUM", "ATTACH", "REINDEX")


def _write_statements(tree) -> list:
    """返回 `(行号, 片段)`：源码里出现的【写语句】（⚠ 大小写不敏感 + 去掉注释）。"""
    bad = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            up = n.value.upper()
            for v in WRITE_VERBS:
                if v in up:
                    bad.append((getattr(n, "lineno", -1), n.value.strip()[:60]))
                    break
    return bad


def _writable_connects(tree) -> list:
    """返回**没有 `mode=ro`** 的 `sqlite3.connect(...)` 的行号。"""
    out = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if not (isinstance(f, ast.Attribute) and f.attr == "connect"):
            continue
        src = ast.unparse(n)
        if "mode=ro" not in src:
            out.append((getattr(n, "lineno", -1), src[:80]))
    return out


def test_no_write_statements():
    tree = ast.parse(TARGET.read_text(encoding="utf-8"))
    bad = _write_statements(tree)
    assert not bad, "⛔ 一个只读脚本里出现了写语句: %s" % bad


def test_main_connection_is_readonly():
    """⭐ 模块级的那个连接必须是 `mode=ro`（⛔ 不是靠「我不会写」）。"""
    src = TARGET.read_text(encoding="utf-8")
    m = re.search(r"^c = sqlite3\.connect\((.*)\)\s*$", src, re.M)
    assert m, "⚠ 找不到模块级连接 `c = sqlite3.connect(...)` —— 结构变了，请更新本测试"
    assert "mode=ro" in m.group(1), "⛔ 主连接不是只读的（账本 122 的残余在这里）"


def test_write_capability_is_confined_to_one_place():
    """⚠ **反向**：可写连接不是【不许有】，是【必须只在一处】——
    因为「库是否被写者占用」这件事**只读连接测不出来**（见文件头）。"""
    tree = ast.parse(TARGET.read_text(encoding="utf-8"))
    w = _writable_connects(tree)
    assert len(w) == 1, "⛔ 可写连接有 %d 处（应恰好 1 处: 锁探针）: %s" % (len(w), w)


# ── 自证 ───────────────────────────────────────────────────────────────────
def test_guard_is_not_vacuous():
    """⭐ 拿**已知坏样本**喂同一组判据 ⇒ 必须报出来（⛔ 否则「零命中」与「没跑」不可分）。"""
    bad_src = (
        "import sqlite3\n"
        "c = sqlite3.connect('x.db')\n"                      # ⚠ 少了 mode=ro
        "c.execute('INSERT INTO t VALUES (1)')\n"            # ⚠ 写语句
    )
    t = ast.parse(bad_src)
    assert _write_statements(t), "⛔ 判据对写语句失明"
    assert _writable_connects(t), "⛔ 判据对可写连接失明"

    good_src = (
        "import sqlite3\n"
        "c = sqlite3.connect('file:x.db?mode=ro', uri=True)\n"
        "c.execute('SELECT 1 FROM t')\n"
    )
    t2 = ast.parse(good_src)
    assert not _write_statements(t2), "⚠ 好样本被误判（⛔ 别把闸收成噪声源）"
    assert not _writable_connects(t2)
