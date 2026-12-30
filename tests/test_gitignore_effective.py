# -*- coding: utf-8 -*-
"""`.gitignore` 是否**真的生效** —— 守「已被跟踪但本该忽略」的文件（2026-09-20）。

## 缺陷（本次审查实测）
`.gitignore` 里写着
```
generated_factors/.tmp_*.parquet
generated_factors/*.parquet
```
**但 `git ls-files` 仍列出 11 个 `.parquet`** ⇒ 规则形同虚设。

**根因（经典）**：`.gitignore` **只对「未跟踪」的文件生效**。
一个文件一旦被 `git add` 过，`.gitignore` 对它**永久无效** —— 除非显式 `git rm --cached`。
⇒ 「加了规则」≠「规则生效」。**两者之间的差 = 存量。**

**实测代价**：`.git` 实测 **1.45 GiB in-pack**，其中最大单对象
`generated_factors/df.parquet` **841.98 MB**（仓库只有 5 天历史）——
**数据文件进了代码仓库**，且**一旦进历史就很难拔**（要重写历史）。

## 为什么这是「机制」而不只是「记忆」
把这条写成 docstring 只有读本文件的人看得到（= `work-style-alarm-inside-writer` 的同族病）。
写成**测试**则每次 `pytest` 都会跑 ⇒ **规则与存量不符时立刻红**。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent


def _run(*args: str) -> str:
    return subprocess.run(args, cwd=str(_ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def _ignored_patterns() -> list[str]:
    """`.gitignore` 里的非注释、非空行。"""
    gi = _ROOT / ".gitignore"
    if not gi.exists():
        return []
    out = []
    for ln in gi.read_text(encoding="utf-8", errors="replace").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and not s.startswith("!"):
            out.append(s)
    return out


def test_no_tracked_file_is_actually_ignored():
    """**核心判据**：`.gitignore` 声明的模式，不得仍然匹配**已被跟踪**的文件。

    `git ls-files -i -c --exclude-standard` 专门列「**被跟踪、却又被 ignore**」的文件 ——
    这正是「加了规则但没 `git rm --cached`」的精确形状。
    （`-i` 需要 `-c`，见 git 文档；两者并用才列已跟踪的忽略项。）
    """
    out = _run("git", "ls-files", "-i", "-c", "--exclude-standard")
    offenders = [l for l in out.splitlines() if l.strip()]
    assert not offenders, (
        "以下文件**已被 git 跟踪，却又匹配 .gitignore** ⇒ 规则对它们无效（只防新增，不治存量）。\n"
        "修法：`git rm --cached <file>`（**保留工作区文件**，只从索引移除）。\n"
        + "\n".join(f"  - {f}" for f in offenders[:20])
    )


def _biggest_blobs() -> list[tuple[int, str]]:
    packs = list((_ROOT / ".git" / "objects" / "pack").glob("*.idx"))
    out_pairs: list[tuple[int, str]] = []
    for idx in packs:
        for line in _run("git", "verify-pack", "-v", str(idx)).splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[1] == "blob":
                try:
                    out_pairs.append((int(parts[2]), parts[0]))
                except ValueError:
                    continue
    out_pairs.sort(reverse=True)
    return out_pairs


# 已知**存量**大对象（09-20 审查实测）。它们已在历史里, 拔掉要 `git filter-repo`（破坏性, 需人工点头）。
# ⇒ 列在此处让本条**只对新增大对象报红**, 不因存量常红（常红的守卫会被忽略, 见 work-style-guard-must-fail-on-known-bad）。
_KNOWN_LEGACY_BLOBS = {
    "9648dd54f5fc9491a4c65fd03f62a97facc990ba": "generated_factors/df.parquet 841.98 MB",
    "ef453e68117b6ef7a0a9ba95bff0eeb2d795dc48": ".tmp_*.parquet 169.00 MB",
    "3ee57e0c7e79d167318b47812aec13463e4ce7de": ".tmp_*.parquet 167.46 MB",
    "aeac1a2946113317d92624578efbc9e820732ad0": ".tmp_*.parquet 166.36 MB",
    "384cafaacfc988895f1f4598dcdf0f29fa828b09": ".tmp_*.parquet 160.28 MB",
    "c62cfd991fc466c5197625157637527035cbf993": ".tmp_*.parquet 75.02 MB",
    "8b54e912a58d097b20a12efde526128cc923b067": ".tmp_*.parquet 55.22 MB",
    "cde2b9eda1ad11737f4c0a09a6af56e58de24dba": ".tmp_*.parquet 34.38 MB",
    "6372175d947f2b7585fe078e5d595fd10cf99ff0": ".tmp_*.parquet 33.21 MB",
    "0b73f557b188466ac36efc90c4f09eba46fce739": ".tmp_*.parquet 16.61 MB",
}

_HUGE_MB = 100


def test_git_history_has_no_new_huge_blob():
    """**量化守卫**：`.git` 里不得**新增** > 100 MB 的单对象。

    阈值 100 MB 远高于任何合理的源码/文本/小 JSON, 远低于实测 841.98 MB 的 parquet。
    **守「类别」不是「文件名」** —— 换个名字的大文件同样会红。

    ⚠ 已知的 10 个历史存量列在 `_KNOWN_LEGACY_BLOBS` 里 ⇒ **不因存量常红**（常红=被忽略），
      但要 `git filter-repo` 才能拔（破坏性, 需人工点头）。**新增的大对象一定红。**
    """
    blobs = _biggest_blobs()
    if not blobs:
        pytest.skip("无 pack 或解析不出 blob ⇒ 本条不适用")
    new_big = [(s, h) for s, h in blobs
               if s / 1024 / 1024 >= _HUGE_MB and h not in _KNOWN_LEGACY_BLOBS]
    if new_big:
        mb, h = new_big[0]
        raise AssertionError(
            f".git 里有**新增**的 {mb:.1f} MB 单对象（{h[:12]}）⇒ 又有大文件进了历史。\n"
            f"这类对象一旦进历史就拔不掉（要 `git filter-repo` 重写, 破坏性）。\n"
            f"预防：`.gitignore` **加规则的同时** `git rm --cached` 存量。")
    legacy = [(s, h) for s, h in blobs if h in _KNOWN_LEGACY_BLOBS]
    if legacy:
        pytest.xfail(f"仅剩已知历史存量 {len(legacy)} 个（最大 "
                     f"{legacy[0][0]/1024/1024:.1f} MB）⇒ 需 `git filter-repo` 才能拔, 待人工点头")
