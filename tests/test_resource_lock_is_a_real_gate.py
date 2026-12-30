# -*- coding: utf-8 -*-
"""`src/utils/resource_lock.py` —— **准入闸门**的判据（账本 `O2`，2026-09-27）。

## 判什么（⚠ 每条都对着一个**已实测**的失效方向）

| 失效方向 | 本文件的判据 |
|---|---|
| **① TOCTOU**：`open(x)` 只保证「创建」那一刻唯一，**挡不住「先删后建」** —— B 的 `os.remove` 落在 A 建锁之后 ⇒ 删掉 A 刚拿到的锁 ⇒ **双方都持有** | `test_the_old_pidfile_algorithm_is_still_broken`（**自证**：拿旧算法喂同一组输入 ⇒ 必须双持）+ `test_second_process_is_refused`（新实现不许双持） |
| **② PID 复用 ⇒ 锁永不释放** ⇒ 采集被静默跳过 | `test_holder_death_releases_the_lock`（**持有者被 kill** ⇒ 下一个必须立刻拿到） |
| **③ 误拒**（准入闸门最怕的：该采的数据没采到，而源会到期） | `test_different_windows_do_not_block_each_other`（⭐ 锁名 = **数据窗口**，⛔ 不是脚本名） |
| **④ unlink 造双持**（持锁期间 unlink ⇒ 后来的进程在**同一路径**建出**另一个 inode** ⇒ 两个 inode 的持有者都算持有） | `test_lock_file_is_not_removed_on_release` |
| **⑤ 机制不可用变成静默** | `test_mechanism_unavailable_is_audible`（⚠ 放行 **且** 留 warning） |

## ⚠⚠ 仪器：必须用**真子进程**

本仓 `tests/test_atomic_state.py:139` 逐字：「**同进程内 `msvcrt.locking` 不是真互斥，测不出竞争**」
⇒ ⛔ 用线程测 `msvcrt` 会**假绿**。本文件凡测互斥的，**一律 `subprocess`**。

## 自证（⛔ 不是「我说它会红」）

`test_the_old_pidfile_algorithm_is_still_broken` 把**旧算法**（`exists → 读 PID → 判死 → remove → open(x)`）
抽出来喂同一组输入 ⇒ ⭐ **必须复现双持**。它红了就说明我的「旧算法有洞」这个前提**不成立**，
那本模块就没有存在理由 —— 这是本文件的**入口条件**。
"""
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

_CHILD = textwrap.dedent('''
    import sys, time
    sys.path.insert(0, r"{root}")
    from src.utils.resource_lock import resource_lock
    with resource_lock(r"{path}") as got:
        print("GOT", got, flush=True)
        if got:
            time.sleep(30)
''')

# 旧算法（= 本仓 5 份 `_acquire_lock` 的形状），⚠ 只用于**自证**它真的有洞
_OLD_ALGO = textwrap.dedent('''
    def old_acquire(LOCK_FILE, _pid_running):
        if os.path.exists(LOCK_FILE):
            try:
                pid = int(open(LOCK_FILE, encoding="utf-8").read().strip())
                if _pid_running(pid):
                    return False
            except Exception:
                pass
            try:
                os.remove(LOCK_FILE)
            except OSError:
                pass
        try:
            with open(LOCK_FILE, "x", encoding="utf-8") as f:
                f.write(str(os.getpid()))
        except FileExistsError:
            return False
        return True
''')


