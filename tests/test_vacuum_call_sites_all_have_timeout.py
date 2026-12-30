# -*- coding: utf-8 -*-
"""**每一个** `VACUUM` 调用点都必须能等锁、且失败有声（账本 `#131` 的残余 / 准则 23）。

## 为什么有这个文件（⚠ 这才是本条真正的病）

⭐ 台账 `#131` 记录过一件事：**一个 VACUUM 调用点连 `busy_timeout` 都没有**，
⇒ 别人持锁时它**立刻抛**，再被 `except: pass` **静默吞掉** ⇒ ⛔ **「VACUUM 从来没生效过，而没人知道」**。

⚠ 而当时的修法是**只修了被点名的那一处**（`src/agent/data_lifecycle.py`），
⭐ 并在注释里如实留下「**残留（⛔ 未做）**」—— ⭐ **那正是准则 17 说的「半个修复」**。
⭐⭐ 而**同一个病灶在仓库里可能有第二个、第三个调用点** —— ⭐ **判据该被用在【几处】？**
本文件就是回答这个问题的：**普查**每一个调用点，而不是修完一处就走。

## 判据（⚠ 按调用点，⛔ 不按文件）

> 一个 `VACUUM` 调用点合格 ⇔ **同一个连接上**先出现过
> `busy_timeout` / `timeout=` 中的**任一**（= 它**会等锁**，⛔ 不是立刻抛）。
> ⚠ **失败有声**（⛔ 不许裸 `except: pass`）无法用 AST 可靠判定 ⇒ 只作为**人工复核清单**打印。

## 自证

`test_guard_is_not_vacuous` 拿**已知坏样本**（一个没有 timeout 的 VACUUM 连接）喂 ⇒ **必须报出来**。
"""
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ("src", "scripts")
ROOT_PY = tuple(ROOT.glob("*.py"))

# ⚠ 允许**点名**豁免（⚠ 每条都要写理由，⛔ 不许默默加）
KNOWN_EXEMPT: dict[str, str] = {}


def _py_files():
    out = [p for d in SCAN_DIRS for p in (ROOT / d).rglob("*.py")]
    out += [p for p in ROOT_PY]
    return sorted(set(out))


def _vacuum_sites(path: Path):
    """返回 `(行号, 该行之前的源码文本)` —— ⚠ **只用 AST 找真正的 `execute/executescript("...VACUUM...")`**。

    ⛔ 第一版我用正则在**所有字符串**里找 VACUUM ⇒ ⚠ **把 docstring 和注释里提到 VACUUM 的地方
    全算成了调用点**（实测假阳性：`scripts/_ask_deepseek_a5.py` 的 docstring、`vacuum_db.py` 的模块头…）
    ⇒ ⭐ 正是本仓「**探针把注释当代码**」那族。⭐ 且我**先人读了一条**才没把那个假数字报出去。
    """
    try:
        src = path.read_text(encoding="utf-8")
    except Exception:
        return []
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    out = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if not (isinstance(f, ast.Attribute) and f.attr in ("execute", "executescript")):
            continue
        if not n.args:
            continue
        a0 = n.args[0]
        if isinstance(a0, ast.Constant) and isinstance(a0.value, str) \
                and re.search(r"\bVACUUM\b", a0.value, re.I):
            line = getattr(n, "lineno", -1)
            seg = src[:sum(len(x) + 1 for x in src.split("\n")[:line - 1])]
            out.append((line, seg))
    return out


def _has_wait_hint(seg: str) -> bool:
    """⭐ 该调用点**之前**是否出现过「会等锁」的设置（⚠ 同文件内的近似判定）。

    ⛔⛔ **必须【先去掉注释】再判** —— 这一条是被【喂靶】逼出来的：
      第一版直接 `re.search` 整段 ⇒ ⚠ **我为这处修复加的那段注释里就写着 `timeout=30`**
      ⇒ ⭐ **把 `timeout=30` 从代码里删掉、注释留着，闸照样绿** ⇒ ⛔ **判据被注释空满足**。
      ⭐ 这正是「**可被空满足的判据**」那族（本仓 `work-style-vacuous-criterion-census`）。
    """
    code = re.sub(r"#[^\n]*", "", seg)          # ⚠ 去掉行注释（⚠ 近似：字符串里的 # 也会被去掉，可接受）
    return bool(re.search(r"busy_timeout|timeout\s*=", code))


def _find_vacuum_offenders():
    bad, ok = [], []
    for p in _py_files():
        rel = p.relative_to(ROOT).as_posix()
        for line, seg in _vacuum_sites(p):
            if rel in KNOWN_EXEMPT:
                continue
            (ok if _has_wait_hint(seg) else bad).append((rel, line, seg[-160:]))
    return bad, ok


def test_every_vacuum_site_can_wait_for_the_lock():
    bad, ok = _find_vacuum_offenders()
    assert ok, "⚠ 一个 VACUUM 调用点都没扫到 ⇒ ⛔ 「零命中」与「没扫到」不可区分，先核本测试的扫法"
    assert not bad, (
        "⛔ 这些 VACUUM 调用点【没有设置等锁】(busy_timeout / timeout=) ⇒ 别人持锁时会立刻抛，"
        "⚠ 而它很可能被 except 静默吞掉 ⇒ 「从来没生效过而没人知道」:\n  "
        + "\n  ".join("%s:%d" % (r, l) for r, l, _ in bad))


def test_the_known_good_sites_are_named():
    """⭐ 把**合格清单也打印出来**（⚠ 反向：⛔ 别只报坏的 —— 那看不出「扫到了几个」）。"""
    bad, ok = _find_vacuum_offenders()
    for r, l, _ in ok:
        # ⚠ 2026-10-05：原为 `print("  ✓ …")` —— ⛔ 裸 pytest 的 stdout 是 cp936，
        #   `✓`(U+2713) **不在 cp936 里** ⇒ `UnicodeEncodeError` ⇒ 本测试**在自动通路外全红**
        #   （⚠ 本仓 `.githooks/pre-commit` 带 `-X utf8` ⇒ 它绿 ⇒ 这正是
        #   「一条存在但不在自动通路上的断言 = 不存在」的反面：**红只出现在没人跑的那条路上**）。
        #   ✅ 改成 ASCII ⇒ 两条通路同绿（⚠ 改的是**打印**，判据本体一字未动）。
        print("  [OK] %s:%d" % (r, l))
    assert ok


def test_guard_is_not_vacuous():
    """⭐ 拿**已知坏样本**喂同一组判据 ⇒ 必须报出来。"""
    bad_src = 'c.execute("VACUUM")'
    good_src = 'c = sqlite3.connect(p)\nc.execute("PRAGMA busy_timeout=30000")\nc.execute("VACUUM")'
    assert not _has_wait_hint(bad_src), "⛔ 判据对「没有等锁」失明"
    assert _has_wait_hint(good_src), "⚠ 好样本被误判（⛔ 别把闸收成噪声源）"
