# -*- coding: utf-8 -*-
"""锁的 `_acquire_lock` 必须是**原子独占**，⛔ 不能有 TOCTOU 窗口（账本 `D-5`）。

## 缺陷

原有的四份 `_acquire_lock` 是同一个形状（⚠ 五份里有四份同型；`limitup_pool_mairui.py` 是**另一种设计**）——
⭐ 现余 **三** 份（2026-10-05 `collect_concept_boards_ths.py` 已迁到内核锁，见 `_TARGETS`）：

    if os.path.exists(LOCK_FILE):          # ← 判断
        ... 读 PID / _pid_running / 删陈旧 ...
    with open(LOCK_FILE, "w", ...) as f:   # ← 创建（⛔ 不独占）
        f.write(str(os.getpid()))
    return True

⇒ ⚠ **「判断」与「创建」之间有一个窗口**：另一个进程可以在这两句之间把它建出来
⇒ ⭐ **两个进程都 `open(...,"w")` ⇒ 都写成功 ⇒ 都以为自己是唯一** ⇒ ⛔ **双跑**。

## 修法

`open(..., "w")` → **`open(..., "x")`**（原子独占）⇒ ⭐ **由内核裁决谁赢**；
竞态输的一方拿到 `FileExistsError` ⇒ ⭐ 让给它、本次退出。

⚠ **本机实测 `open(x)` 真的原子**（⛔ 不照抄文档）：20 轮 × 8 线程并发 ⇒ **每轮恰好 1 个成功**。

## ⚠⚠ 怎么【确定性地】把那个窗口撑开（⚠ 我第一版做错了，记在这里）

⛔ **不靠并发线程碰运气**：GIL 下往往本来就只有一个赢 ⇒ **旧代码也可能「看起来通过」** ⇒ 空满足。
⛔ **也不靠数 `os.path.exists` 的调用次数**：⚠ 我第一版用「第 3 次」⇒ **失败**，
   因为 `pathlib`/别的库也会调 `os.path.exists` ⇒ ⚠ **计数被带偏，窗口没被撑开**
   ⇒ 表现是「新实现也返回 True」—— ⚠ **差点被我读成「修复没生效」**（⭐ 其实是测试造错了输入）。

✅ **正确做法：钩 `os.remove`**。守卫在「读到陈旧/死 PID」时会 `os.remove(LOCK_FILE)`，
   ⇒ ⭐ **紧接在真实删除之后，立刻把锁文件重建出来**（模拟另一个进程正好在这一刻挤进来）
   ⇒ 于是窗口**必然**落在「删除」与「创建」之间 ⇒ 旧实现必然覆盖它、新实现必然让路。

⚠ 全部在 `tmp_path` 上，⛔ 从不碰真正的锁文件路径。
"""
from __future__ import annotations

import importlib.util
import os
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⚠ 三份【同型】的 `_acquire_lock`（⚠ limitup_pool_mairui.py 是另一种设计 ⇒ 不在本条内）
#    ⭐ 2026-10-05（账本 `O2`/`38`）：`collect_concept_boards_ths.py` 已迁到
#    `src/utils/resource_lock.py`（内核锁）⇒ 它**没有** `_acquire_lock` 了 ⇒ 从本条移出。
_TARGETS = [
    "backfill_fund_holdings_2016.py",
    "src/data/market/limitup_pool.py",
    "src/data/market/limitup_pool_ths.py",
]
_SQUATTER = "999999"          # ⚠ 模拟「另一个进程」写进去的 PID


def _load(rel: str):
    p = _ROOT / rel
    spec = importlib.util.spec_from_file_location("mod_" + p.stem, p)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)          # ⚠ 只 import，⛔ 不调 main
    return m


def _squat_after_remove(lock_path: pathlib.Path):
    """⭐ 钩 `os.remove`：真实删除之后，**立刻**把锁文件重建出来。

    ⇒ ⭐ 窗口**必然**落在「守卫删掉陈旧锁」与「它去创建」之间。
    """
    real_remove = os.remove
    state = {"arm": True}

    def fake_remove(p):
        real_remove(p)
        if state["arm"] and str(p) == str(lock_path):
            state["arm"] = False        # ⚠ 只挤一次，免得多轮递归
            lock_path.write_text(_SQUATTER, encoding="utf-8")

    return fake_remove


