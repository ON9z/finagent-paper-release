"""`_fully_pulled` / `_mark_fully_pulled` / 互斥锁 的回归测试（#164）。

存在理由:
  实测（09-18）第1轮跑 500 个标的时 **52 个空转**（已到源起点仍各花 1 次调用），
  而 `resume_et` 里「已到源起点 ⇒ 跳过」那条分支**调用处根本没传 `earliest_available`**
  ⇒ 是死代码。修法 = 独立持久化「已到源起点」清单。

**最关键的设计点（用户 09-18 评审 #1/#3）**：
  **必须区分「确实无更旧数据」与「请求失败」** ——
    正常 break（`not bars`）+ 本轮 n==0  → **记清单**（确实到源头）
    走 except（异常）                    → **不记清单**（下次重试）
  否则临时失败会被**永久跳过**。

TDD 状态: 本文件针对**已实现**的逻辑；若回归破坏语义，应红。
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location(
    "pull_itick_all", _ROOT / "scripts" / "pull_itick_all.py")
pull = importlib.util.module_from_spec(_SPEC)
sys.modules["pull_itick_all"] = pull
_SPEC.loader.exec_module(pull)


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    """把清单/锁文件重定向到临时目录 —— 绝不碰生产状态。"""
    monkeypatch.setattr(pull, "FULLY_PULLED_JSON", str(tmp_path / "fp.json"))
    monkeypatch.setattr(pull, "PID_LOCK", str(tmp_path / "p.pid"))
    yield


# ── 清单读写 ──────────────────────────────────────────────────────────────
def test_mark_then_read():
    assert pull._fully_pulled() == {}
    pull._mark_fully_pulled("AAA")
    d = pull._fully_pulled()
    assert "AAA" in d and isinstance(d["AAA"], str)


def test_mark_is_idempotent_keeps_first_ts():
    pull._mark_fully_pulled("AAA")
    first = pull._fully_pulled()["AAA"]
    pull._mark_fully_pulled("AAA")          # 第二次不应覆盖时间戳
    assert pull._fully_pulled()["AAA"] == first


def test_read_missing_file_returns_empty():
    assert pull._fully_pulled() == {}       # 文件不存在时不得抛异常


def test_mark_is_atomic_leaves_no_tmp():
    """#164 修: 原子写 —— 不得残留 .tmp（否则下次读会读到半截）。"""
    pull._mark_fully_pulled("AAA")
    p = Path(pull.FULLY_PULLED_JSON)
    assert p.exists()
    assert not (p.parent / (p.name + ".tmp")).exists(), "残留 .tmp ⇒ 原子替换未生效"


def test_corrupt_json_returns_None_not_crash():
    """⚠ 2026-10-15 **语义反转**（用户裁定 · 与 `_pid_alive` 同款三态）。

    原断言是 `== {}` ⇒ 那正是**要治的 fail-open**：坏 JSON 被当成「空」
    ⇒ `_mark_fully_pulled` 据此**把整表回写成空**（在册 380 条）。
    现断言 `is None`（哨兵）。⭐ 先探后断：本条 = 「读不出来」那一态的**已知坏样本**。
    ⚠ 细节对照（含旧版喂靶）见 `tests/test_itick_fully_pulled_three_state.py`。
    """
    Path(pull.FULLY_PULLED_JSON).write_text("{not json", encoding="utf-8")
    assert pull._fully_pulled() is None, (
        "坏 JSON 仍被判成「空」⇒ 会经 `_mark_fully_pulled` 把整表清空（本条的整个病根）")


# ── 互斥锁（#164：防第1/2轮并行争配额）──────────────────────────────────────
def test_acquire_lock_first_time_ok():
    assert pull._acquire_pid_lock() is True


def test_second_acquire_rejected_while_holder_alive(monkeypatch):
    """锁被一个**存活**的 PID 持有时，第二次启动必须被拒。"""
    assert pull._acquire_pid_lock() is True
    Path(pull.PID_LOCK).write_text("999999", encoding="utf-8")   # 别的 PID
    monkeypatch.setattr(pull, "_pid_alive", lambda pid: True)     # 假装它活着
    assert pull._acquire_pid_lock() is False, "有活进程时仍放行 ⇒ 会并行争配额"


def test_acquire_ok_when_holder_dead(monkeypatch):
    """锁文件里的 PID 已死（崩溃残留）⇒ 应可接管，不能永久锁死。"""
    Path(pull.PID_LOCK).write_text("999999", encoding="utf-8")
    monkeypatch.setattr(pull, "_pid_alive", lambda pid: False)
    assert pull._acquire_pid_lock() is True


def test_release_removes_lock():
    pull._acquire_pid_lock()
    pull._release_pid_lock()
    assert not Path(pull.PID_LOCK).exists()
    pull._release_pid_lock()                # 再释放一次不得抛异常


