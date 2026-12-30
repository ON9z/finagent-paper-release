# -*- coding: utf-8 -*-
"""`A76` 的限损探针（DeepSeek 2026-09-27 的 `(ii)`）：**假闸有没有被接到执行入口上**。

## 背景（⚠ 一句话）

`scripts/gen_memory_index.py` 的 `--check` **恒返回 0**（它不做任何比较、脚本里没有 `sys.exit`），
⚠ **而它的 docstring 自称「CI/巡检用」** ⇒ ⭐ 风险 = **将来有人把它当 CI 判据接进去，
就得到一道【永远不红的闸】**（⚠ 本仓已有教训：`events_status` 对「跑了但 0 产出」报 `ok`）。

⭐ **而今天没有活洞**：真正的过期闸在 `scripts/doc_consistency_check.py`
（它**自己会比较**，且 **`.githooks/pre-commit:228` 带 `--strict` 调它**）。

⚠ **本文件【不改那个脚本】** —— ⭐ 那是 DeepSeek 明确排除的（`A` 案：重复建设 + 语义分叉；
⚠ 且「把『永不红』改成『**可能误红**』**风险更高**：误红会阻塞提交、诱发绕过、侵蚀信任」）。
⇒ ⭐ 所以本探针**只观测、只告警** ✓

## 它判什么（⚠ 与注释区分开）

⭐ **「真调用」的定义**：入口文件里出现 `gen_memory_index.py` **且那一行不是注释**
（⚠ 本仓 `.githooks/pre-commit:208` 就有一处**注释**里提到它 —— 那不是接线）。
⇒ 判据 = **真调用的处数 == 0**（⚠ 下界断言：入口文件本身必须找到，否则是扫描器坏了）。

⚠ 只读；⛔ 不跑任何入口、⛔ 不改任何文件。
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⭐ 执行入口：钩子 + 批处理/脚本 + CI（⚠ 本仓没有 CI，但列上以防将来加）
ENTRY_DIRS = [".githooks", ".github/workflows"]
ENTRY_GLOBS = ["*.bat", "*.ps1", "*.sh", "*.cmd"]

FAKE = "gen_memory_index"
REAL = "doc_consistency_check"          # ⭐ 真闸（对照用）
MIN_ENTRIES = 5                         # ⚠ 下界：入口文件不得少于这个（⛔ 防扫描器坏了）


def _entry_files() -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for d in ENTRY_DIRS:
        p = ROOT / d
        if p.is_dir():
            out += [x for x in p.rglob("*") if x.is_file()]
    for g in ENTRY_GLOBS:
        out += list(ROOT.glob(g))
    return sorted({x for x in out if x.is_file()})


def _is_comment(line: str, path: pathlib.Path) -> bool:
    """⭐ 判那一行是不是注释（⚠ 只按【行首形态】判，够用且不会误伤）。"""
    s = line.strip()
    if path.suffix in (".bat", ".cmd"):
        return s.upper().startswith("REM") or s.startswith("::") or s.startswith(":")
    # sh / ps1 / 无扩展名（钩子）
    return s.startswith("#")


def _hits(name: str) -> tuple[int, int]:
    """返回 (真调用处数, 注释处数)。"""
    real = comment = 0
    for p in _entry_files():
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for ln in txt.splitlines():
            if name not in ln:
                continue
            if _is_comment(ln, p):
                comment += 1
            else:
                real += 1
    return real, comment


def test_census_is_not_vacuous():
    """⭐ 下界：入口文件必须找得到 —— ⛔ 「没扫到」不等于「没有」."""
    files = _entry_files()
    assert len(files) >= MIN_ENTRIES, (
        "⛔ 只找到 " + str(len(files)) + " 个执行入口文件（下界 " + str(MIN_ENTRIES) + "）"
        "⇒ ⭐ 扫描器很可能坏了（路径/glob），⛔ 这个通过是无意义的")
    # ⭐ 反向：真闸必须出现在入口里（⚠ 否则扫的是个空集）
    real, _c = _hits(REAL)
    assert real >= 1, (
        "⛔ 真闸 `" + REAL + "` 在入口里【一处真调用都没有】—— ⚠ 要么它真的被摘了（那是大事），"
        "要么本扫描器坏了。⭐ 两种都要人看，⛔ 不许静默通过")


def test_fake_gate_is_not_wired_into_entrypoints():
    """⭐ 核心断言：**假闸的【真调用】必须 = 0**（⚠ 注释里提到不算接线）。"""
    real, comment = _hits(FAKE)
    assert real == 0, (
        "⛔⛔ `" + FAKE + "` 被执行入口【真的调用了 " + str(real) + " 处】 —— "
        "⭐ 而它的 `--check` **恒返回 0**（不做比较、没有 `sys.exit`）\n"
        "⇒ ⚠ 这就是 `A76` 描述的那个风险落地了：**一道永远不红的闸被接进了入口**。\n"
        "⇒ ⭐ 处置（⚠ 按 `A76` 的裁决）：⛔ **不要**给它加出口码（那会把「永不红」换成「可能误红」，"
        "而误红会阻塞提交、诱发绕过）；⭐ 正确做法是**把它摘掉**、改用真闸 "
        "`" + REAL + "`（⚠ 它自己会比较）✓\n"
        "⚠ 而注释里提到它的处数 = " + str(comment) + "（⚠ 那不是接线）")


def test_guard_fails_on_known_bad(tmp_path, monkeypatch):
    """⭐⭐ 自证：拿【已知坏样本】喂上面那条断言 ⇒ 必须真的红。

    ⚠ 做法：造一个临时的入口文件，里面**真的**调假闸（⛔ 不碰任何真文件），
      并把扫描根换到 tmp_path ⇒ ⭐ 断言必须红。
    """
    me = __import__("sys").modules[__name__]
    (tmp_path / ".githooks").mkdir()
    (tmp_path / ".githooks" / "pre-commit").write_text(
        "#!/bin/sh\n"                       # ⭐ 真调用（非注释）
        "python scripts/gen_memory_index.py --check || exit 1\n",
        encoding="utf-8")
    (tmp_path / "doc_consistency_check.py").write_text("x", encoding="utf-8")
    monkeypatch.setattr(me, "ROOT", tmp_path)
    # ⚠ 下界也要放下，否则先撞下界断言、测不到核心那条
    monkeypatch.setattr(me, "MIN_ENTRIES", 0)
    try:
        test_fake_gate_is_not_wired_into_entrypoints()
    except AssertionError as e:
        assert "真的调用了" in str(e), "⛔ 红了但不是因为核心断言：%s" % str(e)[:80]
        return
    raise AssertionError("⛔⛔ 喂了已知坏样本却【没红】= 空满足！")
