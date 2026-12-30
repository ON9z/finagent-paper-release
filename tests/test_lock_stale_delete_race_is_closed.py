# -*- coding: utf-8 -*-
"""`_acquire_lock` 的**残余竞态**：`open(..., "x")` 挡不住「读陈旧 → 删」那道缝。

## 背景（⚠ 两份文件，两个方向，必须一起读）

`2724d3a`（2026-09-26）把 `open(w)` 改成 `open(x)`（原子独占），并配了
`tests/test_lock_acquire_is_atomic_not_toctou.py`（13 passed）。⛔ **但那个测试钩在【删除】那一刻
—— 而那正是 `x` 挡得住的分支。**

⭐ 真实的缝在它**上面**一步：

```
A: exists✓ → 读陈旧✓ → os.remove → open(x)✓  ← A 拿到锁
B: exists✓ → 读陈旧✓ ──────────────→ os.remove ← ⚠ 删掉的是【A 刚建的锁】
                                     → open(x)✓  ← B 也拿到锁
```

⇒ `x` 保证的是「**创建**那一刻唯一」，⛔ 挡不住「**先删后建**」这条路上被同伴删掉。
⚠ 触发所需的时序（B 的删落在 A 的建之后）**在真实抢占式调度下可达**；本文件的
`test_x_mode_still_double_acquires` 用**确定性钩法**（⛔ 不是碰运气）证明它可达。

## ⭐ 另一个方向：PID 复用（账本 `O2` 正文）

裸 PID 文件还有个**反方向**失效：Windows 复用 PID ⇒ 一个复用了旧 PID 的无关进程会让锁
**永远判「已在跑」** ⇒ **采集被静默跳过**。⚠ 账本 `O2` 正文认为这两个方向「**修法也不同**」。

⇒ ⭐ 本文件证明：**一个修法同时关掉两个方向** —— 内核级锁（`msvcrt.locking`）：
· **原子** ⇒ 无 TOCTOU ✓
· **进程死亡时由 OS 自动释放** ⇒ ⛔ 无陈旧锁 ⇒ ⛔ PID 复用与锁无关 ✓
⭐ 本仓**早已**用过它两次：`src/web_server.py` 单实例守卫 · `src/utils/atomic_state.py`。
⚠ 本文件的 `KernelLock` 是**参考实现**。⭐ 2026-10-05（账本 `O2`/`38`）起，生产采集脚本
`collect_concept_boards_ths.py` **已接线**到落地的模块 `src/utils/resource_lock.py`（⛔ 不是接
到本文件这段参考实现）⇒ 本文件的 `KernelLock` 继续只作**判据的载体**留着。

## ⚠⚠ 仪器警告（⛔ 别退回线程靶）

`tests/test_atomic_state.py:139` 逐字：**「同进程内 `msvcrt.locking` 不是真互斥，测不出竞争」**
⇒ ⭐ 内核锁的用例**必须用真子进程**；用线程会**假绿**。
（⚠ 同理，`2724d3a` 正文自记：「用并发线程碰运气 ⇒ GIL 下往往本来就一个赢 = 空满足」。）
"""
import ast
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# ⚠ 3 份【同型】实现（`2724d3a` 已量过：5 份全不一样；第 5 份 limitup_pool_mairui.py
#   是另一种设计 —— 时间锁 + 裸 "w" + except⇒True，被**有意**排除，理由见该提交正文）。
#    ⭐ 2026-10-05（账本 `O2`/`38`）：`collect_concept_boards_ths.py` 已迁到
#    `src/utils/resource_lock.py` ⇒ 从本清单**移出**（它不再是同型对象）——
#    ⚠ 移出的判据是「实测 `_lock_body` 抽不到它了」，⛔ 不是「我记得改过」。
SAME_TYPE = [
    "backfill_fund_holdings_2016.py",
    "src/data/market/limitup_pool.py",
    "src/data/market/limitup_pool_ths.py",
]
ANTI_PATTERN = re.compile(r"os\.remove\(\s*LOCK_FILE\s*\)")   # ⭐ 陈旧锁删除（竞态那一步）


