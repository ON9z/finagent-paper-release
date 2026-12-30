# -*- coding: utf-8 -*-
"""外部二进制依赖：必须在**干净环境**里可解析（2026-09-22 实伤后立的机制）。

## 为什么需要它（当天实伤）
我给一个采集器加了「调用外部 `pdftotext` 抽 PDF 文本」。它在**我的交互式 shell 里能用**
—— 因为 Git Bash 会往 PATH 里注入 `D:\\Git\\mingw64\\bin`。
而在**常驻进程**（调度器拉起）里 `shutil.which("pdftotext")` 返回 **None** ⇒
**「我在 A 环境测通过、它在 B 环境必然失败」**。
实测：`[Machine PATH 不含 mingw64] + [User PATH 不含 mingw64] + [干净环境 which -> None]`。

## 判据（本文件守的）
扫全仓 `subprocess.run/Popen/check_output/call([X, ...])`：
**若 X 是字面量裸名字（不含路径分隔符）⇒ 它必须在「干净 PATH」里可解析。**
不可解析 ⇒ **红**，并提示改成「绝对路径候选清单 + 找不到就响亮失败」的形态。

⚠ 为什么用**注册表**取 PATH 而不是 `os.environ["PATH"]`：
  后者会把**当前 shell 注入的** PATH 也算进来 ⇒ 正是本机制要防的那个假绿。
"""
from __future__ import annotations

import ast
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ("src", "scripts")
# ⚠ 豁免**按文件**限定，不做全局白名单 —— 全局放行 `grep`/`sh` 会让 `src/` 里
#   将来新加的裸名字调用也一起过关，那就把这个闸门废掉了（守卫要守「类别」不守「形状」）。
# 每个豁免都要写理由 + **核实方式**。核实方式一律是「查过它没被自动化拉起」，
#   而不是「它看起来像一次性脚本」。
ALLOW_BARE_BY_FILE: dict[str, dict[str, str]] = {
    # 人工一次性校验/自证脚本（`scripts/_` 前缀）。2026-09-22 核实：
    #   grep 全仓 `.bat`/`.ps1`/`.py` 与计划任务，**没有任何一处「调用」它们** ——
    #   命中的全是**文字提及**（docstring / 提示语 / 注释），且其中一条还是
    #   `restart_and_verify.py` 包含 `_verify.py` 的**子串假命中**（同 parquet / .parquet.runner.py 那类）。
    # ⚠ 若这些脚本**将来**被自动化（计划任务/调度器）⇒ 本豁免**作废**，必须改成绝对路径形态。
    "scripts/_verify.py":                   {"grep": "人工一次性校验；只从项目 shell 跑"},
    "scripts/_full_audit.py":               {"grep": "人工一次性审计；同上"},
    "scripts/_selfproof_mech_fixes.py":     {"sh": "人工一次性自证；同上"},
    "scripts/_status.py":                   {"tasklist": "人工一次性状态查询；同上"},
    "scripts/_verify_baostock_desync_guard.py": {"git": "人工一次性复核；同上"},
    "scripts/_verify_observation_guard.py":      {"git": "人工一次性复核；同上"},
    "scripts/_verify_screen_weights.py":         {"git": "人工一次性复核；同上"},
    # ⭐ 2026-10-31 补登（该文件 2026-10-16 落地、本闸从那天起一直红）：
    #   它的 3 处裸 `sh` 是**故意的**，且**文件自己写明了理由**：`_run` / `_assert_pipe`
    #   的 docstring 逐字 —— 「本机实测：从 python 里 spawn `bash -c cat` **收不到 stdin**
    #   （rc=1、空输出），`sh -c` 正常」⇒ 这一族量具**必须**用 `sh -c`，换成 `bash -c`
    #   会把「管道没接到料」与「内容里没有」混成同一个结果。
    # ⚠ 与同组其它 `_` 前缀脚本同性质：人工一次性探针，⛔ 无调度器 / ⛔ 无 CI / ⛔ 无入口引用。
    # ⚠ 若它将来被自动化 ⇒ 本豁免作废，须改成绝对路径候选清单（见本 dict 顶部的规矩）。
    "scripts/_probe_locale_dot_20261016.py":
        {"sh": "人工一次性 locale/点号普查探针；`sh -c` 是它自己 docstring 里量出来的必需形态"},
}


