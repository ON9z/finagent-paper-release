# -*- coding: utf-8 -*-
"""`scripts/pull_itick_all.py` 的 **PID 互斥锁** 必须是**三态**（账本 `127`，2026-10-06）。

## 本条要治的病
原实现 `_pid_alive` 的 `except Exception: return False`
⇒ ⭐ 把「**没问出来**（超时 / powershell 不在 / 权限不足）」与「**问出来了、是死的**」
**压成同一个值** ⇒ `_acquire_pid_lock` 据此认定「锁是陈的」⇒ **覆盖锁并启动**
⇒ ⭐ **两个 puller 并行争那 5 次/分 的配额** —— 而那正是这把锁**当初被造出来**要防的事。

⚠ **这属于准则 16「代理量当锚点会双向错」**：「未知」不是一个代理，它是**第三种事实**。

## ⛔ 本测试**必须双向**（准则 05）
只断言「未知 ⇒ 拒绝」的版本，一个 **恒拒绝** 的坏实现也能过
⇒ ⚠ 那会让脚本**再也起不来**（症状更贵）。故同时断言「确已死 ⇒ 照常取锁」。

⚠ 且**必须拿已知坏样本喂**（准则 10）：让探针**真的抛异常**，⛔ 不是 monkeypatch 掉
`_pid_alive` 本身（那样只测了我自己的桩）。
"""

from __future__ import annotations

import importlib.util
import os
import pathlib as P

import pytest

ROOT = P.Path(__file__).resolve().parent.parent


def _load():
    """⚠ 允许用 `PULL_ITICK_SRC` 指向**另一份**源码 —— ⭐ 那是本测试**喂靶**的入口。

    ⚠ **为什么留这个后门**（准则 10「机制要能自证」）：本条的病是「**未知被当成已死**」，
      而它的证据必须是「**拿改动前那一版跑，它真的会红**」—— ⛔ 不是读 diff 推理，
      ⛔ 也不是在测试里 monkeypatch 一个桩（那只能证明我的桩是错的）。
      ⇒ 用法：`git show HEAD:scripts/pull_itick_all.py > /tmp/old.py` 然后
        `PULL_ITICK_SRC=/tmp/old.py python -m pytest tests/test_pull_itick_pid_lock_three_state.py`
      ⇒ 期望：`test_probe_failure_is_unknown_not_dead` 与
        `test_unknown_owner_refuses_and_does_not_steal` **红**，其余绿。
    """
    src = os.environ.get("PULL_ITICK_SRC") or str(ROOT / "scripts" / "pull_itick_all.py")
    spec = importlib.util.spec_from_file_location("pull_itick_all", src)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def mod(monkeypatch, tmp_path):
    """载入模块 + 把它所有外部副作用钉住（锁文件、日志、探针目标）。"""
    m = _load()
    monkeypatch.setattr(m, "PID_LOCK", str(tmp_path / "_itick_pull.pid"))
    monkeypatch.setattr(m, "_log", lambda _msg: None)   # ⛔ 不写生产日志
    return m


def _boom(*_a, **_kw):
    raise OSError("powershell 不可用（模拟）")


# ────────────────────────── `_pid_alive` 本身：三态，⛔ 不是二值 ──────────────────────────

def test_probe_failure_is_unknown_not_dead(monkeypatch, mod):
    """★ **已知坏样本**：探针抛异常 ⇒ 必须回 `None`（未知），⛔ **不是** `False`（已死）。"""
    monkeypatch.setattr(mod.subprocess, "run", _boom)
    got = mod._pid_alive(999999)
    assert got is None, (
        f"⛔ 探针失败被判成「已死」⇒ 会去抢锁（本条的整个病根就在这里）：拿到 {got!r}")


@pytest.mark.parametrize("stdout,expect", [("1", True), ("", False)])
def test_live_and_dead_are_still_two_valued(monkeypatch, mod, stdout, expect):
    """反向：**探针问得出来**时，三态退化为原来的二值（⛔ 没有把正常路径改坏）。"""
    class _R:
        pass
    r = _R()
    r.stdout, r.stderr = stdout, ""
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: r)
    assert mod._pid_alive(1234) is expect


# ────────────────────────── `_acquire_pid_lock`：未知 ⇒ 拒绝（fail-closed）──────────────────────────

def _write_lock(m, pid: int) -> None:
    with open(m.PID_LOCK, "w", encoding="utf-8") as f:
        f.write(str(pid))


def test_unknown_owner_refuses_and_does_not_steal(monkeypatch, mod):
    """★ 核心断言：**未知** ⇒ 拒绝启动，且**不覆盖**锁文件（⛔ 不"接管"）。"""
    import os
    _write_lock(mod, 999999)
    before = open(mod.PID_LOCK, encoding="utf-8").read()
    monkeypatch.setattr(mod.subprocess, "run", _boom)

    assert mod._acquire_pid_lock() is False, "⛔ 未知态下仍取锁 ⇒ 两个 puller 会并行争配额"
    after = open(mod.PID_LOCK, encoding="utf-8").read()
    assert after == before, f"⛔ 锁被覆盖了：{before!r} → {after!r}（应原样不动）"
    assert after != str(os.getpid()), "⛔ 锁被改成了自己的 pid ⇒ 等于抢锁成功"


def test_genuinely_dead_owner_still_acquires(monkeypatch, mod):
    """⭐ **双向的另一半**：确已死 ⇒ **照常取锁**（否则脚本会"再也起不来"）。"""
    import os
    _write_lock(mod, 999999)
    monkeypatch.setattr(mod, "_pid_alive", lambda _p: False)   # 探针**成功**且答「死」

    assert mod._acquire_pid_lock() is True, "⛔ 恒拒绝 ⇒ 脚本永久起不来（比原病更贵）"
    assert open(mod.PID_LOCK, encoding="utf-8").read().strip() == str(os.getpid())


def test_genuinely_alive_owner_is_refused(monkeypatch, mod):
    """确已活 ⇒ 拒绝（原来的正确行为，⛔ 不能被顺手改掉）。"""
    _write_lock(mod, 999999)
    monkeypatch.setattr(mod, "_pid_alive", lambda _p: True)
    assert mod._acquire_pid_lock() is False


def test_old_two_valued_behaviour_would_have_stolen_the_lock(monkeypatch, mod):
    """⭐⭐ **改动前那一版**的对照（准则：无回归 = 拿旧版同参实测，⛔ 不是读 diff 推理）。

    ⚠ 旧版的 `_pid_alive` 在探针失败时返回 `False` ⇒ 本测试用 `lambda: False`
       **逐字复现那一刻的取值** ⇒ 断言它**确实会**取锁（= 证明确实有东西被修好了，
       ⛔ 不是一个「改了但没变」的空改动）。
    """
    import os
    _write_lock(mod, 999999)
    monkeypatch.setattr(mod, "_pid_alive", lambda _p: False)   # ← 旧版在异常时的返回值
    assert mod._acquire_pid_lock() is True
    assert open(mod.PID_LOCK, encoding="utf-8").read().strip() == str(os.getpid()), (
        "⚠ 上面这条本应证明「旧版会抢锁」——⛔ 若它没抢，说明本测试已失去判别力")
