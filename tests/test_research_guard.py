# -*- coding: utf-8 -*-
"""`src.research.guard` + `resource_lock(on_unavailable="deny")` 的判据（R0a）。

每条断言咬一个失效方向：

- 环境不满足（Python ≠3.11 / psutil 缺失）⇒ `ResearchEnvError`，且 body **一行都没执行**；
- 拿不到锁 ⇒ `ResearchGuardDenied.rc == 78`，且 body **一行都没执行**（标志位证明）；
- 内存低于地板 ⇒ `rc == 79`，且锁被**释放**（不是「拒绝后还占着」）；
- 正常 ⇒ yield 的 dict 含 `cap_mb`（默认 `free_floor_mb=4096`）；
- `guarded_child_cmd` 形状：mem_guard 在前、`--` 分隔、cap 在正确位置；
- `resource_lock(on_unavailable="deny")`：正常 True；被另一 fd 持有时 False；非法取值 ValueError。
"""
from __future__ import annotations

import sys

import pytest

from src.research import guard as guard_mod
from src.research.guard import (
    ResearchEnvError,
    ResearchGuardDenied,
    assert_research_env,
    guarded_child_cmd,
    research_guard,
)
from src.utils.resource_lock import resource_lock, window_lock_path


def test_assert_research_env_returns_versions():
    info = assert_research_env()
    assert set(info) == {"python", "pandas", "psutil"}
    assert info["pandas"] and info["psutil"]


def test_env_wrong_python_raises_and_body_never_runs(tmp_path, monkeypatch):
    """⛔ 默认 python(3.14) 没有 psutil ⇒ 入口必须按版本拒绝，且 body 一行不跑。"""
    monkeypatch.setattr(sys, "version_info", (3, 14, 0, "final", 0))
    ran = {"body": False}
    with pytest.raises(ResearchEnvError) as ei:
        with research_guard("env-py", wait_s=0, lock_dir=str(tmp_path), free_floor_mb=1):
            ran["body"] = True
    assert ran["body"] is False
    assert ei.value.rc == 80, "ResearchEnvError 必须带 rc=80（与 78/79 并列）"


def test_env_missing_psutil_raises_and_body_never_runs(tmp_path, monkeypatch):
    """psutil 缺失时 mem_guard 只 warning 就放行 ⇒ 研究入口必须 fail-closed。"""
    monkeypatch.setitem(sys.modules, "psutil", None)
    ran = {"body": False}
    with pytest.raises(ResearchEnvError):
        with research_guard("env-psutil", wait_s=0, lock_dir=str(tmp_path),
                            free_floor_mb=1):
            ran["body"] = True
    assert ran["body"] is False
    assert not issubclass(ResearchEnvError, ResearchGuardDenied), "两种失败原因不得混用"


def test_lock_denied_rc78_and_body_never_runs(tmp_path):
    job = "job-78"
    path = window_lock_path(str(tmp_path), "research", job)
    ran = {"body": False}

    with resource_lock(path, timeout_s=0) as got:
        assert got is True, "测试自身必须先把同一把锁拿在手上"
        with pytest.raises(ResearchGuardDenied) as ei:
            with research_guard(job, wait_s=0, lock_dir=str(tmp_path), free_floor_mb=1):
                ran["body"] = True

    assert ei.value.rc == 78
    assert ran["body"] is False, "拿不到锁时 body 不得执行"


def test_low_memory_rc79_and_lock_is_released(tmp_path):
    job = "job-79"
    path = window_lock_path(str(tmp_path), "research", job)

    with pytest.raises(ResearchGuardDenied) as ei:
        with research_guard(job, wait_s=0, lock_dir=str(tmp_path),
                            free_floor_mb=10 ** 9):
            raise AssertionError("内存低于地板时 body 不得执行")
    assert ei.value.rc == 79

    # 拒绝后锁必须已释放 —— 否则研究翼会被一次内存拒绝永久锁死
    with resource_lock(path, timeout_s=0) as got:
        assert got is True, "rc=79 后锁未释放"


def test_normal_yields_metadata(tmp_path):
    with research_guard("job-ok", wait_s=0, lock_dir=str(tmp_path),
                        free_floor_mb=1, cap_mb=1234) as info:
        assert info["cap_mb"] == 1234
        assert info["free_mb"] >= 1
        assert info["lock_path"].endswith(".lock")


def test_default_floor_allows_5000mb(tmp_path, monkeypatch):
    """默认 `free_floor_mb`（4096）必须让 5000MB 放行。

    ⚠ 把默认值改回 1200 时，本用例仍绿（5000>1200）；真正咬住默认值的是下面那条
    `2000MB` ⇒ 默认 ≤2000 时它会变红。
    """
    monkeypatch.setattr(guard_mod, "_free_mb", lambda: 5000.0)
    with research_guard("f9-allow", wait_s=0, lock_dir=str(tmp_path)) as info:
        assert info["free_mb"] == 5000.0


def test_default_floor_denies_2000mb(tmp_path, monkeypatch):
    """默认 4096 下，2000MB 必须 rc=79 —— 这条在默认被改回 1200 时变红。"""
    monkeypatch.setattr(guard_mod, "_free_mb", lambda: 2000.0)
    ran = {"body": False}
    with pytest.raises(ResearchGuardDenied) as ei:
        with research_guard("f9-deny", wait_s=0, lock_dir=str(tmp_path)):
            ran["body"] = True
    assert ei.value.rc == 79
    assert ran["body"] is False


def test_env_is_checked_before_taking_the_lock(tmp_path, monkeypatch):
    """本进程先持有同一把 `research__*` 锁，再以错误 Python 版本 + wait_s=0 进入：

    必须是 `ResearchEnvError`（rc=80），⛔ 不是「等锁超时 ⇒ rc=78」。
    这才能证明 env 检查发生在取锁**之前**。
    """
    lock_dir = str(tmp_path)
    path = window_lock_path(lock_dir, "research", "env-order")
    monkeypatch.setattr(sys, "version_info", (3, 14, 0, "final", 0))
    with resource_lock(path, timeout_s=0) as got:
        assert got is True, "测试自身必须先把同一把 research 锁拿在手上"
        with pytest.raises(ResearchEnvError) as ei:
            with research_guard("env-order", wait_s=0, lock_dir=lock_dir):
                raise AssertionError("env 不合格时 body 不得执行")
    assert ei.value.rc == 80


def test_guarded_child_cmd_shape():
    cmd = guarded_child_cmd("py", "src.research.scan", "--x", "1", cap_mb=1234)
    assert cmd == ["py", "-X", "utf8", "-m", "src.utils.mem_guard",
                   "--max-rss-mb", "1234", "--",
                   "py", "-X", "utf8", "-m", "src.research.scan", "--x", "1"]
    assert cmd.index("src.utils.mem_guard") < cmd.index("--"), "mem_guard 必须在 -- 之前"
    assert cmd[cmd.index("--max-rss-mb") + 1] == "1234"


def test_resource_lock_deny_mode_two_fds(tmp_path):
    path = str(tmp_path / "x.lock")
    with resource_lock(path, timeout_s=0) as first:
        assert first is True
        with resource_lock(path, timeout_s=0, on_unavailable="deny") as second:
            assert second is False, "被另一 fd 持有时 deny 模式必须 yield False"
    # 释放后应能再拿到
    with resource_lock(path, timeout_s=0, on_unavailable="deny") as again:
        assert again is True


def test_resource_lock_rejects_illegal_on_unavailable(tmp_path):
    with pytest.raises(ValueError):
        with resource_lock(str(tmp_path / "y.lock"), on_unavailable="allow"):
            pass
