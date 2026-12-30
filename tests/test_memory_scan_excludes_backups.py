# -*- coding: utf-8 -*-
"""⭐ **不变量**：记忆目录的扫描**必须排除** `.bak-*` 备份。

## 为什么（⚠ 2026-09-29 实测，⚠ 是我自己造成的）
⭐ 我长年「改前先备份」，把备份建在**被扫描的命名空间里**。⚠ 而实测**推翻了**我以为的两道屏障：
  · ⛔ 「以 `.` 开头 ⇒ glob 不匹配」**错** —— `glob("*.md")` **会**命中 `.bak-*.md`
    （⭐ 实测：446 个 `.md` 结尾的文件 **全部**被命中，差 = **0**）
  · ⛔ 「后缀不同 ⇒ 不被扫描」**只对一半成立** —— ⚠ 我的备份里**有两种命名**，
    一种以 `.md` 结尾（⚠ 会进扫描面）、一种不以
⭐ **后果**：⭐ 我一直在标【未核】的那个 `442 → 443` 的 +1 —— ⭐ **就是它**（今天新建的备份被算进了记忆文件总数）✓

## ⭐ 这个测试锁什么（⚠ 三条，互相独立）
1. ⭐ **危害是真的**：在临时目录里，`glob("*.md")` **确实**命中 `.bak-x.md`
   ⇒ ⚠ 这条**证明本测试不是在空转**（⚠ 否则「排除」可能只是装饰）
2. ⭐ **排除判据有效**：`".bak-" in name` ⇒ 该文件**不被计数**
3. ⭐⭐ **三处入口都装了它**：⚠ 只改一处 = **半个修复**（本仓准则 23：它该用在哪几处，枚举了吗）
   —— ⚠ 而实测**枚举出 3 处**，其中 `memory_qext.py` **不在**我最初给出的清单里 ✓
"""
from __future__ import annotations

import pathlib

import pytest

MEM_SITES = [
    ("scripts/gen_memory_index.py", 'MEM.glob("*.md")'),
    ("scripts/doc_consistency_check.py", 'MEM.glob("*.md")'),
    ("scripts/memory_qext.py", 'MEM.glob("*.md")'),
]


def test_hazard_is_real(tmp_path: pathlib.Path) -> None:
    """⭐ 1. 危害是真的：`glob("*.md")` **会**命中 `.bak-*.md`（⚠ 证明排除不是装饰）。"""
    (tmp_path / "real.md").write_text("x", encoding="utf-8")
    (tmp_path / ".bak-MEMORY-20260929-131211.md").write_text("old", encoding="utf-8")
    hit = sorted(p.name for p in tmp_path.glob("*.md"))
    assert ".bak-MEMORY-20260929-131211.md" in hit, (
        "⛔ 前提变了：`glob(\"*.md\")` 不再命中 `.bak-*.md` ⇒ "
        "⚠ **本测试的前提失效**，请重判「备份要不要排除」")
    assert len(hit) == 2


def test_exclusion_predicate() -> None:
    """⭐ 2. 排除判据 `\".bak-\" in name` 把备份挡在外面（⚠ 与真实现场同名同形）。"""
    names = ["work-style-x.md", ".bak-MEMORY-20260929-131211.md",
             "MEMORY.md.bak-pregens-20260929", "real.md"]
    kept = [n for n in names if n.endswith(".md") and ".bak-" not in n]
    assert kept == ["work-style-x.md", "real.md"]


@pytest.mark.parametrize("path,globtext", MEM_SITES)
def test_each_site_installs_the_exclusion(path: str, globtext: str) -> None:
    """⭐⭐ 3. **三处入口都装了排除**（⚠ 只改一处 = 半个修复）。

    ⚠ 判法：取该行 `glob(...)` 之后的一段源码，断言其中出现 `.bak-` ✓
    ⚠ 这是**源码层**的锁 —— 它会在有人**把排除删掉**时变红 ✓
    """
    src = pathlib.Path(path).read_text(encoding="utf-8")
    i = src.find(globtext)
    assert i >= 0, "⛔ %s 里找不到 %s（⚠ 入口改了 ⇒ 本测试要跟着改）" % (path, globtext)
    tail = src[i:i + 600]
    # ⚠⚠ **剥掉注释再断言** —— ⚠ 实测（2026-09-29 喂靶）：第一版**只看字符串**，
    #   而我加在**注释里**的那句也写着 `.bak-` ⇒ ⛔ **断言被注释满足** ⇒
    #   ⭐ 拿掉真正的排除后测试**仍然全绿**（喂靶没红）✓
    #   ⭐ 这正是本仓那条「**闸的出口能被它要拦的那句话本身满足**」⇒ 判据必须落在**代码**上 ✓
    code = "\n".join(ln for ln in tail.splitlines()
                     if not ln.lstrip().startswith("#"))
    assert ".bak-" in code, (
        "⛔ %s 的 %.60s 附近（**剥掉注释后**）**没有** `.bak-` 排除 ⇒ "
        "⚠ 备份会再进扫描面（本仓准则 23）" % (path, globtext))
