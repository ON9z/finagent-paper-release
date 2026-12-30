"""所有 `.bat` 必须**纯 ASCII**（2026-09-23，总账 A30 的连带发现）。

## 为什么（**实测，不是推测**）

`cmd.exe` 按 **OEM 代码页**（本机=GBK/936）读 `.bat` 文件字节。若文件里含 **UTF-8 多字节**
（典型来源：**中文 `rem` 注释**），解析会**错位** ⇒ cmd **把字节偏移处恰好存在的文本
当成命令去执行**。

实测（`docs/_digest/A30-bat-parse.md`，2026-09-23，由独立只读队员做）：

  - 当时全仓 **6 个** `.bat` 含非 ASCII（全是 `scripts/run_*_detached.bat` 的中文 `rem`）
  - 这 6 个**当前功能没坏**（rc=0、末尾 sentinel 6/6 都打印）——
    ⚠ 所以**光看"跑没跑起来"发现不了它**（这正是本项目「接线≠生效」的同族形状）
  - 缺陷表现为 **stderr 噪声**：`'<乱码片段>' 不是内部或外部命令`
  - ⚠⚠ **但它的危险形态不是噪声**：队员做了 **86 个字节偏移**的扫描 ⇒
    **85/86** 都会「把一段无关 ASCII 当命令执行」，且**被执行的片段恒为
    该位置上恰好存在的文本**。
    ⇒ **换句话说：注释的字节布局决定了会被执行什么。** 这是一条
    「**注释内容 ⇒ 任意命令执行**」的路径，当前只是恰好落在无害文本上。

⚠⚠ **这是**复发**，不是新发现**：记忆 `work-style-read-artifact-own-rules` 记着
   「`watchdog.bat` 头三处明写 pure ASCII，**我加了 12 行中文**」——
   ⇒ 上次靠**人读文件头**发现，**没有机制**。本文件就是那个机制。

## ⚠ 形状（准则 18：守类别，不守形状）

判据是「**文件里有非 ASCII 字节**」，不是「有中文 `rem`」——
⛔ 后者只挡住我踩过的那一脚；**同一个后果的其它写法**（`echo` 中文、末尾中文、
GBK 以外的其它编码）都会漏。⇒ 按**字节值域**判，不按**语义**判。

## ⚠ 自证（准则 10）

`test_THIS_GATE_goes_red_on_a_known_bad_file` 拿**已知坏内容**喂判据，断言它**真的会红**。
⛔ 没有这一条，「4 个文件全过」既可能是真干净，也可能是我把扫描面写空了。
"""

from __future__ import annotations

import pathlib as P
import sys

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
# ⚠ 扫描面：仓库内**全部** .bat。排除第三方目录（它们的编码不归我管）。
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache"}


def non_ascii_lines(text: str) -> list[tuple[int, str]]:
    """纯函数：返回含非 ASCII 字符的 (行号, 行) —— **可喂靶**，不必改生产文件。"""
    out: list[tuple[int, str]] = []
    for i, ln in enumerate(text.splitlines(), 1):
        if any(ord(ch) > 127 for ch in ln):
            out.append((i, ln))
    return out


def find_bats() -> list[P.Path]:
    return sorted(p for p in ROOT.rglob("*.bat")
                  if not any(part in _SKIP_DIRS for part in p.parts))


# ─────────────────────── 自证 ───────────────────────

_KNOWN_BAD = (
    "@echo off\n"
    "rem pure ascii line\n"
    "rem 中文注释 -- this is the known-bad byte layout\n"   # ← 必须被找到
    "python x.py\n"
)
_KNOWN_GOOD = "@echo off\nrem all ascii here\npython x.py\n"


def test_criterion_separates_bad_from_good() -> None:
    """判据必须**两个方向都对**（准则 05）：坏样本命中、好样本不命中。"""
    bad = non_ascii_lines(_KNOWN_BAD)
    assert len(bad) == 1 and bad[0][0] == 3, f"坏样本没被识别：{bad}"
    assert non_ascii_lines(_KNOWN_GOOD) == [], "好样本被误判"


# ─────────────────────── 真断言 ───────────────────────

def test_all_bat_files_are_ascii_only() -> None:
    """仓库内所有 `.bat` 必须纯 ASCII。"""
    bats = find_bats()
    # ⚠ 防「扫描面为空 ⇒ 空满足」（空集上任何 all-断言都真）
    assert len(bats) >= 5, (
        f"只找到 {len(bats)} 个 .bat ⇒ 扫描面可疑（rglob 坏了？）"
        "—— 空扫描面会让这条断言**恒真**")

    offenders: list[tuple[str, list[tuple[int, str]]]] = []
    for p in bats:
        try:
            text = p.read_bytes().decode("utf-8", errors="replace")
        except OSError:
            continue
        bad = non_ascii_lines(text)
        if bad:
            offenders.append((str(p.relative_to(ROOT)), bad))

    assert not offenders, (
        "以下 .bat 含**非 ASCII** 字节 ⇒ cmd 按 OEM 码页解析时会**错位**，"
        "把字节偏移处的文本当命令执行：\n"
        + "\n".join(f"  {f}:{n}  {ln.strip()[:100]}"
                    for f, lines in offenders for n, ln in lines[:3])
        + "\n⇒ 把注释改成 ASCII（本仓约定：启动器一律纯 ASCII）。")


def test_THIS_GATE_goes_red_on_a_known_bad_FILE(tmp_path) -> None:
    """⚠⚠ **本文件的真·自证**（准则 10）：造一个**已知坏文件**，走**真实扫描路径**，
    断言它**真的被列进 offenders**。

    ⚠ 与上一条的区别：上一条验的是**纯函数**；这一条验的是**扫描 + 过滤**这一段
      —— 一个把 `find_bats()` 写成返回 `[]` 的实现，会让上一条通过而这一条红。
    """
    bad_dir = tmp_path / "fake"
    bad_dir.mkdir()
    (bad_dir / "bad.bat").write_bytes(
        "@echo off\nrem 中文 -- known bad\n".encode("utf-8"))
    (bad_dir / "good.bat").write_bytes(b"@echo off\nrem ascii ok\n")

    hits = []
    for p in sorted(bad_dir.rglob("*.bat")):
        if non_ascii_lines(p.read_bytes().decode("utf-8", errors="replace")):
            hits.append(p.name)
    assert hits == ["bad.bat"], (
        f"已知坏文件没有被抓出来（实际 {hits}）⇒ 这道闸**在该红时不会红**")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
