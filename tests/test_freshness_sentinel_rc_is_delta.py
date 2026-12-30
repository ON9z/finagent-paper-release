# -*- coding: utf-8 -*-
"""`freshness_sentinel` 的退出码**表达变化量而不是存在量** 回归锁（账本 `N8`）。

## 缺陷

原行为：`if a.strict and (res["fails"] or res["unclassified"]): return 1`
⇒ ⭐ **只要有任何 FAIL 就恒返回 1** ⇒ ⚠ 一旦某个 job **长期停摆**，RC 就**永久卡在 1**
⇒ **新增的停摆不再产生任何机器信号**（「RC 从 1 变 1」）。
⭐ 这正是本仓反复记的那个形状：**一个条件一旦恒真，它的信号就归零**
（同 `#70` 的「恒判 high」· 「单向守卫」· `work-style-done-marker-only-for-terminal-jobs`）。

## 修法：三档

| RC | 含义 |
|---|---|
| `0` | 无 FAIL |
| `1` | FAIL 集**与上次相同**（已知旧债，静默） |
| `3` | ⭐ FAIL 集**出现新增成员**（新停摆 ⇒ 机器看得见） |

⚠ **为什么是 3 而不是 2**：`2` 在本文件里**已经被占用** —— 那是「fail-loud」
（DB 不存在 / 只读打开失败）。⭐ 若照搬处方里的 `2`，会把「读不到库」与「有新停摆」
**混成同一个码** ⇒ ⛔ 那正是本仓说的「一个符号两义」。

⚠ **只在 `--strict` 下生效**：非 strict 那一档一直是 `0`，契约不变。

## ⛔ 本文件第一件事：证明【没有写进真的状态文件】

⚠ 与那次生产库事故同族的教训：monkeypatch 对**硬编码路径**会静默失效。
⇒ 这里**不止 patch，还断言 patch 生效**（`_guard_state_redirect`）；
另有一条**静态**断言：`FAILSET_STATE` 必须留在**模块级**。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REAL_HINT = "logs/freshness_last_fails"      # ⛔ 真状态文件特征串


def _load_mod():
    spec = importlib.util.spec_from_file_location("_fsx", ROOT / "scripts" / "freshness_sentinel.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def fs(tmp_path, monkeypatch):
    m = _load_mod()
    db = tmp_path / "fake.db"
    db.write_bytes(b"")                       # 只要「存在」即可（evaluate 会被打桩）
    state = tmp_path / "fails.json"
    monkeypatch.setattr(m, "FAILSET_STATE", str(state))
    m._db = str(db)
    m._state = state
    return m


def _guard_state_redirect(m):
    eff = str(m.FAILSET_STATE)
    assert REAL_HINT not in eff, (
        "⛔ 生效的 FAILSET_STATE 仍指向真实日志目录（%s）⇒ 拒绝运行" % eff)


def _run(m, fails, unclassified=(), monkeypatch=None):
    """把 evaluate 打桩成固定 FAIL 集，跑 main() 拿 RC。"""
    monkeypatch.setattr(m, "evaluate",
                        lambda conn, clock=None: {"fails": list(fails),
                                                  "unclassified": list(unclassified),
                                                  "rows": [], "nodata": False},
                        raising=True)
    # ⚠ render() 需要 res 里更多键；本文件只关心【退出码】⇒ 一并打桩（⛔ 不测渲染）
    monkeypatch.setattr(m, "render", lambda res: "(stubbed)", raising=True)
    monkeypatch.setattr(m.sys, "argv",
                        ["freshness_sentinel.py", "--db", m._db, "--strict"])
    return m.main()


def _run_record(m, fails, monkeypatch):
    """⭐ 建基准：必须显式 `--record-state`（⚠ 默认【只读】不落盘 —— 那是本脚本的契约）。"""
    monkeypatch.setattr(m, "evaluate",
                        lambda conn, clock=None: {"fails": list(fails), "unclassified": [],
                                                  "rows": [], "nodata": False}, raising=True)
    monkeypatch.setattr(m, "render", lambda res: "(stubbed)", raising=True)
    monkeypatch.setattr(m.sys, "argv",
                        ["freshness_sentinel.py", "--db", m._db, "--strict", "--record-state"])
    return m.main()


# ── ① 静态：状态路径必须留在模块级 ────────────────────────────────────
def test_state_path_stays_module_level():
    src = (ROOT / "scripts" / "freshness_sentinel.py").read_text(encoding="utf-8")
    assert "FAILSET_STATE = " in src, "⛔ FAILSET_STATE 不再是模块级常量"


# ── ② ⭐ 三档逐条（本条的验收核心）──────────────────────────────────
def test_rc0_when_no_fails(fs, monkeypatch):
    _guard_state_redirect(fs)
    assert _run(fs, [], (), monkeypatch) == 0


def test_rc1_when_same_as_baseline(fs, monkeypatch):
    _guard_state_redirect(fs)
    assert _run_record(fs, ["job_a", "job_b"], monkeypatch) == 3   # 首次：无基准 ⇒ 全算新增
    assert _run(fs, ["job_a", "job_b"], (), monkeypatch) == 1   # ⭐ 同集合 ⇒ 静默


def test_rc3_when_new_member(fs, monkeypatch):
    """⭐⭐ 本条的**核心**：新增成员必须让 RC **变**（从 1 变 3），否则机器看不见。"""
    _guard_state_redirect(fs)
    _run_record(fs, ["job_a"], monkeypatch)
    rc_same = _run(fs, ["job_a"], (), monkeypatch)
    assert rc_same == 1, "前置不成立：同集合应为 1"
    rc_new = _run(fs, ["job_a", "job_c"], (), monkeypatch)      # ⭐ 多了 job_c
    assert rc_new == 3, (
        "⛔⛔ 新增停摆没有产生【新】退出码（仍是 %s）⇒ 机器信号归零，本条缺陷未修" % rc_new)
    assert rc_new != rc_same, "⚠ 新旧 RC 相同 ⇒ 分辨不出"


def test_unclassified_counts_too(fs, monkeypatch):
    """⚠「判不了」也不是「通过」（本文件 ③）⇒ UNCLASSIFIED 应同样参与差分。"""
    _guard_state_redirect(fs)
    _run_record(fs, [], monkeypatch)
    assert _run(fs, [], ("tbl_x",), monkeypatch) == 3, "UNCLASSIFIED 新增未产生 RC 3"


# ── ③ ⚠ 无基准 ⇒ fail-loud 方向（宁吵不吞）──────────────────────────
def test_no_baseline_is_loud(fs, monkeypatch):
    _guard_state_redirect(fs)
    assert _run(fs, ["job_a"], (), monkeypatch) == 3, \
        "⛔ 无基准时第一次 FAIL 被静默（应 fail-loud 报 3）"


# ── ④ ⭐ 非 strict 的契约【不变】（一直是 0）────────────────────────
def test_non_strict_is_still_zero(fs, monkeypatch):
    _guard_state_redirect(fs)
    monkeypatch.setattr(fs, "evaluate",
                        lambda conn, clock=None: {"fails": ["x"], "unclassified": [],
                                                  "rows": [], "nodata": False}, raising=True)
    monkeypatch.setattr(fs, "render", lambda res: "(stubbed)", raising=True)
    monkeypatch.setattr(fs.sys, "argv", ["freshness_sentinel.py", "--db", fs._db])
    assert fs.main() == 0, "⛔ 非 strict 档的契约被改了（它一直是 0）"


# ── ⑤ ⚠ 2 是「fail-loud」的专码，不许被复用 ──────────────────────────
def test_rc2_reserved_for_fail_loud(fs, monkeypatch):
    _guard_state_redirect(fs)
    fs._db = str(Path(fs._db).parent / "nonexistent.db")      # 让「库不存在」
    monkeypatch.setattr(fs.sys, "argv",
                        ["freshness_sentinel.py", "--db", fs._db, "--strict"])
    assert fs.main() == 2, "库不存在应是 fail-loud 的 2"
