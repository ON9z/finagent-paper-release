"""`TradingDaemon.force_restart` 线程回收不变量（A7 / #75 的修复验收）。

存在理由（用户 2026-09-17 评审抓出的**方案级缺陷**）:
  原方案写的是 `old.join(timeout=5)` **超时后照样起新线程** —— 旧线程若还活着,
  就会**两个交易线程同时下单 = 重复下单**。即：修 bug 引入了比原 bug 更严重的缺陷
  （原缺陷只是「冻结被掩盖」，新缺陷是「重复下单」）。

本文件锁死两条硬规则:
  R1 **回收不了就拒绝重启** —— join 超时 ⇒ return False 且**绝不起第二线程**。
  R2 **last_tick 绝不被 force_restart 触碰** —— 冻结必须对 watchdog 持续可见。

TDD 状态: 本文件**先于修复**写成。在当前代码上应当 **FAIL**（红），
修复落地后转 **PASS**（绿）。红→绿就是「测试确实在测那件事」的证据。
"""
from __future__ import annotations

import threading
import time

import pytest

from src.agent.trading_daemon import TradingDaemon


def _bare_daemon(**attrs) -> TradingDaemon:
    """不走 __init__（避免起线程/连 DB），但**补齐 __init__ 会建的全部字段**。

    ⚠ 早先版本漏了 A7 新增的 _stop_evt/_restart_* → 5 项测试因「对象缺属性」而红,
    那是**测试的 bug 不是代码的 bug**。helper 必须模拟一个「已构造完成」的对象。
    `__init__` 本身是否真建这些字段, 由 test_stop_event_exists /
    test_restart_budget_exists **查源码**验证(见下)。
    """
    d = TradingDaemon.__new__(TradingDaemon)
    d._status = {"status": "x", "last_tick": "2026-01-01 00:00:00"}
    d._status_lock = threading.RLock()
    d._running = True
    d._generation = 1
    d._thread = None
    # A7 新增字段（与 __init__ 保持一致）
    d._stop_evt = threading.Event()
    d._restart_history = []
    d._restart_exhausted = False
    d._leaked_threads = 0
    for k, v in attrs.items():
        setattr(d, k, v)
    return d


class _NeverExit(threading.Thread):
    """永不退出的线程 —— 模拟卡在无超时阻塞调用里的旧线程。"""

    def __init__(self):
        super().__init__(daemon=True)
        self.stop_evt = threading.Event()

    def run(self):
        while not self.stop_evt.is_set():      # 只在收到停止信号时退出(正常路径)
            time.sleep(0.05)
        while True:                            # 但**卡死**路径: 收不到信号也永远活着
            time.sleep(0.05)


# ── R1: 回收不了 ⇒ 拒绝重启, 绝不起第二线程 ──────────────────────────────

def test_refuses_restart_when_old_thread_will_not_die():
    d = _bare_daemon()
    old = _NeverExit()
    old.start()
    d._thread = old
    # ⚠ 断言「没有**新增**线程」，而不是「计数不变」。
    #   为什么改（2026-09-19 实测）：原写法 `active_count() == before` 用的是**进程级
    #   全局计数**，而 `force_restart()` 内部最长要等 5s；这 5s 里**别处任何线程退出**
    #   都会让计数降 1 ⇒ 假红。本文件自己在测试之间就漏了 Thread-1/2/4/5/6 这些
    #   `_run` 守护线程（探针实测打印），它们随时可能在这个窗口里退出。
    #   证据：全量套件里稳定 1 failed，单独跑 3/3 通过，加打印探针后又不复现
    #        ⇒ 时间窗口竞争，不是确定性干扰。
    #   改成**集合差**：语义更强（真的不许出现新线程），且对「无关线程退出」免疫。
    before_threads = set(threading.enumerate())

    r = d.force_restart()          # 旧线程永不退出 → 必须被拒绝

    assert r is False, "旧线程未回收却返回成功 —— 会开第二个交易线程(重复下单)"
    new_threads = set(threading.enumerate()) - before_threads
    assert not new_threads, f"起了新线程 {new_threads} —— 重复下单"
    assert d._thread is old, "拒绝了重启却把 _thread 换掉了"


def test_reclaims_normally_when_thread_cooperates():
    """协作线程能被 _stop_evt 唤停 ⇒ 正常回收 + 起新线程。"""
    d = _bare_daemon()
    stop_evt = threading.Event()

    class _Cooperative(threading.Thread):
        def run(self):
            while not stop_evt.is_set():
                time.sleep(0.02)

    old = _Cooperative(daemon=True)
    old.start()
    d._thread = old
    d._stop_evt = stop_evt          # 修复后应存在

    r = d.force_restart()
    assert r is True
    assert not old.is_alive(), "协作线程未被回收"
    assert d._thread is not old, "回收成功后应换上新线程"
    # 收尾: 让新线程别一直转
    d._running = False
    if d._stop_evt:
        d._stop_evt.set()