def _lock_body(rel: str) -> str:
    """抽 `_acquire_lock` 的**磁盘字节**。⚠ ⛔ 不 import —— 那些模块顶层就写库。"""
    src = (ROOT / rel).read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body
              if isinstance(n, ast.FunctionDef) and n.name == "_acquire_lock")
    return ast.get_source_segment(src, fn)


# ── ① 普查：这一条判据该用在【几处】，以及现在用了几处 ────────────────────────
def test_all_same_type_copies_are_enumerated():
    """⚠ 准则 23：写下判据时先枚举「它该被用在哪几处」。"""
    missing = [r for r in SAME_TYPE if not (ROOT / r).exists()]
    assert not missing, "⛔ 同型清单失效了（文件挪了/删了）：%s" % missing
    for rel in SAME_TYPE:                      # 本判据**每一份**都适用
        assert "_acquire_lock" in _lock_body(rel)


# ── ② ⭐ 核心：残余竞态（xfail ⇒ 修好后 strict 会让它变红，逼人摘标记）──────
@pytest.mark.xfail(strict=True,
                   reason="已知缺陷：open(x) 挡不住「读陈旧→删」；修法见 KernelLock（内核锁）")
def test_x_mode_still_double_acquires():
    """⭐ **确定性**撑开窗口（⛔ 不是碰运气）：钩 `os.remove` 第 2 次调用先延时
    ⇒ 先手把锁建好、后手的删才落地 ⇒ 必然删掉先手的锁。"""
    body = _lock_body("backfill_fund_holdings_2016.py")
    tmp = Path(tempfile.mkdtemp(prefix="o2_race_"))
    lock = tmp / "t.lock"
    stale = 999999
    dbl = 0

    class _OsProxy:                       # ⚠ 只包 remove，其余透传
        def __init__(self):
            self._n = 0
            self._m = threading.Lock()

        def remove(self, p):
            with self._m:
                self._n += 1
                k = self._n
            if k >= 2:
                import time
                time.sleep(0.15)          # ⭐ 让先手完成 create
            return os.remove(p)

        def __getattr__(self, k):
            return getattr(os, k)

    for _ in range(10):
        try:
            lock.unlink()
        except OSError:
            pass
        lock.write_text(str(stale), encoding="utf-8")
        proxy = _OsProxy()
        bar = threading.Barrier(2)
        res = [None] * 2

        def w(i):
            ns = {"os": proxy, "print": lambda *a, **k: None,
                  "LOCK_FILE": str(lock), "_pid_running": lambda pid: pid != stale}
            exec(body, ns)
            bar.wait()
            res[i] = ns["_acquire_lock"]()

        ts = [threading.Thread(target=w, args=(i,)) for i in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        if res.count(True) == 2:
            dbl += 1

    assert dbl == 0, "⛔ 双方同时得锁 %d/10 轮 ⇒ 锁【不】真的串行化" % dbl


# ── ③ 参考实现：内核级锁（自证双方向都关掉）────────────────────────────────
KERNEL_IMPL = textwrap.dedent('''
    import msvcrt, os
    class KernelLock:
        """⭐ 内核级互斥。fd 持有到进程结束 ⇒ 进程死锁自动释放。"""
        def __init__(self, path):
            self.path = str(path); self.fd = None
        def acquire(self) -> bool:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_RDWR)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)   # 非阻塞；被占 ⇒ OSError
            except OSError:
                return False
            self.fd = fd                                  # ⚠ 持有，⛔ 不关、⛔ 不 unlink
            try:
                os.ftruncate(fd, 0); os.write(fd, str(os.getpid()).encode())
            except OSError:
                pass
            return True
        def release(self):
            if self.fd is None: return
            try: msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
            except Exception: pass
            try: os.close(self.fd)
            except Exception: pass
            self.fd = None
''')

# ⚠⚠ 必须【子进程】：test_atomic_state.py 逐字「同进程内 msvcrt.locking 不是真互斥」
CHILD_HOLD = textwrap.dedent('''
    import sys, time
    sys.path.insert(0, r"{root}")
    from tests.test_lock_stale_delete_race_is_closed import KERNEL_IMPL
    ns = {{}}
    exec(KERNEL_IMPL, ns)
    lk = ns["KernelLock"](r"{path}")
    ok = lk.acquire()
    print("ACQ", ok, flush=True)
    time.sleep(30)
''')


def _kernel_ns():
    ns = {}
    exec(KERNEL_IMPL, ns)
    return ns


def test_kernel_lock_is_exclusive_across_processes(tmp_path):
    """⭐ 方向一（TOCTOU / 双持）：持有者活着时，第二个**进程**必须拿不到。"""
    if not sys.platform.startswith("win"):
        pytest.skip("msvcrt 仅 Windows")
    path = tmp_path / "k.lock"
    child = subprocess.Popen(
        [sys.executable, "-X", "utf8", "-c",
         CHILD_HOLD.format(root=str(ROOT), path=str(path))],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        line = child.stdout.readline().strip()          # ⭐ 等子进程真的拿到
        assert line == "ACQ True", "⚠ 子进程没拿到锁，用例前提不成立：%r" % line
        assert _kernel_ns()["KernelLock"](path).acquire() is False, \
            "⛔ 持有者还在，第二个进程却拿到了锁"
    finally:
        child.kill()
        child.wait(timeout=10)


def test_kernel_lock_survives_holder_death(tmp_path):
    """⭐⭐ 方向二（PID 复用 / 陈旧锁）：持有者**被杀死** ⇒ 下一个必须**立刻**拿得到。

    ⚠ 这一条就是 `O2` 正文说的「另一个方向」—— 裸 PID 文件在这里要么留陈旧锁（永不释放）、
    要么要靠 PID 判活（而 PID 会被复用）。内核锁**两个都不需要**。
    """
    if not sys.platform.startswith("win"):
        pytest.skip("msvcrt 仅 Windows")
    path = tmp_path / "k.lock"
    child = subprocess.Popen(
        [sys.executable, "-X", "utf8", "-c",
         CHILD_HOLD.format(root=str(ROOT), path=str(path))],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    assert child.stdout.readline().strip() == "ACQ True"
    child.kill()
    child.wait(timeout=10)                              # ⚠ 不等 handler，直接死
    assert _kernel_ns()["KernelLock"](path).acquire() is True, \
        "⛔ 持有者已死却拿不到锁 ⇒ 这就是「陈旧锁」那个坑又回来了"


def test_kernel_lock_leaves_no_stale_gate(tmp_path):
    """⚠ 反向（⛔ 别把闸收成「永远拒绝」）：不持有任何锁时，**必须**能拿到。"""
    if not sys.platform.startswith("win"):
        pytest.skip("msvcrt 仅 Windows")
    assert _kernel_ns()["KernelLock"](tmp_path / "fresh.lock").acquire() is True


# ── ④ 修复的**接受判据**（⚠ 修好后 `test_x_mode_still_double_acquires` 才允许摘 xfail）──
def test_no_anti_pattern_remains_when_fixed():
    """⭐ 计数式普查（⛔ 不比源码指纹 —— 那太脆）：还有几份留着「删陈旧」那一步。

    ⚠ 现在应是 **3**（未修；2026-10-05 从 4 降到 3 —— `collect_concept_boards_ths.py`
    已迁走，见 `SAME_TYPE` 的注释）。⭐ 本测试**只报不改** —— 它是给修复用的**验收尺**：
    全部换成内核锁后这个数必须是 **0**。
    """
    hits = [r for r in SAME_TYPE if ANTI_PATTERN.search(_lock_body(r))]
    assert len(hits) in (0, len(SAME_TYPE)), (
        "⚠ 修到一半：%d/%d 份已改 —— 准则 17「半个修复比没有修复更误导」"
        % (len(SAME_TYPE) - len(hits), len(SAME_TYPE)))
