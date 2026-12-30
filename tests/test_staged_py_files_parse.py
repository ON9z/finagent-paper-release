# -*- coding: utf-8 -*-
r"""闸：**staged 的 `.py` 必须能 `ast.parse`**（⭐ 本仓的【语法门】）。

## 为什么有它 —— ⚠ 同一天四次同一种手动故障

⚠ 2026-09-27，我在**新写的脚本/测试**里**四次**用**半角 `"` 嵌在 `"` 串里**：
`_ask_deepseek_metric_20260927.py` · `_ledger_hunk_gate.py` · `test_ledger_hunk_gate.py`（**两次**）。
⚠ 后两个已在同日晚些时候**删除**（⭐ 因为本仓早有 `git_commit_scoped.py --expect-hunks` 这道
  内容级闸，而我又自建了一个平行工具 ⇒ 违反 `A22`「挂到已有通道，别新建入口」）；
⭐ **但本文件【保留】** —— 因为本仓的四道守卫（`fence_check`／`evals`／写面审计／`A86` 的 Gate G）
  **全是内容/语义门，⛔ 一道语法门都没有**，⭐ 而这一条补的正是那个空档。
⭐ 四次的报错**长得一样**（`SyntaxError: ... Perhaps you forgot a comma?`），
⚠ 而**每次我都要先怀疑一遍别处**（因为它在**别的文件**里被触发时看起来像别的问题）。

## ⭐ 为什么它是【零误拦】的闸

> **一个 `ast.parse` 不了的 `.py`，就是坏的** —— ⛔ **没有「有意如此」的情形**。
（⭐ 与 `defect_claim_gate` / `OPEN_MARKS` 那类**词表闸**形成对比：那些**各有各的漏词**，
  ⚠ 而这条**没有词表** ⇒ 也就**没有漏词面**。）

## ⚠ 它与本仓已有三道守卫的关系（⭐ 邻会话核对过）

本仓 `pre-commit` 的三道是 `fence_check` / `evals` / **写面审计**（+ `A86` 的 Gate G）——
⭐ **全是【内容/语义】门，⛔ 一道【语法】门都没有。**
⇒ ⭐ 本闸补的正是那个空档，且满足本仓那条元规则：
> **「扩展名门 ⊇ 读集」** —— ⭐ 本闸的**读集 = staged 的 `.py`**，**门 = `.py` 扩展名** ⇒ **自洽** ✅

## ⚠ 入口条件与它的守卫（准则 10）

⚠ **没有暂存差异时本闸会 skip** ⇒ ⭐ 所以 `test_predicate_rejects_known_bad_source`
**必须独立证明判据会红**（⛔ 否则那条 skip 会掩盖它坏掉）。
"""
from __future__ import annotations

import ast
import pathlib
import subprocess

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _added_or_modified_py() -> list[str]:
    """本次【暂存】里新增或修改的 `.py` 路径（⛔ 不含删除的）。

    ⚠ 用 `--diff-filter=ACMR` —— ⛔ 不取 `D`（删掉的文件当然 parse 不了）。
    """
    r = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        cwd=str(_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace")
    return [p for p in (r.stdout or "").splitlines() if p.endswith(".py")]


def _unparseable(paths: list[str]) -> list[tuple[str, str]]:
    """返回 `[(path, 错误简述)]` —— ⭐ 判据本体（⚠ 纯函数，可喂靶）。"""
    bad: list[tuple[str, str]] = []
    for p in paths:
        f = _ROOT / p
        if not f.is_file():
            continue
        try:
            ast.parse(f.read_text(encoding="utf-8", errors="replace"), filename=p)
        except SyntaxError as e:
            bad.append((p, "第 %s 行: %s" % (e.lineno, e.msg)))
    return bad


def test_staged_py_files_parse():
    paths = _added_or_modified_py()
    if not paths:
        pytest.skip("本次没有暂存的 .py 改动 ⇒ 本闸不适用"
                    "（⚠ 已由 test_predicate_rejects_known_bad_source 独立证明判据会红）")
    bad = _unparseable(paths)
    assert not bad, (
        "⛔ 暂存的 .py 里有【语法错】的：\n"
        + "\n".join("    %s  %s" % (p, w) for p, w in bad)
        + "\n  ⇒ 修法：`python -X utf8 -m py_compile <那个文件>`。\n"
          "  ⚠ 最常见的一种：**半角双引号嵌在双引号串里**（⚠ 2026-09-27 一天四次）。")


# ───────────────────── 喂靶：证明判据不是恒绿（准则 10） ─────────────────────

_BAD_SOURCES = {
    "半角引号嵌在双引号串里（⚠ 今天四次的那一种）":
        'x = "⛔ 提示语没点出"多了哪一行""\n',
    "括号没闭":
        'def f(:\n    return 1\n',
    "中文全角括号当语法括号（⚠ 常见于中文注释混排）":
        'if x ＝ 1\n    pass\n',
}


def test_predicate_rejects_known_bad_source(tmp_path, monkeypatch):
    """⭐ **自证**：三种已知坏写法**必须被 `_unparseable` 抓出来**（⛔ 不只是 `ast.parse` 会抛）。

    ⚠ 判据本体是 `_unparseable`（它会 `is_file()` 过滤、还用 `errors="replace"` 读）
    ⇒ ⭐ **只证明 `ast.parse` 会抛是不够的** —— 那证明的是**标准库**，⛔ 不是**我的判据**。
    ⚠ 所以这里 `monkeypatch` 把 `_ROOT` 指到 `tmp_path`，让判据走**真实代码路径**。
    """
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location(
        "staged_py_gate", _ROOT / "tests" / "test_staged_py_files_parse.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["staged_py_gate"] = m
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "_ROOT", tmp_path)

    for why, src in _BAD_SOURCES.items():
        (tmp_path / "bad.py").write_text(src, encoding="utf-8")
        got = m._unparseable(["bad.py"])
        assert got, "⛔ 判据对已知坏写法【失明】：%s" % why
        assert got[0][0] == "bad.py", "⚠ 判据报错了文件：%r" % (got,)


def test_predicate_accepts_a_healthy_file():
    """⭐ **双向**：⛔ 别把它做成「永远报错」。"""
    assert _unparseable(["src/web_server.py"]) == [], "⚠ 一个好文件被判坏了"
