# -*- coding: utf-8 -*-
"""**计数闸**：手写 PID 锁的份数只许**降**（账本 `O2`；DeepSeek 第五轮 ① 的落法）。

## 为什么是「计数」而不是「形状」

⛔ 本仓已经吃过一次「同一个概念 5 个实现」的亏 —— 而**每一份都略有不同**（打印文案、docstring、
判据），所以任何「按源码指纹比对」的判据都**必然脆**（`2724d3a` 正文自证过：五份指纹全不同）。
⭐ 可行的判据只有一个：**数份数**，钉一个**上限**，然后只许往下走。

## ⚠ 准则 13：只做准入、没有回收的守卫会【单调累积】

⇒ 所以本闸**两件都答**：
1. **准入**：份数 > 上限 ⇒ **红**（⛔ 不许新增 `CEILING` 之外的那一份）；
2. **回收**：`MIGRATION_TARGETS` 是**逐个迁走的名单** —— ⚠ 每迁走 1 份，就把 `CEILING` 减 1。
   ⭐ 谁负责清：**迁走这份的那个人**（名单写在代码里，⛔ 不活在对话里）。

## 判据口径（⚠ 写死会腐烂，这里是**派生的**）

数的是：全仓 `def _acquire_lock` 的**定义处个数** —— 那是这套「裸 PID 文件 + 判活 + 删陈旧 +
`open(x)`」协议在**本仓的名字**。
⚠ **不数**这两处，它们是**内核锁**（好的那种）：`src/web_server.py` 的 `_acquire_instance_lock` ·
`src/utils/atomic_state.py` 的 `state_lock`。⭐ 它们是**迁移的目的地**，不是对象。
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# ⚠ 2026-09-27 实测的**上限**。⭐ 每迁走 1 份 ⇒ 把这个数减 1（⛔ 只许减、不许加）。
#    2026-10-05：`collect_concept_boards_ths.py` 已迁到 `src/utils/resource_lock.py` ⇒ 5→4。
CEILING = 4

# ⭐ 回收名单：这 4 份各是谁，迁走一份就删一行。
MIGRATION_TARGETS = [
    "backfill_fund_holdings_2016.py",
    "src/data/market/limitup_pool.py",
    "src/data/market/limitup_pool_mairui.py",   # ⚠ 异种实现（mtime 判据 + 非独占写 + 异常即放行）
    "src/data/market/limitup_pool_ths.py",
]

# ⚠ 不算的路径（内核锁的目的地 + 测试自己 + 归档/临时）
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", "logs", "docs"}


def _handrolled_sites() -> list:
    """全仓 `def _acquire_lock` 的定义处（⚠ **普查，⛔ 不抽查**）。"""
    out = []
    for p in ROOT.rglob("*.py"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"^\s*def _acquire_lock\s*\(", txt, re.M):
            out.append((p.relative_to(ROOT).as_posix(), txt[:m.start()].count("\n") + 1))
    return sorted(out)


def test_handrolled_count_does_not_grow():
    """⭐ 准入：⛔ 不许新增第 6 份。"""
    sites = _handrolled_sites()
    assert len(sites) <= CEILING, (
        "⛔ 手写 PID 锁有 %d 份 > 上限 %d ⇒ 新增了第 %d 份。\n"
        "   ⇒ 请改用 src/utils/resource_lock.py（内核锁、准入闸门、按数据窗口命名）：\n"
        "      with resource_lock(window_lock_path(LOCK_DIR, 源名, 窗口)) as got:\n"
        "          if not got: return 2   # ⛔ 拿不到就退出\n"
        "   ⭐ 本闸的判据是**份数**，⛔ 不是源码指纹（五份本来就全不一样）\n"
        "   ⚠ 新增处：%s" % (len(sites), CEILING, len(sites) - CEILING + 1,
                          [s for s in sites if s[0] not in MIGRATION_TARGETS]))


def test_migration_list_matches_reality():
    """⚠ 回收：名单必须与实测一致 —— 否则「谁负责清」就答不出来了（准则 13）。"""
    sites = {f for f, _ in _handrolled_sites()}
    listed = set(MIGRATION_TARGETS)
    unlisted = sorted(sites - listed)
    gone = sorted(listed - sites)      # ⭐ 已迁走的（好方向）
    assert not unlisted, (
        "⛔ 有 %d 份手写锁没进回收名单：%s\n"
        "   ⇒ 要么把它迁到 resource_lock，要么显式登记进 MIGRATION_TARGETS（⛔ 别让它成为无名对象）"
        % (len(unlisted), unlisted))
    assert len(sites) <= CEILING, "⚠ 份数与上限不一致（见上一条）"
    if gone:
        # ⭐ 迁走了 ⇒ 必须把 CEILING 与名单一起改小，否则闸会**松掉**
        pytest.fail(
            "✅ 已有 %d 份迁走（%s）⇒ ⚠ 请把 CEILING 从 %d 减到 %d、并从 MIGRATION_TARGETS 删掉这几行。\n"
            "   ⛔ 不改的话，闸就有 %d 个空位 ⇒ 会**静默放行**新的手写锁。"
            % (len(gone), gone, CEILING, len(sites), len(gone)))