def _run_child(path: Path, timeout_wait: float = 25.0):
    p = subprocess.Popen(
        [sys.executable, "-X", "utf8", "-c", _CHILD.format(root=str(ROOT), path=str(path))],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    line = p.stdout.readline().strip()
    return p, line


# ── ① 自证：旧算法真的有洞（⛔ 否则本模块没有存在理由）─────────────────────────
def test_the_old_pidfile_algorithm_is_still_broken(tmp_path):
    """⭐⭐ 拿**旧算法**喂同一组输入 ⇒ 确定性复现双持。

    ⚠ 手法：钩 `os.remove`，**第 2 次**调用先睡一会儿 —— 于是「后手的删」必然落在
    「先手的 `open(x)` 成功」之后 ⇒ 删掉的正是先手刚拿到的锁 ⇒ 双方都持有。
    ⚠ ⛔ **不是多线程碰运气**（GIL 下往往本来就一个赢 = 空满足 —— 本仓已两次记过这条）。
    """
    import threading
    d = tmp_path / "old"
    d.mkdir()
    lock = d / "t.lock"
    stale = 999999
    dbl = 0
    ROUNDS = 10

    class _OsProxy:
        def __init__(self):
            self._n = 0
            self._m = threading.Lock()

        def remove(self, p):
            with self._m:
                self._n += 1
                k = self._n
            if k >= 2:
                time.sleep(0.15)          # ⭐ 让先手把锁建好，后手的删才落地
            return os.remove(p)

        def __getattr__(self, k):
            return getattr(os, k)

    ns = {}
    exec("import os\n" + _OLD_ALGO, ns)
    old = ns["old_acquire"]

    for _ in range(ROUNDS):
        try:
            lock.unlink()
        except OSError:
            pass
        lock.write_text(str(stale), encoding="utf-8")
        proxy = _OsProxy()
        bar = threading.Barrier(2)
        res = [None] * 2

        # ⚠ 旧算法用的是**模块级 `os`** ⇒ 把代理塞进它的命名空间（⛔ 不改旧算法一个字）
        ns2 = {}
        exec("import os\n" + _OLD_ALGO, ns2)
        ns2["os"] = proxy

        def w2(i):
            bar.wait()
            res[i] = ns2["old_acquire"](str(lock), lambda pid: pid != stale)

        ts = [threading.Thread(target=w2, args=(i,)) for i in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        if res.count(True) == 2:
            dbl += 1

    assert dbl > 0, (
        "⚠ 旧算法**没能**复现双持（%d/%d）⇒ 「它有洞」这个前提要重核；\n"
        "   本模块的存在理由就建立在这条上 ⇒ ⛔ 别把本用例删掉当成「修好了」" % (dbl, ROUNDS))


# ── ② 新实现：跨进程不许双持（⚠ 真子进程）──────────────────────────────────────
@pytest.mark.skipif(not sys.platform.startswith("win"), reason="msvcrt 仅 Windows")
def test_second_process_is_refused(tmp_path):
    lock = tmp_path / "gate.lock"
    child, line = _run_child(lock)
    try:
        assert line == "GOT True", "⚠ 子进程没拿到锁，用例前提不成立：%r" % line
        from src.utils.resource_lock import resource_lock
        with resource_lock(str(lock)) as got:
            assert got is False, "⛔ 持有者还在，第二个进程却拿到了锁"
    finally:
        child.kill()
        child.wait(timeout=10)


def test_holder_death_releases_the_lock(tmp_path):
    """⭐⭐ 这是 `O2` 正文说的**另一个方向**：裸 PID 文件在这里要么留陈旧锁（永不释放）、
    要么靠 PID 判活（而 PID 会被复用）。内核锁**两个都不需要** —— 进程一死，OS 就放锁。"""
    if not sys.platform.startswith("win"):
        pytest.skip("msvcrt 仅 Windows")
    lock = tmp_path / "gate.lock"
    child, line = _run_child(lock)
    assert line == "GOT True"
    child.kill()
    child.wait(timeout=10)                 # ⚠ 不等清理，直接死
    from src.utils.resource_lock import resource_lock
    with resource_lock(str(lock)) as got:
        assert got is True, "⛔ 持有者已死却拿不到 ⇒ 「陈旧锁」那个坑又回来了"


# ── ③ ⭐ 误拒方向：锁名 = 数据窗口 ⇒ 不同窗口互不阻塞 ─────────────────────────
def test_different_windows_do_not_block_each_other(tmp_path):
    """⭐ 准入闸门最怕的是**误拒**（该采的没采到、而源会到期 ⇒ 永久丢失）。
    锁名按**数据窗口**命名 ⇒ 跑 09-24 的补采与跑 09-27 的定时**不互斥**。"""
    if not sys.platform.startswith("win"):
        pytest.skip("msvcrt 仅 Windows")
    from src.utils.resource_lock import resource_lock, window_lock_path
    d = str(tmp_path)
    a = window_lock_path(d, "concept_board", "2026-09-24")
    b = window_lock_path(d, "concept_board", "2026-09-27")
    assert a != b, "⚠ 两个窗口生成了同一个锁文件"
    with resource_lock(a) as g1:
        assert g1 is True
        with resource_lock(b) as g2:
            assert g2 is True, "⛔ 不同【数据窗口】互相阻塞了 ⇒ 误拒风险"
        with resource_lock(a) as g3:
            assert g3 is False, "⛔ **同一个**窗口居然能进两次"


# ── ④ unlink 会造双持 ⇒ 释放时⛔ 不许删锁文件 ─────────────────────────────────
def test_lock_file_is_not_removed_on_release(tmp_path):
    """⚠ 持锁期间 unlink ⇒ 后来的进程会在**同一路径**建出**另一个 inode** ⇒
    「旧 inode 的持有者」与「新 inode 的持有者」**都算持有**，而这次连内核都拦不住。"""
    if not sys.platform.startswith("win"):
        pytest.skip("msvcrt 仅 Windows")
    from src.utils.resource_lock import resource_lock
    lock = tmp_path / "gate.lock"
    with resource_lock(str(lock)) as got:
        assert got is True
    assert lock.exists(), "⛔ 释放时把锁文件删了 ⇒ 会造出「两个 inode 都算持有」"


# ── ⑤ 机制不可用 ⇒ 放行，但⛔ 不许静默 ────────────────────────────────────────
def test_mechanism_unavailable_is_audible(tmp_path, monkeypatch, caplog):
    import src.utils.resource_lock as R
    monkeypatch.setattr(R, "_try_lock", lambda fd: None)   # ⚠ 模拟「无 msvcrt/fcntl」
    import logging
    lg = logging.getLogger("t.resource_lock")
    with caplog.at_level("WARNING", logger="t.resource_lock"):
        with R.resource_lock(str(tmp_path / "x.lock"), log=lg) as got:
            assert got is True, "⚠ 机制不可用时应放行（⛔ 别让「锁坏了」变成「采集不跑」）"
    assert any("msvcrt" in r.getMessage() for r in caplog.records), \
        "⛔ 放行了却没留 warning ⇒ 静默失败（本仓最坏的一类）"


def test_timeout_allows_waiting_then_gives_up(tmp_path):
    """⚠ 反向：`timeout_s` 不是「永远等」—— 到期必须**如实返回 False**。"""
    if not sys.platform.startswith("win"):
        pytest.skip("msvcrt 仅 Windows")
    from src.utils.resource_lock import resource_lock
    lock = tmp_path / "gate.lock"
    child, line = _run_child(lock)
    try:
        assert line == "GOT True"
        t0 = time.monotonic()
        with resource_lock(str(lock), timeout_s=0.3) as got:
            assert got is False
        assert time.monotonic() - t0 >= 0.25, "⚠ 没等就返回了？"
    finally:
        child.kill()
        child.wait(timeout=10)
