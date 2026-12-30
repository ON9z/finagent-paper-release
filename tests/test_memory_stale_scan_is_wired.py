# -*- coding: utf-8 -*-
"""记忆库陈旧待办扫描器（`A45` 修法 ③）的**接线自证** —— ⛔ 只读，⛔ 不碰记忆库。

## 为什么需要这条测试（⭐ 本仓明训）

⭐ 「**一条不在自动通路上的断言 = 不存在**」 —— 一个只在需要时才手动跑的扫描器，
⭐ 与「没写」等价 ✓ ⇒ ⭐ 故把它接进 `pre-commit` 的守卫表，
⚠ 而那条卫表**有它自己的自检**（`tests/test_precommit_guard_list_entries_exist.py`）⇒
⭐ 本文件的存在本身就是那个自检要的东西 ✓

## ⚠ 它断言什么、⛔ 不断言什么

· ⭐ **断言**：扫描器**跑得起来** + **下界成立**（记忆文件数 ≥ 100）·
  ⭐ 且**判据是「未勾清单项」**（⛔ 不是标题里的「待办」二字）✓
· ⛔ **不断言**：「未勾项 = 0」—— ⚠ 那是**内容属性**、会随新记忆变化；
  ⭐ 拿它当断言会把一个**观测**钉成**门禁**（⚠ 本仓「观测≠门禁」）✓
  ⭐ 而那件事已经**由 `A45` 的修法①从源头处理**（被替代的那份移出了活跃命名空间）✓
"""
from __future__ import annotations

import importlib.util
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load():
    sp = importlib.util.spec_from_file_location("mss", ROOT / "scripts" / "memory_stale_scan.py")
    m = importlib.util.module_from_spec(sp)
    sys.argv = ["mss"]
    sp.loader.exec_module(m)
    return m


def test_scanner_runs_and_floor_holds():
    """⭐ 下界断言：⚠ 「没跑到」≠「通过」（⭐ 本仓：一个数出来的闸必须断言下界）。"""
    m = _load()
    if not m.MEM.is_dir():
        # ⚠ 别的机器上没有这个记忆库 ⇒ 明确 skip，⛔ 不许静默通过
        import pytest
        pytest.skip("本机无记忆库目录 ⇒ 本条不适用（⛔ 这不是通过）")
    rows = m.scan(m.MEM)
    n = len(list(m.MEM.glob("*.md")))
    assert n >= m.MIN_FILES, "⛔ 只扫到 %d 个记忆文件（下界 %d）⇒ 这是读失败" % (n, m.MIN_FILES)
    assert isinstance(rows, list)


def test_criterion_is_unchecked_items_not_titles():
    """⭐⭐ **反向断言**：判据必须是**未勾清单项** ——
    ⚠ `A45` 的订正逐字：「判据**不能只数『标题带待办词』的文件数**
    （**改标题即可满足 ⇒ 可被优化掉的阈值**）」✓
    ⇒ ⭐ 故本测试锁住：⛔ 扫描器里**不许**出现「按标题判」的形状 ✓
    """
    src = (ROOT / "scripts" / "memory_stale_scan.py").read_text(encoding="utf-8")
    assert "\\[ \\]" in src or "[ ]" in src, "⛔ 判据不是「未勾清单项」"
    # ⚠ 标题型判据的指纹：拿文件名/首行去 match「待办」二字
    bad = [ln.strip() for ln in src.splitlines()
           if "待办" in ln and "match" in ln and not ln.strip().startswith("#")]
    assert not bad, "⛔ 出现了按标题判的写法（= `A45` 订正点名的那个可被优化掉的阈值）：\n  " + "\n  ".join(bad)