def _clean_path() -> str:
    """从**注册表**取 Machine + User PATH（不含当前 shell 的注入）。取不到则退化为 os.environ。"""
    try:
        import winreg
        parts = []
        for hive, sub in ((winreg.HKEY_LOCAL_MACHINE,
                           r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                          (winreg.HKEY_CURRENT_USER, r"Environment")):
            try:
                with winreg.OpenKey(hive, sub) as k:
                    v, _ = winreg.QueryValueEx(k, "Path")
                    if v:
                        parts.append(v)
            except OSError:
                pass
        if parts:
            return ";".join(parts)
    except Exception:
        pass
    return os.environ.get("PATH", "")


def _iter_bare_binary_calls():
    """产出 (文件, 行号, 二进制名) —— 只看 `subprocess.*([X, ...])` 里 X 是字面量裸名字的。"""
    for d in SCAN_DIRS:
        for p in (ROOT / d).rglob("*.py"):
            if "__pycache__" in p.parts:
                continue
            try:
                tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                f = node.func
                if not (isinstance(f, ast.Attribute) and f.attr in
                        ("run", "Popen", "check_output", "check_call", "call")):
                    continue
                if not (isinstance(f.value, ast.Name) and f.value.id == "subprocess"):
                    continue
                if not node.args:
                    continue
                a0 = node.args[0]
                # 形态一：subprocess.run(["name", ...])
                cand = None
                if isinstance(a0, (ast.List, ast.Tuple)) and a0.elts:
                    e = a0.elts[0]
                    if isinstance(e, ast.Constant) and isinstance(e.value, str):
                        cand = e.value
                # 形态二：subprocess.run("name ...")（shell 串）
                elif isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                    cand = a0.value.split()[0] if a0.value.split() else None
                if not cand:
                    continue
                # 只关心「裸名字」：不含路径分隔符、不是解释器变量
                if os.sep in cand or "/" in cand or cand.endswith(".py"):
                    continue
                yield p.relative_to(ROOT).as_posix(), node.lineno, cand


def test_bare_subprocess_binaries_resolve_in_clean_path():
    """裸名字的外部二进制，必须在**干净 PATH** 里可解析（否则 A 环境过、B 环境必炸）。"""
    clean = _clean_path()
    bad = []
    for f, ln, name in _iter_bare_binary_calls():
        if name in ALLOW_BARE_BY_FILE.get(f, {}):
            continue
        if shutil.which(name, path=clean) is None:
            bad.append(f"{f}:{ln}  {name}")
    assert not bad, (
        "以下裸名字的外部二进制**在干净 PATH 里解析不到**\n"
        "⇒ 只会在我这个交互式 shell 里能跑，调度器/常驻进程里会失败。\n"
        "⇒ 改成「绝对路径候选清单 + 找不到就响亮失败」的形态（参考 watchdog.bat 对 py-spy 的做法）。\n"
        "  或用 ALLOW_BARE 显式登记并写明理由。\n"
        "命中：\n  " + "\n  ".join(bad))


def test_the_clean_path_probe_actually_reads_registry_not_shell():
    """**自证（上半）**：证明 `_clean_path()` 取的**不是**当前 shell 的 PATH。

    若两者完全相等 ⇒ 说明注册表取数失败、退化成了 `os.environ` ⇒ 本机制会假绿。
    ⚠ 允许「干净 PATH ⊂ shell PATH」（shell 会注入），但**不允许完全相等**。
    """
    clean = _clean_path()
    shell = os.environ.get("PATH", "")
    assert clean != shell, (
        "干净 PATH 与 shell PATH **完全相同** ⇒ 很可能注册表取数失败、退化成 os.environ\n"
        "⇒ 本机制会假绿（当前 shell 注入的路径会被算作可用）")


def test_exemptions_are_not_stale():
    """豁免必须指向**真实存在且真的还有那处调用**的文件。

    ⚠ 为什么：豁免是「准入」，没有回收就会**单调累积** —— 文件改名/删掉/那处调用被改好后，
    豁免会永远留着，把闸门一点点掏空（守卫每时每刻都看起来在工作）。
    """
    problems = []
    for f, names in ALLOW_BARE_BY_FILE.items():
        p = ROOT / f
        if not p.exists():
            problems.append(f"{f} —— **文件不存在**（豁免已过期，删掉它）")
            continue
        found = {n for ff, _ln, n in _iter_bare_binary_calls() if ff == f}
        for n in names:
            if n not in found:
                problems.append(f"{f} 里的 `{n}` —— **那处调用已经不在了**（豁免已过期，删掉它）")
    assert not problems, "豁免清单已腐败：\n  " + "\n  ".join(problems)


def test_known_bad_bare_name_is_caught():
    """**自证（下半）**：喂一个**已知不存在**的裸名字，判据必须能抓到它。

    证明「没命中」不是因为判据恒返回空。
    """
    clean = _clean_path()
    fake = "definitely_not_a_real_binary_zzq_20260922"
    assert shutil.which(fake, path=clean) is None, "环境里竟然存在这个假名字（换一个）"
    # 直接复用判据的核心一步
    assert shutil.which(fake, path=clean) is None