# ── R2: last_tick 绝不被 force_restart 触碰 ────────────────────────────────

def test_force_restart_does_not_touch_last_tick():
    """`force_restart` 的**函数本体**不得对 last_tick 赋值（#75 的核心）。

    ⚠ 早先版本断言「调用后 last_tick 不变」—— **错了**：force_restart 会起新线程,
    新线程跑第一个 `_tick()` 合法地更新 last_tick。那测的是「新线程有没有干活」,
    不是「force_restart 有没有越权」。真缺陷是**函数自己**写 last_tick(把冻结抹掉),
    故查本体源码（剥掉 docstring, 否则注释里提到 last_tick 会误判)。
    """
    import inspect
    src = inspect.getsource(TradingDaemon.force_restart)
    body = src.split('"""')
    body = "".join(body[0:1] + body[2:]) if len(body) >= 3 else src   # 去掉 docstring
    lines = [l.strip() for l in body.splitlines()]
    bad = [l for l in lines
           if "last_tick" in l and "=" in l and not l.startswith("#")]
    assert not bad, f"force_restart 本体仍在写 last_tick: {bad} —— 冻结会被自己抹掉(#75 回归)"


# ── 契约: 修复必须提供的两样东西存在 ────────────────────────────────────────

def test_stop_event_exists():
    """协作停止信号必须在 **__init__ 源码**里建出来。

    查源码而非实例: helper 绕过 __init__, 对实例断言 hasattr 只能证明 helper 写了它,
    证明不了 __init__ 写了它。这里要验的正是「真构造时会建」。
    """
    import inspect
    src = inspect.getsource(TradingDaemon.__init__)
    assert "_stop_evt" in src, "__init__ 没建 _stop_evt —— join 前无从发停止信号"


def test_restart_budget_exists():
    import inspect
    src = inspect.getsource(TradingDaemon.__init__)
    for f in ("_restart_history", "_restart_exhausted", "_leaked_threads"):
        assert f in src, f"__init__ 没建 {f} —— 风暴无处收敛/泄漏不可见"


def test_run_loop_honours_stop_event():
    """`_run` 必须检查 _stop_evt, 否则 set() 了它也不退, 回收仍会超时。"""
    import inspect
    src = inspect.getsource(TradingDaemon._run)
    assert "_stop_evt" in src, "`_run` 循环没检查 _stop_evt —— 发了停止信号也退不出来"


# ── E2 / #82: 代际重校验必须**挡在下单之前** ────────────────────────────────

def test_execute_cycle_rechecks_generation_before_placing_orders():
    """`_execute_trading_cycle` 必须**自己**重校验代际, 且**早于任何下单调用**。

    存在理由（2026-10-02, 账本 E2/#82）: `_tick` 的代际校验（:585）在本函数**之前**,
    而本函数自己还要扫信号（内含网络 I/O）再下单 ⇒ 中途 force_restart 时, 旧线程会带
    **旧价**走完整个 cycle 下单 —— 08-25 幽灵单的**同一类**, 只是换了调用点。
    （准则 18: 照「见过的那一次」造的守卫, 只在那个方向上有效。）

    ⚠ 两处刻意的写法:
      ① 用 **AST** 而不是子串 —— 子串会被**注释**满足, 于是「改注释不改代码」也能绿。
      ② 断言的是【**先后顺序**】而不是「存在」—— 把比较挪到函数末尾同样「存在」,
         但那时单已经下了 ⇒ 是假绿。
      ③ 锚点是 `place_*`（真正的下单), ⛔ **不是**第一个 `PaperPortfolio(` ——
         后者在本函数里出现 3 次, 最早那处在扫描**之前**（只读持仓), 拿它当锚会误判。
    """
    import ast
    import inspect
    import textwrap

    src = textwrap.dedent(inspect.getsource(TradingDaemon._execute_trading_cycle))
    fn = ast.parse(src).body[0]

    # 下界: 取到的必须是真身, 不是退化片段（塌了要能看见, 否则闸会静默变哑）
    assert len(src) > 20000, f"取到的源码只有 {len(src)} 字符 —— 不是 _execute_trading_cycle 的真身"

    gen_cmp = [n.lineno for n in ast.walk(fn)
               if isinstance(n, ast.Compare)
               and any(isinstance(c, ast.Attribute) and c.attr == "_generation"
                       for c in ast.walk(n))]
    assert gen_cmp, ("_execute_trading_cycle 内没有 self._generation 的比较 —— "
                     "代际重校验缺失（E2/#82 回归）")

    place = [n.lineno for n in ast.walk(fn)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr.startswith("place_")]
    assert place, ("函数内没扫到任何 place_* 下单调用 —— 形状变了, "
                   "本测试的前提失效（须重写判据, ⛔ 不是删掉它）")

    assert min(gen_cmp) < min(place), (
        f"代际比较在 @{min(gen_cmp)}, 而第一处下单在 @{min(place)} —— "
        "校验晚于下单 = 幽灵单照下, 是假绿")