# ── 语义: 「到源头」vs「失败」（用户 #3 的核心要求）────────────────────────
def test_mark_only_called_on_clean_eof(tmp_path):
    """**语义断言**：源码里 `_mark_fully_pulled` 必须由 `completed and n == 0` 守卫。

    这是本文件最重要的一条 —— 它锁死「**失败不记清单**」这个不变量。
    若有人改成「只要 n==0 就记」⇒ 临时失败会被永久跳过 ⇒ 此测试红。
    """
    src = (_ROOT / "scripts" / "pull_itick_all.py").read_text(encoding="utf-8")
    assert "if completed and n == 0:" in src, \
        "`_mark_fully_pulled` 不再由 `completed and n == 0` 守卫 ⇒ 临时失败会被永久跳过"
    assert "completed = True" in src, "没有 `completed = True`（正常到源头）的标记"
    assert "completed = False" in src, "没有 `completed = False`（失败）的标记"


# ── 回归: 我 09-18 重构时踩的坑 ────────────────────────────────────────────
def test_main_loop_imports_kline():
    """重构把循环从 `main()` 搬到 `_main_loop()` 时，`kline` 的**函数内 import 断了作用域**。

    实测后果：496 个标的**全部** `NameError: name 'kline' is not defined` 静默失败
    （每个显示「0 根 / **0 调用**」），而日志只留一行 NameError ——
    **表面看像「跑完了」，实际一个都没拉。**

    本测试锁死「`_main_loop` 内能拿到 `kline`」，防止同类重构再次静默破坏整条链。
    """
    import inspect
    src = inspect.getsource(pull._main_loop)
    assert "import kline" in src or "from src.data.sources.itick_client import kline" in src, \
        "_main_loop 里没有 kline 的 import ⇒ 运行时会 NameError 而**全部标的静默失败**"


def test_main_loop_calls_kline():
    """源码级: `_main_loop` 必须真的**调用** kline（防「import 了却没用」）。"""
    import inspect
    src = inspect.getsource(pull._main_loop)
    assert "kline(" in src, "_main_loop 里没有 kline(...) 调用"


# ── **功能级**测试（用户 09-18 第 3 次要求）：源码级不够 ─────────────────────
def test_main_loop_runs_without_nameerror(monkeypatch):
    """**真调** `_main_loop` 一个 pair，patch `kline` 返回空 ⇒ 不得抛 NameError。

    ⚠ 为什么不能只做源码级（上面两个）：源码级只查「`import kline` 这串字在不在」，
    查不到「import 存在但**调用**仍失败」的情形（如名字拼错、被 shadow、被删后重加）。
    本测试**实际执行**那条路径 —— 09-18 的「496 个全 NameError」就是这条路径上的。

    隔离：用 `:memory:` 连接 + monkeypatch 清单路径 ⇒ 不碰生产库/状态。
    """
    import argparse
    import sqlite3
    import datetime as _dt

    calls = []

    def _fake_kline(product, region, code, ktype=None, limit=None, et=None):
        calls.append(code)
        return []                       # 空 ⇒ completed=True, n=0

    monkeypatch.setattr("src.data.sources.itick_client.kline", _fake_kline)

    class _C:
        pass
    args = _C()
    args.resume = True
    args.top = 0
    args.list = False

    conn = sqlite3.connect(":memory:")
    conn.execute(pull._SCHEMA)
    pairs = [("indices", "FAKE_SYM")]
    have = {"FAKE_SYM": ("2016-01-01", "2026-09-17")}    # 有 min ⇒ 会走 resume_et

    # 必须不抛（尤其不得 NameError: name 'kline' is not defined）
    pull._main_loop(args, pairs, have, conn)
    conn.close()

    assert calls == ["FAKE_SYM"], (
        f"`kline` 未被调用（calls={calls}）⇒ 大概率是 import 断裂/名字错 ⇒ 与 09-18 的 NameError 同类")


def test_main_loop_records_fully_pulled_on_clean_eof(monkeypatch):
    """功能级: 「正常到源头 + n==0」⇒ 必须写入清单（#164 的核心行为）。"""
    import sqlite3

    monkeypatch.setattr("src.data.sources.itick_client.kline",
                        lambda *a, **k: [])

    class _C:
        pass
    args = _C(); args.resume = True; args.top = 0; args.list = False
    conn = sqlite3.connect(":memory:"); conn.execute(pull._SCHEMA)

    pull._main_loop(args, [("indices", "AAA")], {"AAA": ("2016-01-01", "2026-09-17")}, conn)
    conn.close()
    assert "AAA" in pull._fully_pulled(), "正常到源头却没记清单 ⇒ #164 失效"


def test_main_loop_does_not_mark_on_exception(monkeypatch):
    """功能级: `kline` 抛异常 ⇒ **不得**记清单（用户 #1/#3 的核心要求：失败要重试）。"""
    import sqlite3

    def _boom(*a, **k):
        raise TimeoutError("read timed out")

    monkeypatch.setattr("src.data.sources.itick_client.kline", _boom)

    class _C:
        pass
    args = _C(); args.resume = True; args.top = 0; args.list = False
    conn = sqlite3.connect(":memory:"); conn.execute(pull._SCHEMA)

    pull._main_loop(args, [("indices", "BBB")], {"BBB": ("2016-01-01", "2026-09-17")}, conn)
    conn.close()
    assert "BBB" not in pull._fully_pulled(), \
        "异常（超时）却记了清单 ⇒ 下次会被**永久跳过**（用户指出的风险）"