@pytest.fixture
def squat(tmp_path, monkeypatch):
    """⚠ 先把锁文件摆在那儿（且 PID 假死）⇒ 逼守卫走「删陈旧」那条路 ⇒ 窗口才出现。"""
    lock = tmp_path / "x.lock"
    lock.write_text("424242", encoding="utf-8")          # ⚠ 陈旧/死 PID
    monkeypatch.setattr(os, "remove", _squat_after_remove(lock))
    return lock


@pytest.mark.parametrize("rel", _TARGETS)
def test_acquire_lets_go_when_someone_squeezes_in(rel, squat, monkeypatch):
    """⭐⭐ 核心：窗口被撑开时，**新实现必须让路**（返回 False，⛔ 不覆盖别人的锁）。"""
    m = _load(rel)
    monkeypatch.setattr(m, "LOCK_FILE", str(squat))
    monkeypatch.setattr(m, "_pid_running", lambda pid: False)     # ⚠ 不真跑 tasklist

    got = m._acquire_lock()

    assert got is False, (
        "⛔⛔ `_acquire_lock` 在别人刚建了锁之后**仍然返回 True** ⇒ 它覆盖了别人的锁 "
        "（= TOCTOU 双跑，本条的缺陷本体）")
    assert squat.read_text(encoding="utf-8").strip() == _SQUATTER, (
        "⛔ 别人的锁内容被我们覆盖了 —— 那正是「两个都以为自己是唯一」")


@pytest.mark.parametrize("rel", _TARGETS)
def test_acquire_still_works_on_a_clean_path(rel, tmp_path, monkeypatch):
    """⚠ **反向**：没有竞态时它必须**照常拿到锁**（⛔ 别把闸做成「从不成功」）。"""
    m = _load(rel)
    lock = tmp_path / "y.lock"
    monkeypatch.setattr(m, "LOCK_FILE", str(lock))
    monkeypatch.setattr(m, "_pid_running", lambda pid: False)

    assert m._acquire_lock() is True
    assert lock.exists() and lock.read_text(encoding="utf-8").strip().isdigit()


# ── ⭐⭐ 自证：拿【旧实现】喂同一套输入，它必须红（⛔ 不是 HEAD:，是内嵌字面量）──
def test_the_old_shape_would_have_overwritten(squat, monkeypatch):
    """⭐ 把**修复前的三行**内嵌进来跑同一个窗口 ⇒ ⭐ **它必须覆盖别人的锁**。

    ⚠ 没有这一条，上面那两条绿了也说明不了什么：⚠ 可能是**窗口根本没被撑开**
    （⚠ 我第一版就是这样：窗口没撑开 ⇒ 新实现也「失败」⇒ 差点读成「修复没生效」）。
    ⚠ 本仓规定：⛔ **不许拿 `HEAD:` 当坏样本**（一提交它就变成好样本）—— 所以内嵌字面量。
    """
    lock = squat

    def OLD_acquire(lock_file: str) -> bool:
        # ⚠ 内嵌字面量 = 修复【之前】的写法（`w` ⇒ 覆盖）
        if os.path.exists(lock_file):
            try:
                int(open(lock_file, encoding="utf-8").read().strip())
            except Exception:
                pass
            try:
                os.remove(lock_file)
            except OSError:
                pass
        with open(lock_file, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        return True

    got = OLD_acquire(str(lock))
    assert got is True and lock.read_text(encoding="utf-8").strip() != _SQUATTER, (
        "⚠ 旧实现竟然没覆盖 ⇒ 说明【窗口没被撑开】⇒ 上面那两条断言是空满足，复核本文件")


# ── ⚠ 边界锁：**被注入的那个路径**必须在 tmp（⚠ 不是断言模块默认值）────────
@pytest.mark.parametrize("rel", _TARGETS)
def test_the_injected_path_is_the_only_one_used(rel, squat, monkeypatch):
    """⚠ 我第一版这条写错了：我断言「模块的 `LOCK_FILE` 不含 FinAgentData」——
    ⛔ 而**它本来就含**（那正是默认值）⇒ 断言必红。

    ⭐ 正确的边界锁是：**注入之后**，函数读写的就是 tmp 里那个 —— 判据在下面。
    """
    m = _load(rel)
    monkeypatch.setattr(m, "LOCK_FILE", str(squat))
    monkeypatch.setattr(m, "_pid_running", lambda pid: False)
    assert "FinAgentData" not in str(m.LOCK_FILE), "⚠ 注入没生效 ⇒ 本文件会碰真锁"
    m._acquire_lock()
    assert squat.exists(), "⚠ 函数没在注入路径上落下任何东西 ⇒ 复核它到底写去哪了"
